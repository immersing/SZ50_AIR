package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

const speedDownloadBytes int64 = 100 << 20
const speedWarmupBytes int64 = 2 << 20
const speedDownloadDuration = 15 * time.Second
const speedUploadBytes int64 = 16 << 20
const speedConnections = 4
const speedNodeName = "南航·南京"

type speedNode struct {
	Name string
	Base string
}

var defaultSpeedNodes = []speedNode{
	{Name: speedNodeName, Base: "http://speed.nuaa.edu.cn"},
	{Name: "南大·南京", Base: "https://test.nju.edu.cn"},
	{Name: "中科大·合肥", Base: "https://test.ustc.edu.cn"},
}

type speedResult struct {
	DownloadSeconds float64   `json:"download_seconds"`
	DownloadLimited bool      `json:"download_limited"`
	State           string    `json:"state"`
	Phase           string    `json:"phase"`
	Download        *float64  `json:"download_mbps"`
	Upload          *float64  `json:"upload_mbps"`
	Latency         *float64  `json:"latency_ms"`
	Bytes           int64     `json:"bytes"`
	Budget          int64     `json:"budget_bytes"`
	Node            string    `json:"node"`
	Error           string    `json:"error"`
	Started         time.Time `json:"started_at"`
	Finished        time.Time `json:"finished_at"`
}
type speedService struct {
	mu                 sync.Mutex
	result             speedResult
	count              atomic.Int64
	cancel             context.CancelFunc
	client             *http.Client
	base               string
	nodeName           string
	downBytes, upBytes int64
	warmupBytes        int64
	downloadDuration   time.Duration
	conns              int64
}

func newSpeedService() *speedService {
	return &speedService{result: speedResult{State: "idle", Budget: speedDownloadBytes + speedUploadBytes}, base: "http://speed.nuaa.edu.cn", nodeName: speedNodeName, downBytes: speedDownloadBytes, warmupBytes: speedWarmupBytes, downloadDuration: speedDownloadDuration, upBytes: speedUploadBytes, conns: speedConnections, client: &http.Client{Transport: &http.Transport{Proxy: nil, DialContext: (&net.Dialer{Timeout: 5 * time.Second}).DialContext, TLSHandshakeTimeout: 8 * time.Second, ResponseHeaderTimeout: 12 * time.Second, DisableCompression: true, MaxIdleConns: speedConnections + 2, MaxConnsPerHost: speedConnections + 2, IdleConnTimeout: 15 * time.Second}, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}
}
func jsonReply(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(value)
}
func readJSON(w http.ResponseWriter, r *http.Request, value any) error {
	if r.Header.Get("Content-Type") != "application/json" {
		return fmt.Errorf("JSON required")
	}
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024))
	dec.DisallowUnknownFields()
	if err := dec.Decode(value); err != nil {
		return err
	}
	var tail any
	if dec.Decode(&tail) != io.EOF {
		return fmt.Errorf("extra JSON")
	}
	return nil
}
func (s *speedService) snapshot() speedResult {
	s.mu.Lock()
	defer s.mu.Unlock()
	result := s.result
	result.Bytes = s.count.Load()
	return result
}
func (s *speedService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	switch r.Method {
	case "GET":
		jsonReply(w, 200, s.snapshot())
	case "POST":
		var input struct {
			Confirm bool   `json:"confirm"`
			Node    string `json:"node"`
		}
		if readJSON(w, r, &input) != nil || !input.Confirm {
			jsonReply(w, 400, map[string]string{"error": "请确认测速流量"})
			return
		}
		selectedNode := input.Node
		s.mu.Lock()
		if s.result.State == "running" {
			s.mu.Unlock()
			jsonReply(w, 409, map[string]string{"error": "已有测速正在进行"})
			return
		}
		if !s.result.Finished.IsZero() && time.Since(s.result.Finished) < 10*time.Second {
			s.mu.Unlock()
			jsonReply(w, 429, map[string]string{"error": "请稍后再测"})
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 75*time.Second)
		s.cancel = cancel
		s.count.Store(0)
		if selectedNode != "" {
			for _, n := range defaultSpeedNodes {
				if n.Name == selectedNode || n.Base == selectedNode {
					s.base = n.Base
					s.nodeName = n.Name
					break
				}
			}
		}
		s.result = speedResult{State: "running", Phase: "latency", Started: time.Now(), Budget: s.downBytes + s.upBytes}
		s.mu.Unlock()
		go s.run(ctx)
		jsonReply(w, 202, s.snapshot())
	case "DELETE":
		s.mu.Lock()
		if s.cancel != nil {
			s.cancel()
		}
		s.mu.Unlock()
		jsonReply(w, 202, s.snapshot())
	default:
		w.Header().Set("Allow", "GET, POST, DELETE")
		http.Error(w, "Method not allowed", 405)
	}
}

// 上传流：所有连接共享同一个 sent/limit，谁抢到带宽谁多发，总量到 limit 即 EOF。
// 这样「快连接发完就闲着、整体等最慢那条」的问题不会出现。
type uploadStream struct {
	sent  *atomic.Int64
	limit int64
	count *atomic.Int64 // 界面进度用，与 sent 一起累加
}

func (u *uploadStream) Read(p []byte) (int, error) {
	n := int64(len(p))
	if u.limit > 0 {
		// CAS 预留配额：多连接并发读时会同时看到同一个 remain，
		// 直接 Add 会让总量超出配额（测试里尤其明显）。
		for {
			cur := u.sent.Load()
			remain := u.limit - cur
			if remain <= 0 {
				return 0, io.EOF
			}
			if n > remain {
				n = remain
			}
			if u.sent.CompareAndSwap(cur, cur+n) {
				break
			}
		}
	} else {
		u.sent.Add(n)
	}
	for i := range p[:n] {
		p[i] = byte(i*37 + 17)
	}
	if u.count != nil {
		u.count.Add(n)
	}
	return int(n), nil
}

func (s *speedService) request(ctx context.Context, method, path string, body io.Reader, size int64) (*http.Response, error) {
	r, e := http.NewRequestWithContext(ctx, method, s.base+path, body)
	if e != nil {
		return nil, e
	}
	r.Header.Set("Cache-Control", "no-store")
	r.Header.Set("Accept-Encoding", "identity")
	if method == "POST" {
		if size > 0 {
			r.ContentLength = size
		} else {
			// 未知长度（全局配额由多连接动态分摊）→ 走 chunked
			r.ContentLength = -1
		}
		r.Header.Set("Content-Type", "application/octet-stream")
	}
	response, e := s.client.Do(r)
	if e != nil {
		return nil, e
	}
	if response.StatusCode != 200 {
		response.Body.Close()
		return nil, fmt.Errorf("node status %d", response.StatusCode)
	}
	return response, nil
}
func (s *speedService) measure(ctx context.Context, phase string, size int64) (float64, string, error) {
	if phase == "download" {
		return s.measureDownload(ctx, size)
	}
	if phase == "upload" {
		return s.measureUpload(ctx, size)
	}
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	s.mu.Lock()
	s.result.Phase = phase
	s.mu.Unlock()
	start := time.Now()
	response, e := s.request(ctx, "GET", "/backend/empty.php?r="+strconv.FormatInt(time.Now().UnixNano(), 10), nil, 0)
	if e != nil {
		return 0, "", e
	}
	defer response.Body.Close()
	n, err := io.Copy(io.Discard, io.LimitReader(response.Body, 1024))
	e = err
	if e == nil && n != 0 {
		e = fmt.Errorf("unexpected latency response")
	}
	nodeLabel := s.nodeName
	if nodeLabel == "" {
		nodeLabel = speedNodeName
	}
	return float64(time.Since(start).Microseconds()) / 1000, nodeLabel, e
}

// 多连接并发上传。单连接上传在移动网络下更容易被限速，且设备 CPU 弱、HTTPS 加密吃满一个核，
// 故与下载一致：走 HTTP + 多连接，所有连接共享同一个「已发送总量」配额。
// 每个连接用 chunked（ContentLength 未知），因为发送量由全局配额动态决定。
func (s *speedService) measureUpload(parent context.Context, size int64) (float64, string, error) {
	ctx, cancel := context.WithTimeout(parent, 40*time.Second)
	defer cancel()
	s.mu.Lock()
	s.result.Phase = "upload"
	s.mu.Unlock()

	conns := s.conns
	if conns < 1 {
		conns = 1
	}
	var sent atomic.Int64
	var errMu sync.Mutex
	var firstErr error
	fail := func(err error) {
		errMu.Lock()
		if firstErr == nil {
			firstErr = err
		}
		errMu.Unlock()
	}

	start := time.Now()
	var wg sync.WaitGroup
	for i := int64(0); i < conns; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			body := &uploadStream{sent: &sent, limit: size, count: &s.count}
			response, err := s.request(ctx, "POST", "/backend/empty.php", body, -1)
			if err != nil {
				if ctx.Err() != nil || parent.Err() != nil {
					return // 上传配额已被其它连接发完，属正常退出
				}
				fail(err)
				return
			}
			defer response.Body.Close()
			n, err := io.Copy(io.Discard, io.LimitReader(response.Body, 4096))
			if err != nil {
				if ctx.Err() != nil || parent.Err() != nil {
					return
				}
				fail(err)
				return
			}
			if n != 0 {
				fail(fmt.Errorf("unexpected upload response"))
			}
		}()
	}
	wg.Wait()

	if parent.Err() != nil {
		return 0, speedNodeName, parent.Err()
	}
	errMu.Lock()
	e := firstErr
	errMu.Unlock()
	if e != nil {
		return 0, speedNodeName, e
	}
	seconds := time.Since(start).Seconds()
	if seconds <= 0 {
		seconds = 0.001
	}
	measured := sent.Load()
	if measured <= 0 {
		return 0, speedNodeName, fmt.Errorf("no upload sample")
	}
	return float64(measured) * 8 / seconds / 1e6, speedNodeName, nil
}


// 多连接并发下载。单连接会被 TCP 慢启动与服务器单流限速压住（实测本设备 4 并发比单连接快 2 倍以上），
// 且设备 CPU 弱、HTTPS 加解密本身就吃满一个核，所以节点走 HTTP。
// 每个连接各自预热（预热字节不计入采样）后立即开始计数，采样窗口从第一个进入采样的连接起算，
// 累计采样字节达到 size 就整体收尾 —— 不要"等最慢的连接"，那会让先完成的连接空转（TCP 拥塞窗口
// 收缩）并把采样窗口拖长、把速度算低；实测这样比 curl 同刻并发低 2.6 倍。
func (s *speedService) measureDownload(parent context.Context, size int64) (float64, string, error) {
	ctx, cancel := context.WithTimeout(parent, 30*time.Second)
	defer cancel()
	s.mu.Lock()
	s.result.Phase = "warmup"
	s.mu.Unlock()

	conns := s.conns
	if conns < 1 {
		conns = 1
	}

	var sampled, startNano atomic.Int64
	var errMu sync.Mutex
	var firstErr error
	fail := func(err error) {
		errMu.Lock()
		if firstErr == nil {
			firstErr = err
		}
		errMu.Unlock()
	}

	var startOnce sync.Once
	var wg sync.WaitGroup
	for i := int64(0); i < conns; i++ {
		wg.Add(1)
		go func(idx int64) {
			defer wg.Done()
			path := "/backend/garbage.php?ckSize=" + strconv.FormatInt((size+(1<<20)-1)>>20, 10) +
				"&r=" + strconv.FormatInt(time.Now().UnixNano()+idx*7919, 10)
			response, err := s.request(ctx, "GET", path, nil, 0)
			if err != nil {
				if ctx.Err() != nil || parent.Err() != nil {
					return // 采样已收尾（配额够了/计时到点），后启动的连接属正常退出
				}
				fail(err)
				return
			}
			defer response.Body.Close()

			buffer := make([]byte, 64<<10)
			var got int64
			for got < s.warmupBytes {
				n, readErr := response.Body.Read(buffer)
				if n > 0 {
					got += int64(n)
					s.count.Add(int64(n))
				}
				if readErr != nil {
					if ctx.Err() != nil || parent.Err() != nil {
						return // 同上：别的连接已经让本轮测速收尾了
					}
					fail(fmt.Errorf("incomplete download: %w", readErr))
					return
				}
			}
			// 第一个完成预热的连接负责开启采样窗口
			startOnce.Do(func() {
				startNano.Store(time.Now().UnixNano())
				time.AfterFunc(s.downloadDuration, cancel)
				s.mu.Lock()
				s.result.Phase = "download"
				s.mu.Unlock()
			})
			for {
				n, readErr := response.Body.Read(buffer)
				if n > 0 {
					s.count.Add(int64(n))
					if sampled.Add(int64(n)) >= size {
						cancel() // 采样总量已够，整体收尾
					}
				}
				if readErr != nil {
					if parent.Err() != nil {
						fail(parent.Err())
						return
					}
					return
				}
				if parent.Err() != nil {
					return
				}
			}
		}(i)
	}

	wg.Wait()

	if parent.Err() != nil {
		return 0, speedNodeName, parent.Err()
	}
	errMu.Lock()
	e := firstErr
	errMu.Unlock()
	if e != nil {
		return 0, speedNodeName, e
	}
	started := startNano.Load()
	measured := sampled.Load()
	if started == 0 || measured == 0 {
		return 0, speedNodeName, fmt.Errorf("no download sample after warmup")
	}
	seconds := time.Since(time.Unix(0, started)).Seconds()
	if seconds <= 0 {
		seconds = 0.001
	}
	s.mu.Lock()
	s.result.DownloadSeconds = seconds
	s.result.DownloadLimited = measured >= size && seconds < s.downloadDuration.Seconds()
	s.mu.Unlock()
	return float64(measured) * 8 / seconds / 1e6, speedNodeName, nil
}

func (s *speedService) activeNodeName() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.nodeName != "" {
		return s.nodeName
	}
	return speedNodeName
}

func (s *speedService) run(ctx context.Context) {
	var failure error
	// 若使用默认节点列表且首个节点建连失败，自动尝试备用测速节点
	_, _, failure = s.measure(ctx, "latency", 0)
	if failure != nil && s.base == defaultSpeedNodes[0].Base {
		for _, cand := range defaultSpeedNodes[1:] {
			if ctx.Err() != nil {
				break
			}
			s.mu.Lock()
			s.base = cand.Base
			s.nodeName = cand.Name
			s.mu.Unlock()
			if _, _, err := s.measure(ctx, "latency", 0); err == nil {
				failure = nil
				break
			}
		}
	}
	if failure == nil {
		v, _, e := s.measure(ctx, "latency", 0)
		failure = e
		if e == nil {
			node := s.activeNodeName()
			s.mu.Lock()
			s.result.Latency = &v
			s.result.Node = node
			s.mu.Unlock()
		}
	}
	for _, phase := range []string{"download", "upload"} {
		if failure != nil {
			break
		}
		size := s.downBytes
		if phase == "upload" {
			size = s.upBytes
		}
		v, _, e := s.measure(ctx, phase, size)
		failure = e
		if e == nil {
			node := s.activeNodeName()
			s.mu.Lock()
			if phase == "download" {
				s.result.Download = &v
			} else {
				s.result.Upload = &v
			}
			if node != "" {
				s.result.Node = node
			}
			s.mu.Unlock()
		}
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	s.result.State = "done"
	s.result.Phase = ""
	s.result.Finished = time.Now()
	if ctx.Err() == context.Canceled {
		s.result.State = "cancelled"
	} else if failure != nil {
		s.result.State = "failed"
		s.result.Error = "测速节点连接失败或超时，请重试"
	}
	if s.cancel != nil {
		s.cancel()
		s.cancel = nil
	}
	s.client.CloseIdleConnections()
}

var internetSpeed = newSpeedService()
