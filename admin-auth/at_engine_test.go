package main

import (
	"testing"
)

func TestParseNrServing(t *testing.T) {
	raw := `
41-524910-682,0--6191--691--120-0,0-60-2101665-18485252,2-0,0-0-0-0-0-1819-24-5-0-0-2000-800-7-2-6-4-18--76-6-0-0-0-0-0-0,3,32,460,0--4212,0-6188-26448-26448-528960-60-528960-8-2-1-0,-6191,-691,385-1,1-0-6351-2-15-1

OK
`
	cell := parseNrServing(raw)
	if cell == nil {
		t.Fatalf("expected cell, got nil")
	}
	if cell.Band != "41" {
		t.Errorf("expected Band 41, got %s", cell.Band)
	}
	if cell.ARFCN != "524910" {
		t.Errorf("expected ARFCN 524910, got %s", cell.ARFCN)
	}
	if cell.PCI != "682" {
		t.Errorf("expected PCI 682, got %s", cell.PCI)
	}
	if cell.RSRP != "-61.9" {
		t.Errorf("expected RSRP -61.9, got %s", cell.RSRP)
	}
	if cell.RSRQ != "-6.9" {
		t.Errorf("expected RSRQ -6.9, got %s", cell.RSRQ)
	}
	if cell.SINR != "12.0" {
		t.Errorf("expected SINR 12.0, got %s", cell.SINR)
	}
}

func TestParseNrNeighbours(t *testing.T) {
	raw := `
41,41-524910,524910-477,638--7151,-7803--1819,-2551-265,103-32,32-1,1--3668,-3668-0,0-255,255

OK
`
	cells := parseNrNeighbours(raw)
	if len(cells) != 2 {
		t.Fatalf("expected 2 cells, got %d", len(cells))
	}
	if cells[0].PCI != "477" || cells[0].Band != "41" {
		t.Errorf("cell[0] mismatch: %+v", cells[0])
	}
	if cells[1].PCI != "638" || cells[1].Band != "41" {
		t.Errorf("cell[1] mismatch: %+v", cells[1])
	}
}

func TestParseQoS(t *testing.T) {
	raw := `
+CGEQOSRDP: 1,8,0,0,0,0,500000,60000

OK
`
	qos := parseQoS(raw)
	if qos.Qci != 8 || qos.DL != 500000 || qos.UL != 60000 {
		t.Errorf("qos mismatch: %+v", qos)
	}
}

func TestParseLteServing(t *testing.T) {
	raw := `
40-38950-89--8180--772--12600-1-5-0--32647010-421270-42-0,0-0,0,0-0-0-0-0-0-0-0-0-1--8213--8180-0-0-24793-5-2400-2200-4400-4525-2100--600-1500-0--5500--5500-0,3,16,460,0-23300-38950-23300-0-1-1-1-0,28,0-0,28,0-1897-0-0-0-0-0--735--772-21-22

OK
`
	cell := parseLteServing(raw)
	if cell == nil {
		t.Fatalf("expected cell, got nil")
	}
	if cell.Band != "40" {
		t.Errorf("expected Band 40, got %s", cell.Band)
	}
	if cell.ARFCN != "38950" {
		t.Errorf("expected ARFCN 38950, got %s", cell.ARFCN)
	}
	if cell.PCI != "89" {
		t.Errorf("expected PCI 89, got %s", cell.PCI)
	}
	if cell.RSRP != "-81.8" {
		t.Errorf("expected RSRP -81.8, got %s", cell.RSRP)
	}
	if cell.RSRQ != "-7.7" {
		t.Errorf("expected RSRQ -7.7, got %s", cell.RSRQ)
	}
	if cell.SINR != "21.0" {
		t.Errorf("expected SINR 21.0, got %s", cell.SINR)
	}
}

func TestParseCesq(t *testing.T) {
	raw := `
+CESQ: 99,99,255,255,32,59,255,255,255

OK
`
	cell := parseCesq(raw)
	if cell == nil {
		t.Fatalf("expected cell, got nil")
	}
	if cell.RSRP != "-81.0" {
		t.Errorf("expected RSRP -81.0, got %s", cell.RSRP)
	}
	if cell.RSRQ != "-3.5" {
		t.Errorf("expected RSRQ -3.5, got %s", cell.RSRQ)
	}
}
