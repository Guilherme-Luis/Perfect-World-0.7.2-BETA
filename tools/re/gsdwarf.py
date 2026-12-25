"""Dump struct layouts from the 1.2.6 gs DWARF info (reference only)."""
import sys, os, json
from elftools.elf.elffile import ELFFile
WANT = set(sys.argv[1:]) or {'MONSTER_ESSENCE', 'aggro_param', 'ai_param', 'npc_template'}
f = open(os.path.join(os.path.dirname(__file__), '..', 'ref126', 'gamed', 'gs'), 'rb')
dw = ELFFile(f).get_dwarf_info()
out = {}
def uleb(b):
    r = sh = 0
    for x in b:
        r |= (x & 0x7f) << sh; sh += 7
        if not x & 0x80: break
    return r
def tname(die, depth=0):
    if die is None or depth > 6: return '?'
    n = die.attributes.get('DW_AT_name')
    if n: return n.value.decode()
    if 'DW_AT_type' in die.attributes:
        t = die.get_DIE_from_attribute('DW_AT_type')
        suf = {'DW_TAG_pointer_type': '*', 'DW_TAG_array_type': '[]', 'DW_TAG_const_type': ' const'}.get(die.tag, '')
        return tname(t, depth + 1) + suf
    return die.tag
for cu in dw.iter_CUs():
    for die in cu.iter_DIEs():
        if die.tag in ('DW_TAG_structure_type', 'DW_TAG_class_type') and 'DW_AT_name' in die.attributes:
            name = die.attributes['DW_AT_name'].value.decode()
            if name in WANT and name not in out and die.has_children:
                mem = []
                for c in die.iter_children():
                    if c.tag == 'DW_TAG_member':
                        loc = c.attributes.get('DW_AT_data_member_location')
                        off = loc.value if loc and isinstance(loc.value, int) else (uleb(loc.value[1:]) if loc else None)
                        mem.append((off, c.attributes['DW_AT_name'].value.decode() if 'DW_AT_name' in c.attributes else '?',
                                    tname(c.get_DIE_from_attribute('DW_AT_type')) if 'DW_AT_type' in c.attributes else ''))
                out[name] = mem
                print('==', name, die.attributes.get('DW_AT_byte_size').value if 'DW_AT_byte_size' in die.attributes else '')
                for m in mem: print('  ', m)
                sys.stdout.flush()
    if len(out) == len(WANT):
        break
json.dump(out, open(os.path.join(os.path.dirname(__file__), '..', 'ref126', 'gamed', 'structs.json'), 'w'), indent=0)
