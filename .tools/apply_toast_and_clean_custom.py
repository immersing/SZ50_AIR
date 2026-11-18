# -*- coding: utf-8 -*-
import re

# ==========================================
# 1. 更新 ui/templates/settings/proxy.html
# ==========================================
proxy_html_path = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\templates\settings\proxy.html"
with open(proxy_html_path, 'r', encoding='utf-8') as f:
    html = f.read()

# 彻底移除卡片内部的 proxy-alert，并在 body 顶端添加 proxy-toast
html = re.sub(r'<div id="proxy-alert"[^>]*></div>', '', html)

if '<div id="proxy-toast"' not in html:
    html = html.replace('<main class="proxy-shell">', '<div id="proxy-toast" class="proxy-toast"><span id="proxy-toast-text"></span></div>\n  <main class="proxy-shell">')

# 彻底删除自定义节点专属板块里的 header 卡片
old_custom_card = re.search(r'<div class="group-header-card custom-header-card">.*?</div>\s*</div>', html, re.S)
if old_custom_card:
    html = html[:old_custom_card.start()] + html[old_custom_card.end():]
    print("Deleted custom-header-card in proxy.html")
else:
    print("custom-header-card not matched in proxy.html")

# 提升版本号
html = html.replace('air-proxy.css?v=3.6', 'air-proxy.css?v=3.7')
html = html.replace('air-proxy.js?v=3.6', 'air-proxy.js?v=3.7')

with open(proxy_html_path, 'w', encoding='utf-8') as f:
    f.write(html)
print("Updated proxy.html successfully.")

# 生成 inner-pages/proxy.html
inner_path = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\inner-pages\proxy.html"
with open(inner_path, 'w', encoding='utf-8') as f:
    f.write(html)
print("Updated inner-pages/proxy.html successfully.")

# ==========================================
# 2. 更新 ui/index.html
# ==========================================
index_html_path = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\index.html"
with open(index_html_path, 'r', encoding='utf-8') as f:
    index_cnt = f.read()

main_content_match = re.search(r'<main class="proxy-shell">\s*(.*?)\s*</main>', html, re.S)
assert main_content_match, "main content in proxy.html not found"
inner_main_body = main_content_match.group(1)

new_index_main = f'<div id="proxy-toast" class="proxy-toast"><span id="proxy-toast-text"></span></div>\n    <main class="proxy-shell air-inner">\n{inner_main_body}\n    </main>'

index_cnt = re.sub(
    r'(?:<div id="proxy-toast"[^>]*>.*?</div>\s*)?<main class="proxy-shell air-inner">.*?</main>',
    lambda _: new_index_main,
    index_cnt,
    count=1,
    flags=re.S
)

index_cnt = index_cnt.replace('air-proxy.css?v=3.6', 'air-proxy.css?v=3.7')
index_cnt = index_cnt.replace('air-proxy.js?v=3.6', 'air-proxy.js?v=3.7')

with open(index_html_path, 'w', encoding='utf-8') as f:
    f.write(index_cnt)
print("Updated index.html successfully.")

# ==========================================
# 3. 更新 ui/air-proxy.css (添加与 SFP 100% 一致的 Toast 样式)
# ==========================================
css_path = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\air-proxy.css"
with open(css_path, 'r', encoding='utf-8') as f:
    css_cnt = f.read()

# 隐藏旧的 .proxy-alert 样式，添加 .proxy-toast 样式
toast_css = """
/* SFP 风格的顶部下拉 Toast 提示框 */
.proxy-toast {
  position: fixed;
  top: 0;
  left: 50%;
  transform: translateX(-50%) translateY(-120%);
  background-color: #4caf50;
  color: #ffffff;
  padding: 14px 28px;
  border-radius: 0 0 12px 12px;
  font-size: 15px;
  font-weight: 600;
  z-index: 999999;
  transition: transform 0.28s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.22);
  text-align: center;
  min-width: 280px;
  max-width: 90vw;
  pointer-events: none;
  box-sizing: border-box;
  letter-spacing: 0.3px;
}

.proxy-toast.show {
  transform: translateX(-50%) translateY(0);
}

.proxy-toast.error {
  background-color: #e05252 !important;
}

.proxy-toast.success {
  background-color: #4caf50 !important;
}

/* 隐藏旧版卡片内提示条 */
.proxy-alert {
  display: none !important;
}
"""

if '.proxy-toast' not in css_cnt:
    css_cnt += toast_css
else:
    # 替换已有 .proxy-toast 样式
    css_cnt = re.sub(r'/\* SFP 风格.*?display: none !important;\s*\}', toast_css.strip(), css_cnt, flags=re.S)

with open(css_path, 'w', encoding='utf-8') as f:
    f.write(css_cnt)
print("Updated air-proxy.css successfully.")

# ==========================================
# 4. 更新 ui/air-proxy.js (改造 showAlert 为顶部 SFP Toast)
# ==========================================
js_path = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\air-proxy.js"
with open(js_path, 'r', encoding='utf-8') as f:
    js_cnt = f.read()

# 替换 showAlert 函数
old_show_alert = re.search(r'function showAlert\(msg\)\s*\{.*?\}', js_cnt, re.S)
assert old_show_alert, "showAlert not found in air-proxy.js"

new_show_alert = """function showAlert(msg, forcedType) {
    let toast = document.getElementById('proxy-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'proxy-toast';
      toast.className = 'proxy-toast';
      toast.innerHTML = '<span id="proxy-toast-text"></span>';
      document.body.appendChild(toast);
    }
    // 防止 fixed 居中受父容器 transform 影响，统一挂载在 document.body
    if (toast.parentElement !== document.body) {
      document.body.appendChild(toast);
    }

    if (!msg) {
      toast.classList.remove('show');
      toast.style.transform = 'translateX(-50%) translateY(-120%)';
      return;
    }

    const toastText = document.getElementById('proxy-toast-text') || toast;
    toastText.textContent = msg;

    const isError = (forcedType === 'error') || /失败|错误|异常|超时|缺少|拒绝/.test(msg);
    toast.style.backgroundColor = isError ? '#e05252' : '#4caf50';

    toast.classList.add('show');
    toast.style.transform = 'translateX(-50%) translateY(0)';

    if (toast.timeoutId) {
      clearTimeout(toast.timeoutId);
    }
    toast.timeoutId = setTimeout(function() {
      toast.classList.remove('show');
      toast.style.transform = 'translateX(-50%) translateY(-120%)';
    }, 2800);
  }"""

js_cnt = js_cnt[:old_show_alert.start()] + new_show_alert + js_cnt[old_show_alert.end():]

with open(js_path, 'w', encoding='utf-8') as f:
    f.write(js_cnt)
print("Updated air-proxy.js successfully.")
