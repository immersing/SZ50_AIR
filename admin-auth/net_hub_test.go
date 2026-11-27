package main

import (
	"testing"
)

func TestNetHubBasics(t *testing.T) {
	hub := &NetHub{}
	if hub == nil {
		t.Fatal("NetHub should not be nil")
	}
}
