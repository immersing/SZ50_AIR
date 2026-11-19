import capstone
from capstone import CS_ARCH_ARM64, CS_MODE_ARM
import struct

with open(r'.tools\connmand', 'rb') as f:
    data = f.read()

text_offset = 0x117e0
text_addr = 0x4117e0
text_size = 0xcf54c
text_data = data[text_offset : text_offset + text_size]

cs = capstone.Cs(CS_ARCH_ARM64, CS_MODE_ARM)
cs.detail = True

# Target: 0x4e4296 and 0x4e426e
targets = [0x4e4296, 0x4e426e]

found = []
for insn in cs.disasm(text_data, text_addr):
    if insn.mnemonic == 'adrp':
        # capstone computes target page into op_str as '#0x...'
        page = None
        try:
            op = insn.op_str.split(',')[1].strip()
            if op.startswith('#'):
                page = int(op[1:], 16)
        except Exception:
            pass
        if page == 0x4e4000:
            found.append(insn.address)

print(f'Found {len(found)} adrp to 0x4e4000: {[hex(x) for x in found]}')

# Disassemble around each found address
for addr in found:
    rel = addr - text_addr
    chunk = text_data[max(0, rel - 80) : min(len(text_data), rel + 160)]
    start_addr = addr - min(80, rel)
    print(f'=== Around {hex(addr)} ===')
    for ins in cs.disasm(chunk, start_addr):
        p = '*** ' if ins.address == addr else '    '
        print(f'{p}{hex(ins.address)}: {ins.mnemonic} {ins.op_str}')
