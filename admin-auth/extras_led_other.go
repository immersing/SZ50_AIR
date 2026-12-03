//go:build !linux

package main

func grabInputEvent(fd uintptr, grab bool) {}
