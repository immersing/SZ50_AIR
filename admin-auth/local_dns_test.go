package main

import (
	"encoding/binary"
	"net"
	"sync/atomic"
	"testing"
	"time"
)

func TestParseOfonoDNSIPv4(t *testing.T) {
	sample := `
               dict entry(
                  string "Address"
                  variant                      string "10.63.246.156"
               )
               dict entry(
                  string "DomainNameServers"
                  variant                      array [
                        string "127.0.0.1"
                        string "218.85.157.99"
                        string "218.85.152.99"
                     ]
               )
      dict entry(
         string "IPv6.Settings"
         variant             array [
               dict entry(
                  string "DomainNameServers"
                  variant                      array [
                        string "240e:0014:e000:0000:0000:0000:0000:0001"
                     ]
               )
         ]
      )
`
	got := parseOfonoDNSIPv4(sample)
	if len(got) != 2 || got[0] != "218.85.157.99:53" || got[1] != "218.85.152.99:53" {
		t.Fatalf("unexpected parsed carrier DNS: %+v", got)
	}

	// IPv6.Settings 排在前面时也必须能继续扫描并提取后面的 IPv4 DNS
	v6First := `
      dict entry(
         string "IPv6.Settings"
         variant             array [
               dict entry(
                  string "DomainNameServers"
                  variant                      array [
                        string "240e:0014:e000:0000:0000:0000:0000:0001"
                     ]
               )
         ]
      )
      dict entry(
         string "Settings"
         variant             array [
               dict entry(
                  string "DomainNameServers"
                  variant                      array [
                        string "218.85.157.99"
                     ]
               )
         ]
      )
`
	got2 := parseOfonoDNSIPv4(v6First)
	if len(got2) != 1 || got2[0] != "218.85.157.99:53" {
		t.Fatalf("expected IPv4 DNS parsed even when IPv6.Settings appears first, got %+v", got2)
	}
}

func buildTestDNSQueryPacket(id0, id1 byte, host string) []byte {
	pkt := []byte{id0, id1, 0x01, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}
	for _, lbl := range []string{"www", "bilibili", "com"} {
		pkt = append(pkt, byte(len(lbl)))
		pkt = append(pkt, lbl...)
	}
	return append(pkt, 0x00, 0x00, 0x01, 0x00, 0x01)
}

func TestLocalDNSServiceHedgeAndCache(t *testing.T) {
	// 上游 1：黑洞服务器（收包不回包，模拟单包丢失）
	bh, err := net.ListenPacket("udp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer bh.Close()
	go func() {
		buf := make([]byte, 512)
		for {
			if _, _, err := bh.ReadFrom(buf); err != nil {
				return
			}
		}
	}()

	// 上游 2：正常响应服务器，带 120s TTL A 记录
	okUp, err := net.ListenPacket("udp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer okUp.Close()
	var upstreamHits int32
	go func() {
		buf := make([]byte, 512)
		for {
			n, peer, err := okUp.ReadFrom(buf)
			if err != nil {
				return
			}
			atomic.AddInt32(&upstreamHits, 1)
			// 构造合法最小 DNS 响应 (12 header + question + 1 answer)
			resp := make([]byte, n)
			copy(resp, buf[:n])
			resp[2] = 0x81
			resp[3] = 0x80
			resp[6] = 0x00
			resp[7] = 0x01
			ans := []byte{
				0xC0, 0x0C, // Name pointer to offset 12
				0x00, 0x01, // Type A
				0x00, 0x01, // Class IN
				0x00, 0x00, 0x00, 0x78, // TTL 120s
				0x00, 0x04, // RDLEN 4
				14, 17, 92, 71,
			}
			resp = append(resp, ans...)
			_, _ = okUp.WriteTo(resp, peer)
		}
	}()

	svc := newLocalDNSService()
	svc.ispDNS = []string{bh.LocalAddr().String(), okUp.LocalAddr().String()}
	svc.fallbackDNS = nil
	svc.hedgeDelay = 80 * time.Millisecond
	svc.totalTimeout = 1 * time.Second

	// 1. 首次查询触发竞速快重传，命中上游 2
	req1 := buildTestDNSQueryPacket(0xAA, 0xBB, "www.bilibili.com")
	start := time.Now()
	resp1 := svc.resolvePacket(req1)
	if len(resp1) < 16 || resp1[0] != 0xAA || resp1[1] != 0xBB {
		t.Fatalf("unexpected first response len=%d", len(resp1))
	}
	if d := time.Since(start); d > 500*time.Millisecond {
		t.Fatalf("hedged failover took too long: %v", d)
	}
	if atomic.LoadInt32(&upstreamHits) != 1 {
		t.Fatalf("expected 1 upstream hit, got %d", atomic.LoadInt32(&upstreamHits))
	}

	// 2. 二次查询应直接命中内存缓存，零上游请求且重写 Transaction ID
	req2 := buildTestDNSQueryPacket(0x11, 0x22, "www.bilibili.com")
	resp2 := svc.resolvePacket(req2)
	if len(resp2) != len(resp1) || resp2[0] != 0x11 || resp2[1] != 0x22 {
		t.Fatalf("cached response ID rewrite failed: %x %x", resp2[0], resp2[1])
	}
	if binary.BigEndian.Uint16(resp2[6:8]) != 1 {
		t.Fatalf("expected ancount=1")
	}
	if atomic.LoadInt32(&upstreamHits) != 1 {
		t.Fatalf("cached query must not hit upstream again, hits=%d", atomic.LoadInt32(&upstreamHits))
	}

	// 3. 验证 4 个上游时第 4 个（下标 3）同样可参与竞速并命中
	svc4 := newLocalDNSService()
	svc4.ispDNS = []string{bh.LocalAddr().String(), bh.LocalAddr().String()}
	svc4.fallbackDNS = []string{bh.LocalAddr().String(), okUp.LocalAddr().String()}
	svc4.hedgeDelay = 60 * time.Millisecond
	svc4.totalTimeout = 1 * time.Second
	resp4 := svc4.resolvePacket(buildTestDNSQueryPacket(0x33, 0x44, "www.bilibili.com"))
	if len(resp4) < 16 || resp4[0] != 0x33 || resp4[1] != 0x44 {
		t.Fatalf("expected 4th upstream (index 3) to respond during hedge, got len=%d", len(resp4))
	}
}
