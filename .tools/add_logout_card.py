# -*- coding: utf-8 -*-
"""在「系统设置」页加「退出登录」卡片（CSS + HTML + JS）"""
import io, sys

P = 'ui/templates/settings/system.html'
raw = io.open(P, 'r', encoding='utf-8', newline='').read()
crlf = raw.count('\r\n')
lf_only = raw.count('\n') - crlf
s = raw.replace('\r\n', '\n')
fails = []


def rep(old, new, tag):
    global s
    n = s.count(old)
    if n != 1:
        fails.append('%s: 命中 %d 次' % (tag, n))
        return
    s = s.replace(old, new, 1)
    print('  ok  %s' % tag)


# 1) CSS
css_old = """        .pwd-save:disabled {
            opacity: 0.6;
            cursor: not-allowed;
        }
"""
css_new = css_old + """
        /* 退出登录按钮 */
        .logout-btn {
            padding: 10px 22px;
            border: 1px solid #fecaca;
            border-radius: 6px;
            background: #ffffff;
            color: #b91c1c;
            font-size: 14px;
            font-weight: 600;
            cursor: pointer;
            transition: var(--transition);
        }

        .logout-btn:hover {
            background: #fef2f2;
            border-color: #fca5a5;
        }
"""
rep(css_old, css_new, 'CSS 样式')

# 2) HTML（放在电源按钮之前，紧接密码卡片）
html_old = '    <div class="power-buttons">'
html_new = """    <!-- 退出登录 -->
    <div class="setting-card">
        <div class="card-header">
            <div class="card-title-group">
                <span class="card-icon">&#128682;</span>
                <div>
                    <h2 class="card-title">退出登录</h2>
                    <p class="card-desc">结束当前会话，重新访问需要输入密码</p>
                </div>
            </div>
            <div class="card-control">
                <button class="logout-btn" id="logout-btn" type="button">退出登录</button>
            </div>
        </div>
    </div>

""" + html_old
rep(html_old, html_new, 'HTML 卡片')

# 3) JS：确认弹层复用页面已有的 .confirmation / .dialog
js_old = """        // 初始化页面
        document.addEventListener('DOMContentLoaded', function() {"""
js_new = """        // 安全退出：确认后清会话，回到登录页
        function showLogoutConfirm() {
            const dialog = document.getElementById('confirmation');
            document.getElementById('dialog-title').textContent = '确认退出登录';
            const btn = document.getElementById('dialog-confirm');
            btn.textContent = '确认退出';
            btn.onclick = doLogout;
            dialog.style.display = 'block';
        }

        async function doLogout() {
            try {
                await fetch('/air-logout', { method: 'POST' });
            } catch (e) {
                // 网络异常也照样回登录页：cookie 清不掉时登录页会要求重新认证
            }
            window.location.href = '/air-login';
        }

""" + js_old
rep(js_old, js_new, 'JS 逻辑')

bind_old = "            document.getElementById('pwd-save').addEventListener('click', saveCredentials);"
bind_new = bind_old + "\n            document.getElementById('logout-btn').addEventListener('click', showLogoutConfirm);"
rep(bind_old, bind_new, 'JS 事件绑定')

if fails:
    print()
    print('!! 未按预期替换，文件未写入：')
    for f in fails:
        print('   -', f)
    sys.exit(1)

out = s.replace('\n', '\r\n') if lf_only == 0 else s
io.open(P, 'w', encoding='utf-8', newline='').write(out)
print()
print('system.html 已更新: %d -> %d 字节' % (len(raw), len(out)))
