//go:build linux

package main

import "syscall"

const eviocgrab = 0x40044590

func grabInputEvent(fd uintptr, grab bool) {
	val := uintptr(0)
	if grab {
		val = 1
	}
	_, _, _ = syscall.Syscall(syscall.SYS_IOCTL, fd, eviocgrab, val)
}
