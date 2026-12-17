package main

import (
	"context"
	"encoding/binary"
	"fmt"
	"io"
	"log"
	"net"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	localDNSPort         = 1053
	localDNSCacheMax     = 2048
	localDNSHedgeDelay   = 300 * time.Millisecond
	localDNSTotalTimeout = 2500 * time.Millisecond
	localDNSConcurrency  = 64
)

type localDNSCacheEntry struct {
	pkt       []byte
	expiresAt time.Time
}

// LocalDNSService 为路由器与下游代理内核提供高并发、零丢包的本省运营商 DNS 竞速缓存引擎。
// 直接跳过单线程低并发易丢包的原厂 connmand :53，动态对接 SIM 卡运营商本省 DNS + 公网兜底。
type LocalDNSService struct {
	mu           sync.RWMutex
	ispDNS       []string
	fallbackDNS  []string
	cache        map[string]localDNSCacheEntry
	sem          chan struct{}
	hedgeDelay   time.Duration
	totalTimeout time.Duration
	started      bool
	stopCh       chan struct{}
	fetchISPFn   func() []string
	udpConn      net.PacketConn
	tcpLn        net.Listener
}

var localDNSService = newLocalDNSService()

func newLocalDNSService() *LocalDNSService {
	return &LocalDNSService{
		fallbackDNS:  []string{proxyDNSCNUpstream2 + ":53", proxyDNSCNUpstream + ":53"},
		cache:        make(map[string]localDNSCacheEntry),
		sem:          make(chan struct{}, localDNSConcurrency),
		hedgeDelay:   localDNSHedgeDelay,
		totalTimeout: localDNSTotalTimeout,
		stopCh:       make(chan struct{}),
		fetchISPFn:   queryOfonoDNSIPv4,
	}
}

// Start 在监听端口就绪后启动后台服务及每 30 秒自动刷新 SIM 卡运营商 DNS 协程。
func (s *LocalDNSService) Start() {
	s.mu.Lock()
	if s.started {
		s.mu.Unlock()
		return
	}
	s.started = true
	s.mu.Unlock()

	// 先拉取一次当前 SIM 卡运营商原生 DNS（设 2 秒超时），同步就绪
	s.refreshISPDNS()

	addr := fmt.Sprintf(":%d", localDNSPort)
	pc, err := net.ListenPacket("udp", addr)
	if err != nil {
		log.Printf("[LocalDNS] UDP listen %s failed: %v", addr, err)
	} else {
		s.udpConn = pc
		go s.serveUDP(pc)
	}

	ln, err := net.Listen("tcp", addr)
	if err != nil {
		log.Printf("[LocalDNS] TCP listen %s failed: %v", addr, err)
	} else {
		s.tcpLn = ln
		go s.serveTCP(ln)
	}

	if pc != nil || ln != nil {
		log.Printf("[LocalDNS] High-concurrency ISP DNS cache listening on %s (upstreams=%v)", addr, s.getUpstreams())
	}

	go func() {
		ticker := time.NewTicker(30 * time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-s.stopCh:
				return
			case <-ticker.C:
				s.refreshISPDNS()
			}
		}
	}()
}

func (s *LocalDNSService) Stop() {
	s.mu.Lock()
	if !s.started {
		s.mu.Unlock()
		return
	}
	s.started = false
	close(s.stopCh)
	pc := s.udpConn
	ln := s.tcpLn
	s.mu.Unlock()
	if pc != nil {
		_ = pc.Close()
	}
	if ln != nil {
		_ = ln.Close()
	}
}

func (s *LocalDNSService) refreshISPDNS() {
	if s.fetchISPFn == nil {
		return
	}
	ips := s.fetchISPFn()
	if len(ips) == 0 {
		return
	}
	s.mu.Lock()
	changed := len(ips) != len(s.ispDNS)
	if !changed {
		for i := range ips {
			if ips[i] != s.ispDNS[i] {
				changed = true
				break
			}
		}
	}
	if changed {
		s.ispDNS = ips
		// 运营商 DNS 切换时清理旧缓存以便新省/新运营商即时拿最优 CDN
		s.cache = make(map[string]localDNSCacheEntry)
		log.Printf("[LocalDNS] Updated carrier native DNS upstreams: %v", ips)
	}
	s.mu.Unlock()
}

func (s *LocalDNSService) getUpstreams() []string {
	s.mu.RLock()
	defer s.mu.RUnlock()
	out := make([]string, 0, len(s.ispDNS)+len(s.fallbackDNS))
	seen := make(map[string]bool)
	for _, u := range s.ispDNS {
		if !seen[u] {
			seen[u] = true
			out = append(out, u)
		}
	}
	for _, u := range s.fallbackDNS {
		if !seen[u] {
			seen[u] = true
			out = append(out, u)
		}
	}
	return out
}

func (s *LocalDNSService) serveUDP(pc net.PacketConn) {
	buf := make([]byte, 4096)
	for {
		n, raddr, err := pc.ReadFrom(buf)
		if err != nil {
			return
		}
		if n < 12 {
			continue
		}
		req := make([]byte, n)
		copy(req, buf[:n])
		go func(pkt []byte, peer net.Addr) {
			if resp := s.resolvePacket(pkt); len(resp) >= 12 {
				_, _ = pc.WriteTo(resp, peer)
			}
		}(req, raddr)
	}
}

func (s *LocalDNSService) serveTCP(ln net.Listener) {
	for {
		conn, err := ln.Accept()
		if err != nil {
			return
		}
		go s.handleTCPConn(conn)
	}
}

func (s *LocalDNSService) handleTCPConn(conn net.Conn) {
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(5 * time.Second))
	var hdr [2]byte
	if _, err := io.ReadFull(conn, hdr[:]); err != nil {
		return
	}
	qlen := int(binary.BigEndian.Uint16(hdr[:]))
	if qlen < 12 || qlen > 4096 {
		return
	}
	req := make([]byte, qlen)
	if _, err := io.ReadFull(conn, req); err != nil {
		return
	}
	resp := s.resolvePacket(req)
	if len(resp) < 12 {
		return
	}
	out := make([]byte, 2+len(resp))
	binary.BigEndian.PutUint16(out[:2], uint16(len(resp)))
	copy(out[2:], resp)
	_, _ = conn.Write(out)
}

func (s *LocalDNSService) resolvePacket(req []byte) []byte {
	key, ok := extractDNSQuestionKey(req)
	now := time.Now()
	if ok {
		s.mu.RLock()
		ent, hit := s.cache[key]
		s.mu.RUnlock()
		if hit && now.Before(ent.expiresAt) && len(ent.pkt) >= 12 {
			return cloneDNSRespWithID(ent.pkt, req[0], req[1])
		}
	}

	select {
	case s.sem <- struct{}{}:
		defer func() { <-s.sem }()
	case <-time.After(s.totalTimeout):
		return nil
	}

	// 二次查缓存，防止并发穿透同一域名重复向上游发包
	if ok {
		s.mu.RLock()
		ent, hit := s.cache[key]
		s.mu.RUnlock()
		if hit && time.Now().Before(ent.expiresAt) && len(ent.pkt) >= 12 {
			return cloneDNSRespWithID(ent.pkt, req[0], req[1])
		}
	}

	resp := s.hedgedForward(req)
	if len(resp) < 12 {
		return nil
	}
	if ok {
		if ttl, cacheable := extractDNSCacheTTL(resp); cacheable {
			s.putCache(key, resp, ttl)
		}
	}
	return cloneDNSRespWithID(resp, req[0], req[1])
}

func (s *LocalDNSService) putCache(key string, resp []byte, ttl time.Duration) {
	cp := make([]byte, len(resp))
	copy(cp, resp)
	exp := time.Now().Add(ttl)

	s.mu.Lock()
	if len(s.cache) >= localDNSCacheMax {
		now := time.Now()
		for k, v := range s.cache {
			if now.After(v.expiresAt) {
				delete(s.cache, k)
			}
		}
		if len(s.cache) >= localDNSCacheMax {
			removed := 0
			for k := range s.cache {
				delete(s.cache, k)
				removed++
				if removed >= 256 {
					break
				}
			}
		}
	}
	s.cache[key] = localDNSCacheEntry{pkt: cp, expiresAt: exp}
	s.mu.Unlock()
}

// hedgedForward 先向首选运营商本省 DNS 发包，若 hedgeDelay 内无回包立即并排拉起备选上游竞速。
func (s *LocalDNSService) hedgedForward(req []byte) []byte {
	upstreams := s.getUpstreams()
	if len(upstreams) == 0 {
		return nil
	}

	ctx, cancel := context.WithTimeout(context.Background(), s.totalTimeout)
	defer cancel()

	type fwdRes struct {
		pkt   []byte
		valid bool
	}
	resCh := make(chan fwdRes, len(upstreams))
	launch := func(target string) {
		go func(addr string) {
			pkt, ok := queryUpstreamUDP(ctx, addr, req)
			if !ok || len(pkt) < 12 {
				resCh <- fwdRes{nil, false}
				return
			}
			rc := int(pkt[3] & 0x0F)
			resCh <- fwdRes{pkt: pkt, valid: rc == 0 || rc == 3}
		}(target)
	}

	launch(upstreams[0])
	launchedSecondary := false
	secondaryCnt := 0

	startHedge := func() {
		if launchedSecondary || len(upstreams) <= 1 {
			return
		}
		launchedSecondary = true
		for i := 1; i < len(upstreams) && i <= 3; i++ {
			secondaryCnt++
			launch(upstreams[i])
		}
	}

	timer := time.NewTimer(s.hedgeDelay)
	defer timer.Stop()

	var fallbackPkt []byte
	pending := 1
	for pending > 0 || !launchedSecondary {
		select {
		case <-ctx.Done():
			return fallbackPkt
		case <-timer.C:
			startHedge()
			pending += secondaryCnt
			secondaryCnt = 0
		case r := <-resCh:
			pending--
			if r.valid {
				return r.pkt
			}
			if len(r.pkt) >= 12 && fallbackPkt == nil {
				fallbackPkt = r.pkt
			}
			// 若首包立刻报错（SERVFAIL/REFUSED/ICMP不可达），不等 300ms 直接拉起备选
			if !launchedSecondary && len(upstreams) > 1 {
				timer.Stop()
				startHedge()
				pending += secondaryCnt
				secondaryCnt = 0
			}
			if pending <= 0 && (launchedSecondary || len(upstreams) <= 1) {
				return fallbackPkt
			}
		}
	}
	return fallbackPkt
}

func queryUpstreamUDP(ctx context.Context, targetAddr string, req []byte) ([]byte, bool) {
	var d net.Dialer
	conn, err := d.DialContext(ctx, "udp", targetAddr)
	if err != nil {
		return nil, false
	}
	defer conn.Close()
	if dl, ok := ctx.Deadline(); ok {
		_ = conn.SetDeadline(dl)
	}
	if _, err := conn.Write(req); err != nil {
		return nil, false
	}
	buf := make([]byte, 4096)
	n, err := conn.Read(buf)
	if err != nil || n < 12 {
		return nil, false
	}
	if buf[0] != req[0] || buf[1] != req[1] {
		return nil, false
	}
	return buf[:n], true
}

func cloneDNSRespWithID(src []byte, id0, id1 byte) []byte {
	out := make([]byte, len(src))
	copy(out, src)
	out[0] = id0
	out[1] = id1
	return out
}

func skipDNSName(pkt []byte, off int) (int, bool) {
	steps := 0
	for off < len(pkt) && steps < 64 {
		steps++
		l := int(pkt[off])
		if l == 0 {
			return off + 1, true
		}
		if l&0xC0 == 0xC0 {
			if off+2 > len(pkt) {
				return 0, false
			}
			return off + 2, true
		}
		off += 1 + l
	}
	return 0, false
}

func extractDNSQuestionKey(pkt []byte) (string, bool) {
	if len(pkt) < 17 {
		return "", false
	}
	qd := binary.BigEndian.Uint16(pkt[4:6])
	if qd != 1 {
		return "", false
	}
	off := 12
	var labels []string
	for off < len(pkt) {
		l := int(pkt[off])
		if l == 0 {
			off++
			break
		}
		if l&0xC0 != 0 || off+1+l > len(pkt) {
			return "", false
		}
		labels = append(labels, strings.ToLower(string(pkt[off+1:off+1+l])))
		off += 1 + l
	}
	if off+4 > len(pkt) {
		return "", false
	}
	qtype := binary.BigEndian.Uint16(pkt[off : off+2])
	qclass := binary.BigEndian.Uint16(pkt[off+2 : off+4])
	if qclass != 1 {
		return "", false
	}
	return strings.Join(labels, ".") + "|" + strconv.Itoa(int(qtype)), true
}

func extractDNSCacheTTL(pkt []byte) (time.Duration, bool) {
	if len(pkt) < 12 {
		return 0, false
	}
	// Truncated 包（TC=1）不缓存
	if pkt[2]&0x02 != 0 {
		return 0, false
	}
	rcode := pkt[3] & 0x0F
	if rcode == 3 {
		return 15 * time.Second, true
	}
	if rcode != 0 {
		return 0, false
	}
	qd := int(binary.BigEndian.Uint16(pkt[4:6]))
	an := int(binary.BigEndian.Uint16(pkt[6:8]))
	off := 12
	for i := 0; i < qd; i++ {
		var ok bool
		off, ok = skipDNSName(pkt, off)
		if !ok || off+4 > len(pkt) {
			return 0, false
		}
		off += 4
	}
	if an == 0 {
		return 120 * time.Second, true
	}
	minTTL := uint32(600)
	foundTTL := false
	for i := 0; i < an; i++ {
		var ok bool
		off, ok = skipDNSName(pkt, off)
		if !ok || off+10 > len(pkt) {
			break
		}
		ttl := binary.BigEndian.Uint32(pkt[off+4 : off+8])
		rdlen := int(binary.BigEndian.Uint16(pkt[off+8 : off+10]))
		off += 10 + rdlen
		if off > len(pkt) {
			break
		}
		if !foundTTL || ttl < minTTL {
			minTTL = ttl
			foundTTL = true
		}
	}
	if !foundTTL || minTTL < 60 {
		minTTL = 60
	}
	if minTTL > 600 {
		minTTL = 600
	}
	return time.Duration(minTTL) * time.Second, true
}

var ofonoIPv4Re = regexp.MustCompile(`string\s+"([0-9]+\.[0-9]+\.[0-9]+\.[0-9]+)"`)

// parseOfonoDNSIPv4 从 oFono ConnectionContext.GetProperties 输出中提取可用 IPv4 运营商 DNS 地址 (带 :53)
func parseOfonoDNSIPv4(raw string) []string {
	var out []string
	seen := make(map[string]bool)
	pos := 0
	for {
		idx := strings.Index(raw[pos:], `"DomainNameServers"`)
		if idx < 0 {
			break
		}
		sub := raw[pos+idx:]
		endIdx := strings.Index(sub, "]")
		block := sub
		advance := len(sub)
		if endIdx > 0 {
			block = sub[:endIdx]
			advance = endIdx + 1
		}
		for _, m := range ofonoIPv4Re.FindAllStringSubmatch(block, -1) {
			if len(m) < 2 {
				continue
			}
			ip := net.ParseIP(strings.TrimSpace(m[1]))
			if ip == nil || ip.To4() == nil || ip.IsLoopback() || ip.IsUnspecified() || ip.IsPrivate() {
				continue
			}
			ep := ip.String() + ":53"
			if !seen[ep] {
				seen[ep] = true
				out = append(out, ep)
			}
		}
		pos += idx + advance
	}
	return out
}

func queryOfonoDNSIPv4() []string {
	for _, path := range []string{"/ril_0/context1", "/ril_1/context1"} {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		out, err := exec.CommandContext(ctx, "dbus-send", "--system", "--print-reply",
			"--dest=org.ofono", path, "org.ofono.ConnectionContext.GetProperties").Output()
		cancel()
		if err != nil {
			continue
		}
		if ips := parseOfonoDNSIPv4(string(out)); len(ips) > 0 {
			return ips
		}
	}
	return nil
}
