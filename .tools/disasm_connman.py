import capstone
from capstone import CS_ARCH_ARM64, CS_MODE_ARM
import struct, re

with open(r'.tools\connmand', 'rb') as f:
    data = f.read()

# Find ELF text section or references to strings
# String "5G channel : %d" is at 0xe4296
# String "2.4G channel : %d" is at 0xe426e

# Let's search where these string addresses are referenced in the binary
# In 64-bit ARM, strings are referenced via ADRP / ADD or literal pools.
# Let's search for instructions referencing 0xe4296 or find functions around 0x30000 - 0xd0000

cs = capstone.Cs(CS_ARCH_ARM64, CS_MODE_ARM)

# Let's search for xrefs to 0xe4296
# In ARM64 ELF, base address is typically 0 or 0x400000. Let's check ELF header.
e_entry = struct.unpack('<Q', data[24:32])[0]
print(f'ELF entry: {hex(e_entry)}')

# Let's check sections
e_shoff = struct.unpack('<Q', data[40:48])[0]
e_shentsize = struct.unpack('<H', data[58:60])[0]
e_shnum = struct.unpack('<H', data[60:62])[0]
e_shstrndx = struct.unpack('<H', data[62:64])[0]

shstr_offset = struct.unpack('<Q', data[e_shoff + e_shstrndx*e_shentsize + 24 : e_shoff + e_shstrndx*e_shentsize + 32])[0]

text_sec = None
rodata_sec = None
for i in range(e_shnum):
    sh = data[e_shoff + i*e_shentsize : e_shoff + (i+1)*e_shentsize]
    sh_name_idx = struct.unpack('<I', sh[0:4])[0]
    sh_name = data[shstr_offset + sh_name_idx:].split(b'\x00')[0].decode('latin1')
    sh_addr = struct.unpack('<Q', sh[16:24])[0]
    sh_offset = struct.unpack('<Q', sh[24:32])[0]
    sh_size = struct.unpack('<Q', sh[32:40])[0]
    if sh_name == '.text':
        text_sec = (sh_addr, sh_offset, sh_size)
    elif sh_name == '.rodata':
        rodata_sec = (sh_addr, sh_offset, sh_size)
    print(f'Section {sh_name}: addr={hex(sh_addr)}, offset={hex(sh_offset)}, size={hex(sh_size)}')

if text_sec and rodata_sec:
    # String "5G channel : %d" VA
    str_5g_va = rodata_sec[0] + (0xe4296 - rodata_sec[1])
    str_24g_va = rodata_sec[0] + (0xe426e - rodata_sec[1])
    print(f'str_5g_va: {hex(str_5g_va)}, str_24g_va: {hex(str_24g_va)}')

    # Disassemble .text to find references
    text_data = data[text_sec[1] : text_sec[1] + text_sec[2]]
    text_va = text_sec[0]

    # Quick scan for adrp targeting the page of str_5g_va
    target_page = str_5g_va & ~0xfff
    print(f'Target rodata page: {hex(target_page)}')
