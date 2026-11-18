# -*- coding: utf-8 -*-
"""只读侦察：打开设备 8080 服务页面（经网关 18081），dump 其完整功能结构"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18940
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18081'], capture_output=True)  # 18081 -> 8080
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

DUMP = """() => {
  const q = s => Array.from(document.querySelectorAll(s));
  const txt = el => (el.textContent || '').replace(/\\s+/g, ' ').trim();
  const out = {};
  out.title = document.title;
  out.tabs = q('.el-tabs__item').map(txt);
  out.tabPanes = q('.el-tab-pane').map((p, i) => ({
    idx: i, label: p.getAttribute('label'), visible: p.offsetParent !== null,
    text: txt(p).slice(0, 400),
  }));
  out.labels = q('label').map(txt).filter(Boolean);
  out.buttons = q('button').map(b => txt(b) || b.className).slice(0, 60);
  out.inputs = q('input,textarea,select').map(el => ({
    tag: el.tagName, type: el.type || '', ph: el.placeholder || '',
    id: el.id || '', cls: (el.className || '').slice(0, 60), vis: el.offsetParent !== null,
  }));
  out.tableHeaders = q('th').map(txt);
  out.bodyLen = document.body.innerText.length;
  out.bodyText = document.body.innerText.replace(/\\n{2,}/g, '\\n').slice(0, 3000);
  out.elVersion = (window.Vue && Vue.version) || (window.ELEMENT && ELEMENT.version) || null;
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1100}, extra_http_headers=HDR)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='networkidle', timeout=60000)
    pg.wait_for_timeout(6000)
    d = pg.evaluate(DUMP)
    print('标题:', d['title'], '| Vue:', d['elVersion'], '| 正文长度:', d['bodyLen'])
    print('TAB:', json.dumps(d['tabs'], ensure_ascii=False))
    print('表头:', json.dumps(d['tableHeaders'], ensure_ascii=False))
    print('按钮:', json.dumps(d['buttons'], ensure_ascii=False))
    print('标签:', json.dumps(d['labels'], ensure_ascii=False))
    print('输入控件:', json.dumps(d['inputs'], ensure_ascii=False, indent=0))
    print('--- 各 tab 面板可见性 ---')
    for t in d['tabPanes']:
        print(t['idx'], 'label=', t['label'], 'visible=', t['visible'])
    print('--- 正文 ---')
    print(d['bodyText'])
    print('JS 报错:', errs if errs else '无')
    pg.screenshot(path='.tools/atweb_page.png', full_page=True)
    b.close()
