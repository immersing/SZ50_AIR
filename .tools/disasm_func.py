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

# Disassemble
instructions = list(cs.disasm(text_data, text_addr))
print(f'Total instructions: {len(instructions)}')

# Look for adrp that loads 0x4e4000
target_refs = []
for i, insn in enumerate(instructions):
    if insn.mnemonic == 'adrp':
        # Check target page
        target = insn.operands[1].imm
        if target == 0x4e4000:
            # Check next instruction for add or ldr
            if i + 1 < len(instructions):
                next_insn = instructions[i+1]
                if next_insn.mnemonic == 'add':
                    imm = next_insn.operands[2].imm
                    full_addr = target + imm
                    if full_addr in (0x4e4296, 0x4e426e):
                        target_refs.append((i, full_addr))

print(f'Found {len(target_refs)} references')
for idx, addr in target_refs:
    print(f'=== Reference to {hex(addr)} at instruction index {idx} ({hex(instructions[idx].address)}) ===')
    start = max(0, idx - 40)
    end = min(len(instructions), idx + 60)
    for j in range(start, end):
        ins = instructions[j]
        prefix = '>>> ' if j in (idx, idx+1) else '    '
        print(f'{prefix}{hex(ins.address)}: {ins.mnemonic} {ins.op_str}')
