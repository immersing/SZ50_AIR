import capstone
from capstone import CS_ARCH_ARM64, CS_MODE_ARM

with open(r'.tools\connmand', 'rb') as f:
    data = f.read()

text_offset = 0x117e0
text_addr = 0x4117e0
text_size = 0xcf54c
text_data = data[text_offset : text_offset + text_size]

cs = capstone.Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# In AArch64, string offset from rodata is 0xe4296 - 0xe0d40 = 0x3556 in .rodata
# .rodata starts at 0x4e0d40, so 0x4e0d40 + 0x3556 = 0x4e4296
# The adrp loads the 4KB page: 0x4e4000
# The add adds the low 12 bits: 0x296
# Let's search for any `add ..., #0x296` or `add ..., #0x26e`!

for insn in cs.disasm(text_data, text_addr):
    if insn.mnemonic == 'add' and ('#0x296' in insn.op_str or '#0x26e' in insn.op_str):
        print(f'Found: {hex(insn.address)}: {insn.mnemonic} {insn.op_str}')
        # Disassemble 30 instructions before and 60 after
        rel = insn.address - text_addr
        chunk = text_data[max(0, rel - 120) : min(len(text_data), rel + 240)]
        start_addr = insn.address - min(120, rel)
        for sub in cs.disasm(chunk, start_addr):
            p = '*** ' if sub.address == insn.address else '    '
            print(f'{p}{hex(sub.address)}: {sub.mnemonic} {sub.op_str}')
