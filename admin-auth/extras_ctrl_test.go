package main

import (
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestNightWindowAndConnmanMaxStations(t *testing.T) {
	t1 := time.Date(2026, 12, 3, 23, 30, 0, 0, time.Local)
	t2 := time.Date(2026, 12, 3, 6, 59, 0, 0, time.Local)
	t3 := time.Date(2026, 12, 3, 12, 0, 0, 0, time.Local)
	if !isInNightWindow(t1, "23:00", "07:00") || !isInNightWindow(t2, "23:00", "07:00") {
		t.Fatalf("expected 23:30 and 06:59 to be inside 23:00-07:00")
	}
	if isInNightWindow(t3, "23:00", "07:00") {
		t.Fatalf("expected 12:00 to be outside 23:00-07:00")
	}

	dir := t.TempDir()
	settings := filepath.Join(dir, "settings")
	if err := os.WriteFile(settings, []byte("[WiFi]\nEnable=true\nTethering.MaxStations=8\n"), 0644); err != nil {
		t.Fatal(err)
	}
	if got := readConnmanMaxStations(settings); got != 8 {
		t.Fatalf("got %d want 8", got)
	}
	if err := writeConnmanMaxStations(settings, 16); err != nil {
		t.Fatal(err)
	}
	if got := readConnmanMaxStations(settings); got != 16 {
		t.Fatalf("got %d want 16", got)
	}
}
