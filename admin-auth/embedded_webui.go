package main

import (
	"embed"
	"io/fs"
	"net/http"
	"path/filepath"
	"strings"
)

//go:embed webui
var embeddedWebUIFS embed.FS

var (
	embeddedFileServer http.Handler
	embeddedSubFS      fs.FS
)

func init() {
	sub, err := fs.Sub(embeddedWebUIFS, "webui")
	if err != nil {
		panic("Failed to sub embedded webui: " + err.Error())
	}
	embeddedSubFS = sub
	embeddedFileServer = http.FileServer(http.FS(sub))
}

// isStaticAsset 判断是否为免登录允许加载的公共静态资源（CSS, JS, 字体, 图片, 图标）
func isStaticAsset(p string) bool {
	if p == "/favicon.ico" {
		return true
	}
	ext := strings.ToLower(filepath.Ext(p))
	switch ext {
	case ".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".woff", ".woff2", ".ttf", ".eot", ".map":
		return true
	}
	return false
}

// hasEmbeddedFile 检查内嵌文件系统是否存在该文件
func hasEmbeddedFile(p string) bool {
	if p == "/" || p == "/index.html" {
		return true
	}
	clean := strings.TrimPrefix(p, "/")
	if f, err := embeddedSubFS.Open(clean); err == nil {
		_ = f.Close()
		return true
	}
	return false
}

// serveEmbeddedStatic 从内嵌内存中高性能返回静态文件
func serveEmbeddedStatic(w http.ResponseWriter, r *http.Request) {
	p := r.URL.Path
	if p == "/" || p == "/index.html" {
		w.Header().Set("Cache-Control", "no-cache, no-store, must-revalidate")
	} else if strings.HasSuffix(p, ".css") || strings.HasSuffix(p, ".js") {
		// 带版本号参数的静态资源允许强缓存
		if r.URL.RawQuery != "" {
			w.Header().Set("Cache-Control", "public, max-age=604800, immutable")
		} else {
			w.Header().Set("Cache-Control", "public, max-age=86400")
		}
	}
	embeddedFileServer.ServeHTTP(w, r)
}
