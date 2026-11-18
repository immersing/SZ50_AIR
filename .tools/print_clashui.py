with open('ui/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

idx = text.find('id="clashui-section"')
idx2 = text.find('</section>', idx)
sec_html = text[idx:idx2+10]
print(sec_html)
