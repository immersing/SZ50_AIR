/* ==========================================================================
   SZ50 AIR 后台 · 离线演示版 —— 请求拦截层
   --------------------------------------------------------------------------
   作用：把页面发出的所有 fetch / XMLHttpRequest 就地拦下，改由
   mock-data.js 里的假数据作答 —— 这样双击打开（file://）也能跑，
   不联网、不需要设备、不会发任何真实请求。

   注意：这里完全旁路，不修改 air-*.js 里任何业务代码；删除本文件即恢复真实请求。
   ========================================================================== */
(function () {
  'use strict';
  var M = window.AIRMOCK;
  if (!M) { console.error('[离线演示版] mock-data.js 未加载'); return; }

  var MIN_DELAY = 25, MAX_DELAY = 110;   // 模拟一点网络延迟，让加载态看起来自然
  function delay() { return MIN_DELAY + Math.floor(Math.random() * (MAX_DELAY - MIN_DELAY)); }

  function urlOf(input) {
    if (typeof input === 'string') return input;
    if (input && typeof input.url === 'string') return input.url;
    return String(input);
  }

  /* ============================ fetch ============================ */
  var realFetch = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = function (input, init) {
    var url = urlOf(input);
    var opts = init || (input && typeof input === 'object' ? input : {}) || {};
    var signal = opts.signal || (input && input.signal);
    var method = opts.method || 'GET';

    return new Promise(function (resolve, reject) {
      var done = false, timer = null;
      function cleanup() { if (signal && signal.removeEventListener) signal.removeEventListener('abort', onAbort); }
      function onAbort() {
        if (done) return;
        done = true; clearTimeout(timer); cleanup();
        reject(new DOMException('The operation was aborted.', 'AbortError'));
      }
      if (signal && signal.aborted) { onAbort(); return; }
      if (signal && signal.addEventListener) signal.addEventListener('abort', onAbort);

      timer = setTimeout(function () {
        if (done) return;
        done = true; cleanup();
        var r = M.resolve(method, url, opts);
        if (!r) {
          console.warn('[离线演示版] 未覆盖的请求（已返回 404）：', method, url);
          resolve(new Response(JSON.stringify({ error: 'not mocked', url: url }), {
            status: 404, headers: { 'Content-Type': 'application/json' }
          }));
          return;
        }
        var isText = typeof r.body === 'string';
        resolve(new Response(isText ? r.body : JSON.stringify(r.body), {
          status: r.status,
          statusText: r.status === 200 ? 'OK' : 'Error',
          headers: { 'Content-Type': isText ? 'text/plain; charset=utf-8' : 'application/json; charset=utf-8' }
        }));
      }, delay());
    });
  };

  /* ========================= XMLHttpRequest =========================
     （内嵌的 AT 控制台页面用 axios，底层走 XHR，必须一并拦下） */
  function MockXHR() {
    var self = this;
    this.readyState = 0; this.status = 0; this.statusText = '';
    this.responseText = ''; this.response = ''; this.responseType = '';
    this.responseURL = '';
    this.onreadystatechange = null; this.onload = null; this.onerror = null;
    this.onloadend = null; this.ontimeout = null; this.onabort = null;
    this._method = 'GET'; this._url = ''; this._aborted = false; this._ev = {};

    this.open = function (m, u) { this._method = m || 'GET'; this._url = u || ''; this.readyState = 1; fire('readystatechange'); };
    this.setRequestHeader = function () { };
    this.getResponseHeader = function (k) { return String(k).toLowerCase() === 'content-type' ? 'application/json; charset=utf-8' : null; };
    this.getAllResponseHeaders = function () { return 'content-type: application/json; charset=utf-8\r\ncache-control: no-store\r\n'; };
    this.addEventListener = function (t, f) { this._ev[t] = (this._ev[t] || []).concat(f); };
    this.removeEventListener = function (t, f) { if (this._ev[t]) this._ev[t] = this._ev[t].filter(function (x) { return x !== f; }); };
    this.abort = function () { this._aborted = true; fire('abort'); fire('loadend'); };

    function fire(type) {
      var ev = { type: type, target: self, currentTarget: self };
      var h = self['on' + type];
      if (typeof h === 'function') { try { h.call(self, ev); } catch (e) { } }
      (self._ev[type] || []).forEach(function (f) { try { f.call(self, ev); } catch (e) { } });
    }

    this.send = function (body) {
      var r = M.resolve(this._method, this._url, { body: body, headers: {} });
      if (!r) {
        console.warn('[离线演示版] 未覆盖的请求（已返回 404）：', this._method, this._url);
        r = { status: 404, body: { error: 'not mocked', url: this._url } };
      }
      var text = typeof r.body === 'string' ? r.body : JSON.stringify(r.body);
      setTimeout(function () {
        if (self._aborted) return;
        self.status = r.status;
        self.statusText = r.status === 200 ? 'OK' : 'Error';
        self.responseURL = self._url;
        self.responseText = text;
        if (self.responseType === 'json') {
          try { self.response = JSON.parse(text); } catch (e) { self.response = null; }
        } else {
          self.response = text;
        }
        self.readyState = 4;
        fire('readystatechange'); fire('load'); fire('loadend');
      }, delay());
    };
  }
  window.XMLHttpRequest = MockXHR;

  /* 兜底：拦截 window.open / location 跳转（离线版没有其它页面可跳） */
  var realOpen = window.open;
  window.open = function (url) {
    console.warn('[离线演示版] 已拦截 window.open：', url);
    return null;
  };
})();
