package main

import (
	"bytes"
	"net/http/httptest"
	"testing"
)

func TestUnisocDiagEncodeDecode(t *testing.T) {
	sn := uint32(1001)
	cmdType := DiagCmdSystem
	subtype := uint8(0x01)
	payload := []byte{0x01, 0x02, DiagFlag, 0x03, DiagEscape, 0x04}

	// 1. 编码
	encoded := EncodeDiagFrame(sn, cmdType, subtype, payload)
	if len(encoded) == 0 {
		t.Fatalf("encoded frame is empty")
	}
	if encoded[0] != DiagFlag || encoded[len(encoded)-1] != DiagFlag {
		t.Fatalf("frame does not start/end with 0x7E flag")
	}

	// 验证中间是否存在未转义的 0x7E 或 0x7D
	inner := encoded[1 : len(encoded)-1]
	for i, b := range inner {
		if b == DiagFlag {
			t.Fatalf("found unescaped 0x7E at index %d", i)
		}
	}

	// 2. 解码
	decoded, err := DecodeDiagFrame(encoded)
	if err != nil {
		t.Fatalf("decode failed: %v", err)
	}

	if decoded.Header.SN != sn {
		t.Fatalf("expected SN %d, got %d", sn, decoded.Header.SN)
	}
	if decoded.Header.Type != cmdType {
		t.Fatalf("expected Type 0x%02x, got 0x%02x", cmdType, decoded.Header.Type)
	}
	if decoded.Header.Subtype != subtype {
		t.Fatalf("expected Subtype 0x%02x, got 0x%02x", subtype, decoded.Header.Subtype)
	}
	if !bytes.Equal(decoded.Payload, payload) {
		t.Fatalf("expected payload %v, got %v", payload, decoded.Payload)
	}
}

func TestUnisocDiagStatusHTTP(t *testing.T) {
	diag := NewUnisocDiagEngine("/dev/null")
	req := httptest.NewRequest("GET", "/air-api/diag/status", nil)
	w := httptest.NewRecorder()

	diag.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200, got %d", w.Code)
	}
	body := w.Body.String()
	if !bytes.Contains([]byte(body), []byte("Unisoc V510")) {
		t.Fatalf("expected Unisoc V510 in body, got: %s", body)
	}
}
