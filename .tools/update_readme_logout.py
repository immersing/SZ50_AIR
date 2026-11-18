# -*- coding: utf-8 -*-
"""把「安全退出」写进 README，并顺一下升级记录的时间顺序"""
import io, sys

P = 'README.md'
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


# 1) 顶部摘要
rep('（末次更新：浏览器登录改为后台自建登录页，密码输错时页面直接提示；',
    '（末次更新：新增「安全退出」（系统设置页），浏览器登录为后台自建登录页且密码输错时页面直接提示；',
    '摘要-末次更新')

# 2) 功能表「登录与代理」行补齐退出说明
rep('原服务端口通过防火墙重定向至登录代理。 |',
    '原服务端口通过防火墙重定向至登录代理。系统设置页提供**「退出登录」**：调用 `POST /air-logout` 清掉本浏览器的会话并回到登录页，'
    '同时压住浏览器缓存的 Basic 凭据（否则退出后一刷新会被静默自动登录回去）；**只影响当前浏览器，其它设备与脚本客户端不受影响**。 |',
    '功能表-退出登录')

# 3) 升级记录：把「登录改为自建登录页」挪到「改密码接口」之后，再追加「安全退出」，保证时间顺序
try:
    ls = s.index('| 登录改为自建登录页 (2026-09-22) |')
    le = s.index('\n', ls) + 1
    login_line = s[ls:le]
    s = s[:ls] + s[le:]
    print('  ok  升级记录-临时移出「登录页」行')
except ValueError:
    fails.append('找不到「登录改为自建登录页」行')
    login_line = ''

if login_line:
    try:
        a_s = s.index('| 后台登录密码修改接口与系统设置页卡片 (2026-09-22) |')
        a_e = s.index('\n', a_s) + 1
    except ValueError:
        fails.append('找不到「改密码接口」行')
        a_e = -1
    if a_e > 0:
        logout_line = ('| 安全退出（退出登录）(2026-09-22) | 系统设置页新增「退出登录」卡片（红色描边按钮 + 复用页面已有的确认弹层）：'
                       '调用 `POST /air-logout` 清掉会话 cookie 并回登录页。**同时下发 8 小时有效期的「已退出」标记 cookie（`SZ50_NO_BASIC`）** —— '
                       '浏览器里缓存的 Basic 凭据服务端删不掉，没有这个标记时用户一点退出、一刷新就会被静默自动登录回去（看着像退出没生效）；'
                       '带标记的浏览器只认登录页签发的新会话，其它设备与脚本客户端没有该 cookie、完全不受影响，重新登录成功即撤掉标记。'
                       '语义边界：会话是 HMAC 签名令牌、服务端没有会话表，因此退出只作用于当前浏览器；如需「一次退出所有设备」需再轮换会话密钥。'
                       '实测：协议层 15 项（清 cookie、标记、缓存 Basic 凭据不再放行、API 401、非 POST 405、重登恢复标记）'
                       '+ 真实浏览器 7 项（点按钮 → 确认 → 回登录页 → 再次访问仍要求登录 → 重新登录）全部通过。 |\n')
        s = s[:a_e] + login_line + logout_line + s[a_e:]
        print('  ok  升级记录-按时间序插入「登录页」与「安全退出」两行')

if fails:
    print()
    print('!! 未按预期替换，文件未写入：')
    for f in fails:
        print('   -', f)
    sys.exit(1)

out = s.replace('\n', '\r\n') if lf_only == 0 else s
io.open(P, 'w', encoding='utf-8', newline='').write(out)
print()
print('README 已更新: %d 行 -> %d 行' % (raw.count('\n') + 1, out.count('\n') + 1))
