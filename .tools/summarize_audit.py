import json

with open('.tools/comprehensive_audit_result.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

for mode, sections in data.items():
    print(f'=== MODE: {mode} ===')
    for sec, info in sections.items():
        errs = info.get('page_errors', [])
        c_errs = info.get('console_errors', [])
        ovf = info.get('overflows', [])
        low_c = info.get('lowContrasts', [])
        broken = info.get('brokenControls', [])
        issues = []
        if errs: issues.append(f'{len(errs)} page errors')
        if c_errs: issues.append(f'{len(c_errs)} console errors')
        if ovf: issues.append(f'{len(ovf)} overflows')
        if low_c: issues.append(f'{len(low_c)} low contrast')
        if broken: issues.append(f'{len(broken)} broken controls')
        if issues:
            print(f'  [{sec}]: ' + ', '.join(issues))
            if ovf:
                for o in ovf[:3]:
                    print(f'     overflow: {o}')
            if low_c:
                for lc in low_c[:3]:
                    print(f'     contrast ({lc["cr"]}): {lc["tag"]}.{lc["cls"]} text="{lc["text"]}" fg={lc["fg"]} bg={lc["bg"]}')
            if broken:
                for b in broken[:3]:
                    print(f'     control: {b}')
            if errs:
                print(f'     page err: {errs[0]}')
            if c_errs:
                print(f'     console err: {c_errs[0]}')
