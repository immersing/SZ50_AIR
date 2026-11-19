import capstone
from capstone import CS_ARCH_ARM64, CS_MODE_ARM

with open(r'.tools\connmand', 'rb') as f:
    data = f.read()

text_offset = 0x117e0
text_addr = 0x4117e0
text_data = data[text_offset : text_offset + 0xcf54c]

cs = capstone.Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# Disassemble 0x4c1600 to 0x4c1c00
start = 0x4c1600 - text_addr
end = 0x4c1c00 - text_addr
chunk = text_data[start:end]

for insn in cs.disasm(chunk, 0x4c1600):
    print(f'{hex(insn.address)}: {insn.mnemonic} {insn.op_str}')
