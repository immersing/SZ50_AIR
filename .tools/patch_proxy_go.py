# -*- coding: utf-8 -*-
p = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\admin-auth\proxy.go"
with open(p, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. proxyState 中添加 AutoSelectBest
old_state_fields = """	SubURL        string      `json:"sub_url,omitempty"`        // 兼容保留：最近使用的订阅链接
	SubUpdatedAt  time.Time   `json:"sub_updated_at,omitempty"` // 兼容保留：上次订阅更新时间"""

new_state_fields = """	SubURL        string      `json:"sub_url,omitempty"`        // 兼容保留：最近使用的订阅链接
	SubUpdatedAt  time.Time   `json:"sub_updated_at,omitempty"` // 兼容保留：上次订阅更新时间
	AutoSelectBest *bool      `json:"auto_select_best,omitempty"` // 自动选优主开关（缺省 = 开启）"""

assert old_state_fields in text, "old_state_fields not found"
text = text.replace(old_state_fields, new_state_fields, 1)

# 2. proxyStatus 中添加 AutoSelectBest
old_status_fields = """	SubURL        string      `json:"sub_url,omitempty"`
	SubUpdatedAt  string      `json:"sub_updated_at,omitempty"`"""

new_status_fields = """	SubURL        string      `json:"sub_url,omitempty"`
	SubUpdatedAt  string      `json:"sub_updated_at,omitempty"`
	AutoSelectBest bool       `json:"auto_select_best"`"""

assert old_status_fields in text, "old_status_fields not found"
text = text.replace(old_status_fields, new_status_fields, 1)

# 3. 添加 autoSelectBestEnabled 辅助方法
old_method_anchor = """func (m *proxyManager) bypassEnabled() bool {"""

new_helper = """func (m *proxyManager) autoSelectBestEnabled() bool {
	if m.state.AutoSelectBest == nil {
		return true
	}
	return *m.state.AutoSelectBest
}

func (m *proxyManager) bypassEnabled() bool {"""

assert old_method_anchor in text, "old_method_anchor not found"
text = text.replace(old_method_anchor, new_helper, 1)

# 4. status 赋值处添加 AutoSelectBest
old_status_assign = """			SubURL:        m.state.SubURL,
			SubUpdatedAt:  subUpdated,"""

new_status_assign = """			SubURL:        m.state.SubURL,
			SubUpdatedAt:  subUpdated,
			AutoSelectBest: m.autoSelectBestEnabled(),"""

assert old_status_assign in text, "old_status_assign not found"
text = text.replace(old_status_assign, new_status_assign, 1)

# 5. 添加 case "/auto-best/toggle":
old_switch_anchor = """	switch subpath {
	case "", "/":"""

new_switch_case = """	switch subpath {
	case "/auto-best/toggle":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Enabled bool `json:"enabled"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "Invalid JSON")
			return
		}
		m.mu.Lock()
		en := req.Enabled
		m.state.AutoSelectBest = &en
		_ = m.saveState()
		m.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "auto_select_best": en})
		return
	case "", "/":"""

assert old_switch_anchor in text, "old_switch_anchor not found"
text = text.replace(old_switch_anchor, new_switch_case, 1)

# 6. 修改 case "/sub/auto-best": 支持 select_best 开关控制
old_sub_auto_best = """	case "/sub/auto-best":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubID string `json:"sub_id"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		targetSubID := strings.TrimSpace(req.SubID)

		m.mu.RLock()
		subNodes := make([]ProxyNode, 0)
		for _, n := range m.state.Nodes {
			if n.Source == "subscription" {
				if targetSubID == "" || n.SubID == targetSubID {
					subNodes = append(subNodes, n)
				}
			}
		}
		m.mu.RUnlock()

		if len(subNodes) == 0 {
			writeProxyJSONError(w, 400, "当前没有可测速的订阅节点")
			return
		}

		type pingRes struct {
			id      string
			node    ProxyNode
			latency int
			err     error
		}
		ch := make(chan pingRes, len(subNodes))
		var wg sync.WaitGroup
		for _, n := range subNodes {
			wg.Add(1)
			go func(node ProxyNode) {
				defer wg.Done()
				lat, err := m.testLatency(node.Server, node.Port)
				ch <- pingRes{id: node.ID, node: node, latency: lat, err: err}
			}(n)
		}
		wg.Wait()
		close(ch)

		bestLatency := 999999
		var bestNode *ProxyNode

		m.mu.Lock()
		for res := range ch {
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == res.id {
					if res.err == nil {
						m.state.Nodes[i].LatencyMS = res.latency
						if res.latency > 0 && res.latency < bestLatency {
							bestLatency = res.latency
							nodeCopy := m.state.Nodes[i]
							bestNode = &nodeCopy
						}
					} else {
						m.state.Nodes[i].LatencyMS = -1
					}
					break
				}
			}
		}

		if bestNode == nil {
			_ = m.saveState()
			m.mu.Unlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":    false,
				"error": "所有订阅节点连接测试均失败或超时，未切换当前节点",
			})
			return
		}

		m.state.ActiveNodeID = bestNode.ID
		m.syncActiveNodeFieldsLocked()
		if m.state.Enabled {
			if err := m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":           true,
			"best_id":      bestNode.ID,
			"best_name":    bestNode.Name,
			"latency_ms":   bestLatency,
			"tested_count": len(subNodes),
		})"""

new_sub_auto_best = """	case "/sub/auto-best":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubID      string `json:"sub_id"`
			SelectBest *bool  `json:"select_best"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		targetSubID := strings.TrimSpace(req.SubID)

		m.mu.RLock()
		subNodes := make([]ProxyNode, 0)
		for _, n := range m.state.Nodes {
			if n.Source == "subscription" {
				if targetSubID == "" || n.SubID == targetSubID {
					subNodes = append(subNodes, n)
				}
			}
		}
		shouldSelect := m.autoSelectBestEnabled()
		if req.SelectBest != nil {
			shouldSelect = *req.SelectBest
		}
		m.mu.RUnlock()

		if len(subNodes) == 0 {
			writeProxyJSONError(w, 400, "当前没有可测速的订阅节点")
			return
		}

		type pingRes struct {
			id      string
			node    ProxyNode
			latency int
			err     error
		}
		ch := make(chan pingRes, len(subNodes))
		var wg sync.WaitGroup
		for _, n := range subNodes {
			wg.Add(1)
			go func(node ProxyNode) {
				defer wg.Done()
				lat, err := m.testLatency(node.Server, node.Port)
				ch <- pingRes{id: node.ID, node: node, latency: lat, err: err}
			}(n)
		}
		wg.Wait()
		close(ch)

		bestLatency := 999999
		var bestNode *ProxyNode

		m.mu.Lock()
		for res := range ch {
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == res.id {
					if res.err == nil {
						m.state.Nodes[i].LatencyMS = res.latency
						if res.latency > 0 && res.latency < bestLatency {
							bestLatency = res.latency
							nodeCopy := m.state.Nodes[i]
							bestNode = &nodeCopy
						}
					} else {
						m.state.Nodes[i].LatencyMS = -1
					}
					break
				}
			}
		}

		if bestNode == nil {
			_ = m.saveState()
			m.mu.Unlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":    false,
				"error": "所有订阅节点连接测试均失败或超时，未切换当前节点",
			})
			return
		}

		if !shouldSelect {
			// 未开启自动选优：仅测速刷新节点延迟，不切换活动节点
			_ = m.saveState()
			m.mu.Unlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":           true,
				"selected":     false,
				"best_id":      bestNode.ID,
				"best_name":    bestNode.Name,
				"latency_ms":   bestLatency,
				"tested_count": len(subNodes),
			})
			return
		}

		// 开启自动选优：切换至最优节点
		m.state.ActiveNodeID = bestNode.ID
		m.syncActiveNodeFieldsLocked()
		if m.state.Enabled {
			if err := m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":           true,
			"selected":     true,
			"best_id":      bestNode.ID,
			"best_name":    bestNode.Name,
			"latency_ms":   bestLatency,
			"tested_count": len(subNodes),
		})"""

assert old_sub_auto_best in text, "old_sub_auto_best not found"
text = text.replace(old_sub_auto_best, new_sub_auto_best, 1)

with open(p, 'w', encoding='utf-8') as f:
    f.write(text)

print("Updated proxy.go successfully.")
