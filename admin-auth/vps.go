package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"os"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"

	"golang.org/x/crypto/ssh"
)

type vpsConfig struct {
	Name      string `json:"name"`
	Host      string `json:"host"`
	SSHPort   int    `json:"ssh_port"`
	ProxyPort int    `json:"proxy_port"`
	Username  string `json:"username"`
	Password  string `json:"password,omitempty"`
}

type vpsStatusResp struct {
	OK          bool   `json:"ok"`
	Configured  bool   `json:"configured"`
	Name        string `json:"name"`
	Host        string `json:"host"`
	SSHPort     int    `json:"ssh_port"`
	ProxyPort   int    `json:"proxy_port"`
	Username    string `json:"username"`
	HasPassword bool   `json:"has_password"`
	LatencyMS   int    `json:"latency_ms"`
	ProxyOpen   bool   `json:"proxy_open"`
	SingBox     string `json:"sing_box,omitempty"`
	BBR         string `json:"bbr,omitempty"`
	Uptime      string `json:"uptime,omitempty"`
	TrafficMon  string `json:"traffic_month,omitempty"`
	Error       string `json:"error,omitempty"`
}

type vpsService struct {
	mu      sync.RWMutex
	cfgPath string
	cfg     vpsConfig
}

var vpsManager = &vpsService{
	cfgPath: "/home/root/admin-auth/vps.json",
}

func (v *vpsService) start() {
	v.mu.Lock()
	defer v.mu.Unlock()
	v.loadLocked()
}

func (v *vpsService) loadLocked() {
	data, err := os.ReadFile(v.cfgPath)
	if err != nil {
		return
	}
	var c vpsConfig
	if json.Unmarshal(data, &c) == nil {
		v.normalizeConfig(&c)
		v.cfg = c
	}
}

func (v *vpsService) normalizeConfig(c *vpsConfig) {
	c.Name = strings.TrimSpace(c.Name)
	c.Host = strings.TrimSpace(c.Host)
	c.Username = strings.TrimSpace(c.Username)
	if c.Name == "" && c.Host != "" {
		c.Name = "Azure-KR"
	}
	if c.SSHPort <= 0 || c.SSHPort > 65535 {
		c.SSHPort = 22
	}
	if c.ProxyPort <= 0 || c.ProxyPort > 65535 {
		c.ProxyPort = 443
	}
	if c.Username == "" {
		c.Username = "azureuser"
	}
}

func (v *vpsService) saveLocked() error {
	data, err := json.MarshalIndent(v.cfg, "", "  ")
	if err != nil {
		return err
	}
	return writeFileAtomic(v.cfgPath, data, 0600)
}

func (v *vpsService) getSafeSnapshot() (vpsConfig, bool) {
	v.mu.RLock()
	defer v.mu.RUnlock()
	c := v.cfg
	hasPwd := c.Password != ""
	c.Password = ""
	return c, hasPwd
}

func (v *vpsService) runSSH(cmd string, timeout time.Duration) (string, error) {
	v.mu.RLock()
	c := v.cfg
	v.mu.RUnlock()

	if c.Host == "" || c.Username == "" || c.Password == "" {
		return "", fmt.Errorf("请先配置服务器 IP、用户名和 SSH 密码")
	}
	if timeout <= 0 {
		timeout = 12 * time.Second
	}

	sshCfg := &ssh.ClientConfig{
		User:            c.Username,
		Auth:            []ssh.AuthMethod{ssh.Password(c.Password)},
		HostKeyCallback: ssh.InsecureIgnoreHostKey(),
		Timeout:         6 * time.Second,
	}

	addr := net.JoinHostPort(c.Host, strconv.Itoa(c.SSHPort))
	client, err := ssh.Dial("tcp", addr, sshCfg)
	if err != nil {
		return "", fmt.Errorf("SSH 连接失败: %v", err)
	}
	defer client.Close()

	session, err := client.NewSession()
	if err != nil {
		return "", fmt.Errorf("创建 SSH 会话失败: %v", err)
	}
	defer session.Close()

	var stdout, stderr bytes.Buffer
	session.Stdout = &stdout
	session.Stderr = &stderr

	done := make(chan error, 1)
	go func() {
		done <- session.Run(cmd)
	}()

	select {
	case err := <-done:
		out := strings.TrimSpace(stdout.String())
		errOut := strings.TrimSpace(stderr.String())
		if err != nil {
			if out != "" {
				return out, fmt.Errorf("%v: %s", err, errOut)
			}
			return errOut, err
		}
		if out == "" && errOut != "" {
			return errOut, nil
		}
		return out, nil
	case <-time.After(timeout):
		_ = session.Signal(ssh.SIGKILL)
		return "", fmt.Errorf("命令执行超时（>%ds）", int(timeout.Seconds()))
	}
}

var ansiStripRe = regexp.MustCompile(`\x1b\[[0-9;]*[a-zA-Z]`)
var shareLinkRe = regexp.MustCompile(`(vless|vmess|trojan|ss)://[^\s'"<>]+`)

func stripANSI(s string) string {
	return ansiStripRe.ReplaceAllString(s, "")
}

func wrapSudoCommand(c vpsConfig, inner string) string {
	// 通过 stdin 传入密码执行 sudo -S，避免交互阻塞
	escapedPwd := strings.ReplaceAll(c.Password, "'", "'\"'\"'")
	return fmt.Sprintf("printf '%%s\\n' '%s' | sudo -S -p '' bash -c %q", escapedPwd, inner)
}

// whitelist action -> (command, timeout, needsSudo)
func resolveVPSAction(action string) (string, time.Duration, bool, error) {
	switch action {
	case "status_detail":
		cmd := `echo "SB=$(systemctl is-active sing-box 2>/dev/null || echo inactive)"
echo "BBR=$(sysctl -n net.ipv4.tcp_congestion_control 2>/dev/null || echo unknown)"
echo "UP=$(uptime -p 2>/dev/null || uptime)"
if command -v vnstat >/dev/null 2>&1; then
  vnstat -m 2>/dev/null | tail -n 3 | head -n 1 | awk '{print "MON=" $8 " " $9}'
else
  echo "MON=未安装vnstat"
fi`
		return cmd, 10 * time.Second, false, nil
	case "restart_singbox":
		return "systemctl restart sing-box && sleep 1 && systemctl is-active sing-box && ss -tlnp | grep sing-box", 12 * time.Second, true, nil
	case "get_url", "sync_node":
		return "sing-box url 2>/dev/null", 10 * time.Second, true, nil
	case "vnstat":
		cmd := `if ! command -v vnstat >/dev/null 2>&1; then
  echo "服务器尚未安装 vnstat，请执行: apt update && apt install -y vnstat"
else
  echo "=== 月度流量统计 ==="
  vnstat -m
  echo ""
  echo "=== 近 7 天明细 ==="
  vnstat -d | tail -n 10
fi`
		return cmd, 10 * time.Second, false, nil
	case "check_unlock":
		cmd := `echo "公网 IP: $(curl -s -m 4 https://api.ipify.org)"
echo -n "Google:      "; curl -sI -m 5 https://www.google.com | head -n 1
echo -n "ChatGPT Web: "; curl -sI -m 5 https://chatgpt.com | head -n 1
echo -n "OpenAI API:  "; curl -s -m 5 https://api.openai.com/v1/models | grep -q 'Missing bearer' && echo "OK (可用)" || echo "受限/异常"
echo -n "YouTube:     "; curl -sI -m 5 https://www.youtube.com | head -n 1`
		return cmd, 20 * time.Second, false, nil
	case "sys_update":
		return "DEBIAN_FRONTEND=noninteractive apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y -qq && echo '系统安全更新完成'", 60 * time.Second, true, nil
	case "singbox_log":
		return "journalctl -u sing-box -n 30 --no-pager 2>/dev/null || echo '暂无日志'", 10 * time.Second, true, nil
	case "sys_resources":
		cmd := `echo "=== 运行负载 ==="
uptime
echo ""
echo "=== 内存使用 ==="
free -h
echo ""
echo "=== 磁盘占用 ==="
df -h /`
		return cmd, 10 * time.Second, false, nil
	default:
		return "", 0, false, fmt.Errorf("不支持的操作: %s", action)
	}
}

var allowedSNIs = map[string]bool{
	"www.microsoft.com":   true,
	"cloudflare.com":      true,
	"gateway.icloud.com":  true,
	"learn.microsoft.com": true,
	"itunes.apple.com":    true,
}

func buildSwitchSNICommand(sni string) (string, error) {
	sni = strings.TrimSpace(strings.ToLower(sni))
	if !allowedSNIs[sni] {
		return "", fmt.Errorf("不支持的伪装域名: %s", sni)
	}
	cmd := fmt.Sprintf(`CONF=$(ls /etc/sing-box/conf/VLESS-REALITY-*.json 2>/dev/null | head -n 1)
if [ -z "$CONF" ]; then echo "未找到 VLESS-REALITY 配置文件"; exit 1; fi
sed -i -E 's/"(server_name|server)": "[^"]+"/"\1": "%s"/g' "$CONF"
systemctl restart sing-box
sleep 1
sing-box url 2>/dev/null`, sni)
	return cmd, nil
}

func (v *vpsService) syncLinkToProxy(rawOutput string) (string, error) {
	clean := stripANSI(rawOutput)
	match := shareLinkRe.FindString(clean)
	if match == "" {
		return "", fmt.Errorf("未在输出中找到有效节点链接")
	}
	parsed, err := parseProxyLink(match)
	if err != nil {
		return "", fmt.Errorf("解析节点链接失败: %v", err)
	}

	proxyService.mu.Lock()
	defer proxyService.mu.Unlock()

	nodeName := parsed.Name
	if nodeName == "" || strings.HasPrefix(nodeName, "233boy-") {
		nodeName = "Azure-KR-SelfHosted"
	}

	// 优先更新同服务器同端口的已有自定义节点，避免重复堆积
	targetID := ""
	for i := range proxyService.state.Nodes {
		n := &proxyService.state.Nodes[i]
		if n.Source != "subscription" && n.Server == parsed.Server && n.Port == parsed.Port {
			n.Name = nodeName
			n.Protocol = parsed.Protocol
			n.Link = match
			n.AddedAt = time.Now()
			targetID = n.ID
			break
		}
	}
	if targetID == "" {
		targetID = fmt.Sprintf("vps-%d", time.Now().Unix())
		proxyService.state.Nodes = append(proxyService.state.Nodes, ProxyNode{
			ID:        targetID,
			Name:      nodeName,
			Protocol:  parsed.Protocol,
			Server:    parsed.Server,
			Port:      parsed.Port,
			Link:      match,
			LatencyMS: -1,
			AddedAt:   time.Now(),
			Source:    "custom",
		})
	}
	proxyService.state.ActiveNodeID = targetID
	proxyService.state.Enabled = true
	proxyService.syncActiveNodeFieldsLocked()
	if err := proxyService.applyLocked(); err != nil {
		proxyService.lastError = err.Error()
		_ = proxyService.saveState()
		return match, fmt.Errorf("节点已导入但重载代理失败: %v", err)
	}
	proxyService.lastError = ""
	_ = proxyService.saveState()
	return match, nil
}

func (v *vpsService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	sub := strings.TrimPrefix(r.URL.Path, "/air-api/vps")

	switch sub {
	case "/config":
		if r.Method == http.MethodGet {
			snap, hasPwd := v.getSafeSnapshot()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":           true,
				"configured":   snap.Host != "",
				"name":         snap.Name,
				"host":         snap.Host,
				"ssh_port":     snap.SSHPort,
				"proxy_port":   snap.ProxyPort,
				"username":     snap.Username,
				"has_password": hasPwd,
			})
			return
		}
		if r.Method == http.MethodPost {
			var req vpsConfig
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
				writeProxyJSONError(w, 400, "无效的 JSON 请求")
				return
			}
			v.mu.Lock()
			if strings.TrimSpace(req.Password) == "" {
				req.Password = v.cfg.Password
			}
			v.normalizeConfig(&req)
			if req.Host == "" {
				v.mu.Unlock()
				writeProxyJSONError(w, 400, "服务器 IP 不能为空")
				return
			}
			v.cfg = req
			err := v.saveLocked()
			v.mu.Unlock()
			if err != nil {
				writeProxyJSONError(w, 500, fmt.Sprintf("保存配置失败: %v", err))
				return
			}
			snap, hasPwd := v.getSafeSnapshot()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":           true,
				"name":         snap.Name,
				"host":         snap.Host,
				"ssh_port":     snap.SSHPort,
				"proxy_port":   snap.ProxyPort,
				"username":     snap.Username,
				"has_password": hasPwd,
			})
			return
		}
		writeProxyJSONError(w, 405, "Method not allowed")

	case "/status":
		if r.Method != http.MethodGet {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		snap, hasPwd := v.getSafeSnapshot()
		resp := vpsStatusResp{
			OK:          true,
			Configured:  snap.Host != "",
			Name:        snap.Name,
			Host:        snap.Host,
			SSHPort:     snap.SSHPort,
			ProxyPort:   snap.ProxyPort,
			Username:    snap.Username,
			HasPassword: hasPwd,
			LatencyMS:   -1,
		}
		if snap.Host != "" {
			start := time.Now()
			conn, err := net.DialTimeout("tcp", net.JoinHostPort(snap.Host, strconv.Itoa(snap.ProxyPort)), 3*time.Second)
			if err == nil {
				conn.Close()
				resp.ProxyOpen = true
				resp.LatencyMS = int(time.Since(start).Milliseconds())
			}
			if r.URL.Query().Get("detail") == "1" && hasPwd {
				cmd, timeout, _, _ := resolveVPSAction("status_detail")
				out, err := v.runSSH(cmd, timeout)
				if err != nil {
					resp.Error = err.Error()
				} else {
					for _, line := range strings.Split(out, "\n") {
						line = strings.TrimSpace(line)
						if strings.HasPrefix(line, "SB=") {
							resp.SingBox = strings.TrimPrefix(line, "SB=")
						} else if strings.HasPrefix(line, "BBR=") {
							resp.BBR = strings.TrimPrefix(line, "BBR=")
						} else if strings.HasPrefix(line, "UP=") {
							resp.Uptime = strings.TrimPrefix(line, "UP=")
						} else if strings.HasPrefix(line, "MON=") {
							resp.TrafficMon = strings.TrimPrefix(line, "MON=")
						}
					}
				}
			}
		}
		_ = json.NewEncoder(w).Encode(resp)

	case "/exec":
		if r.Method != http.MethodPost {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Action string `json:"action"`
			SNI    string `json:"sni,omitempty"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "无效的请求体")
			return
		}
		var (
			rawCmd    string
			timeout   time.Duration
			needsSudo bool
			err       error
		)
		if req.Action == "switch_sni" {
			rawCmd, err = buildSwitchSNICommand(req.SNI)
			timeout = 15 * time.Second
			needsSudo = true
		} else {
			rawCmd, timeout, needsSudo, err = resolveVPSAction(req.Action)
		}
		if err != nil {
			writeProxyJSONError(w, 400, err.Error())
			return
		}
		v.mu.RLock()
		cfgCopy := v.cfg
		v.mu.RUnlock()
		if needsSudo && strings.ToLower(cfgCopy.Username) != "root" {
			rawCmd = wrapSudoCommand(cfgCopy, rawCmd)
		}

		out, runErr := v.runSSH(rawCmd, timeout)
		cleanOut := stripANSI(out)
		result := map[string]interface{}{
			"ok":     runErr == nil,
			"action": req.Action,
			"output": cleanOut,
		}
		if runErr != nil {
			result["error"] = runErr.Error()
			_ = json.NewEncoder(w).Encode(result)
			return
		}
		if req.Action == "get_url" || req.Action == "switch_sni" {
			if link := shareLinkRe.FindString(cleanOut); link != "" {
				result["link"] = link
			}
		} else if req.Action == "sync_node" {
			link, syncErr := v.syncLinkToProxy(cleanOut)
			if syncErr != nil {
				result["ok"] = false
				result["error"] = syncErr.Error()
			} else {
				result["link"] = link
				result["synced"] = true
			}
		}
		_ = json.NewEncoder(w).Encode(result)

	default:
		writeProxyJSONError(w, 404, "Not found")
	}
}
