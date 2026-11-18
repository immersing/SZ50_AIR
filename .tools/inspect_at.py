content = open('ui/at-app.js', encoding='utf-8', errors='ignore').read()
idx = content.find('name:"set"')
print(content[idx:idx+2500])
