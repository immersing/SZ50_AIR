package main

import (
	"bytes"
	"compress/gzip"
	"embed"
	"io"
	"io/fs"
	"mime"
	"net/http"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
)

//go:embed webui
var embeddedWebUIFS embed.FS

var (
	embeddedFileServer http.Handler
	embeddedSubFS      fs.FS
	gzipAssetCache     sync.Map // map[string]cachedGzipAsset
)

type cachedGzipAsset struct {
	contentType string
	data        []byte
}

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

func detectAssetContentType(ext string) string {
	switch ext {
	case ".html":
		return "text/html; charset=utf-8"
	case ".css":
		return "text/css; charset=utf-8"
	case ".js":
		return "application/javascript; charset=utf-8"
	case ".svg":
		return "image/svg+xml"
	case ".json", ".map":
		return "application/json; charset=utf-8"
	}
	if ct := mime.TypeByExtension(ext); ct != "" {
		return ct
	}
	return "application/octet-stream"
}

func isGzipCompressibleExt(ext string) bool {
	switch ext {
	case ".html", ".css", ".js", ".svg", ".json", ".map":
		return true
	}
	return false
}

// serveEmbeddedStatic 从内嵌内存中高性能返回静态文件（支持一次压缩驻留内存的零开销 Gzip 与版本化缓存）
func serveEmbeddedStatic(w http.ResponseWriter, r *http.Request) {
	p := r.URL.Path
	if p == "/" || p == "/index.html" {
		w.Header().Set("Cache-Control", "no-cache, no-store, must-revalidate")
	} else if r.URL.RawQuery != "" || strings.HasSuffix(p, ".woff2") || strings.HasSuffix(p, ".woff") || strings.HasSuffix(p, ".ttf") {
		w.Header().Set("Cache-Control", "public, max-age=604800")
	} else if strings.HasSuffix(p, ".css") || strings.HasSuffix(p, ".js") {
		w.Header().Set("Cache-Control", "no-cache, must-revalidate")
	}

	clean := strings.TrimPrefix(p, "/")
	if clean == "" {
		clean = "index.html"
	}
	ext := strings.ToLower(filepath.Ext(clean))

	if (r.Method == http.MethodGet || r.Method == http.MethodHead) &&
		r.Header.Get("Range") == "" &&
		isGzipCompressibleExt(ext) &&
		strings.Contains(r.Header.Get("Accept-Encoding"), "gzip") {
		var asset cachedGzipAsset
		if v, ok := gzipAssetCache.Load(clean); ok {
			asset = v.(cachedGzipAsset)
		} else if f, err := embeddedSubFS.Open(clean); err == nil {
			raw, rerr := io.ReadAll(f)
			_ = f.Close()
			if rerr == nil && len(raw) > 256 {
				var buf bytes.Buffer
				gzw, _ := gzip.NewWriterLevel(&buf, gzip.BestCompression)
				if _, werr := gzw.Write(raw); werr == nil && gzw.Close() == nil {
					asset = cachedGzipAsset{
						contentType: detectAssetContentType(ext),
						data:        buf.Bytes(),
					}
					gzipAssetCache.Store(clean, asset)
				}
			}
		}
		if len(asset.data) > 0 {
			w.Header().Set("Content-Type", asset.contentType)
			w.Header().Set("Content-Encoding", "gzip")
			w.Header().Set("Vary", "Accept-Encoding")
			w.Header().Set("Content-Length", strconv.Itoa(len(asset.data)))
			w.WriteHeader(http.StatusOK)
			if r.Method == http.MethodGet {
				_, _ = w.Write(asset.data)
			}
			return
		}
	}

	embeddedFileServer.ServeHTTP(w, r)
}
