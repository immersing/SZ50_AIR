# -*- coding: utf-8 -*-
"""只读侦察：逐个点开 8080 页面的 4 个 tab，dump 每个 tab 的完整功能结构并截图"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18941
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18081'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

DUMP = """() => {
  const q = s => Array.from(document.querySelectorAll(s));
  const txt = el => (el.textContent || '').replace(/\\s+/g, ' ').trim();
  const pane = q('.el-tab-pane').find(p => p.offsetParent !== null);
  return {
    text: pane ? pane.innerText.slice(0, 1800) : '(无可见面板)',
    tables: q('table').filter(t => t.offsetParent !== null).map(t => ({
      heads: Array.from(t.querySelectorAll('th')).map(txt),
      firstRow: Array.from(t.querySelectorAll('tbody tr')).slice(0,2).map(tr =>
        Array.from(tr.querySelectorAll('td')).map(txt)),
      rows: t.querySelectorAll('tbody tr').length,
    })),
    buttons: q('button').filter(b => b.offsetParent !== null).map(txt),
    inputs: q('input,textarea,select').filter(el => el.offsetParent !== null).map(el => ({
      tag: el.tagName, type: el.type || '', ph: el.placeholder || '',
      cls: (el.className || '').slice(0, 50), val: (el.value || '').slice(0, 40),
    })),
    checkboxGroups: q('.el-checkbox').filter(c => c.offsetParent !== null).map(c => ({
      label: txt(c), checked: !!c.querySelector('input:checked')})),
  };
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1100}, extra_http_headers=HDR)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='networkidle', timeout=60000)
    pg.wait_for_timeout(5000)
    names = pg.eval_on_selector_all('.el-tabs__item', 'els => els.map(e => e.textContent.trim())')
    for i, name in enumerate(names):
        pg.eval_on_selector_all('.el-tabs__item', '(els, i) => els[i].click()', i)
        pg.wait_for_timeout(1800)
        d = pg.evaluate(DUMP)
        print('=' * 70)
        print('【TAB %d】%s' % (i, name))
        print('按钮:', json.dumps(d['buttons'], ensure_ascii=False))
        for t in d['tables']:
            print('表格 表头=%s 行数=%d' % (json.dumps(t['heads'], ensure_ascii=False), t['rows']))
            print('     首行=%s' % json.dumps(t['firstRow'], ensure_ascii=False))
        if d['checkboxGroups']:
            print('复选:', json.dumps(d['checkboxGroups'], ensure_ascii=False))
        if d['inputs']:
            print('输入:', json.dumps(d['inputs'], ensure_ascii=False))
        print('正文:')
        print(d['text'])
        pg.screenshot(path='.tools/atweb_tab%d.png' % i, full_page=True)
    print('JS 报错:', errs if errs else '无')
    b.close()
