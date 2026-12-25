"""Dump struct layouts (offset, name, type, array size) from an ELF's DWARF info - 1.2.6 reference only.

usage: python dwarfdump.py <elf> <out.json> Struct1 [Struct2 ...]     ('*' as a struct name: every struct)
"""
import json, sys
from elftools.elf.elffile import ELFFile


def uleb(b):
    r = sh = 0
    for x in b:
        r |= (x & 0x7f) << sh
        sh += 7
        if not x & 0x80:
            break
    return r


def tinfo(die, depth=0):
    """(type name, total byte size or None)"""
    if die is None or depth > 8:
        return '?', None
    size = die.attributes['DW_AT_byte_size'].value if 'DW_AT_byte_size' in die.attributes else None
    if die.tag == 'DW_TAG_array_type':
        base, bsize = tinfo(die.get_DIE_from_attribute('DW_AT_type'), depth + 1)
        dims = []
        for c in die.iter_children():
            if c.tag == 'DW_TAG_subrange_type' and 'DW_AT_upper_bound' in c.attributes:
                dims.append(c.attributes['DW_AT_upper_bound'].value + 1)
        n = 1
        for d in dims:
            n *= d
        return base + ''.join('[%d]' % d for d in dims), (bsize * n if bsize else None)
    n = die.attributes.get('DW_AT_name')
    if n and die.tag != 'DW_TAG_typedef':
        return n.value.decode(), size
    if 'DW_AT_type' in die.attributes:
        t, s = tinfo(die.get_DIE_from_attribute('DW_AT_type'), depth + 1)
        suf = {'DW_TAG_pointer_type': '*', 'DW_TAG_const_type': ' const'}.get(die.tag, '')
        if die.tag == 'DW_TAG_pointer_type':
            return t + '*', 4
        if die.tag == 'DW_TAG_typedef' and n:
            return n.value.decode(), s
        return t + suf, s
    return (n.value.decode() if n else die.tag), size


def members(die, base, prefix, mem, depth=0):
    """members of a struct/union; anonymous struct/union members are expanded in place"""
    for c in die.iter_children():
        if c.tag != 'DW_TAG_member':
            continue
        loc = c.attributes.get('DW_AT_data_member_location')
        off = loc.value if loc and isinstance(loc.value, int) else (uleb(loc.value[1:]) if loc else 0)
        name = c.attributes['DW_AT_name'].value.decode() if 'DW_AT_name' in c.attributes else ''
        td = c.get_DIE_from_attribute('DW_AT_type') if 'DW_AT_type' in c.attributes else None
        if td is not None and td.tag in ('DW_TAG_structure_type', 'DW_TAG_union_type') and \
                (not name or 'DW_AT_name' not in td.attributes) and depth < 4:
            members(td, base + off, prefix + (name + '.' if name else ''), mem, depth + 1)
            continue
        t, s = tinfo(td) if td is not None else ('?', None)
        mem.append([base + off, prefix + (name or '?'), t, s])


def main():
    path, out_path, want = sys.argv[1], sys.argv[2], set(sys.argv[3:])
    dw = ELFFile(open(path, 'rb')).get_dwarf_info()
    out = {}
    for cu in dw.iter_CUs():
        for die in cu.iter_DIEs():
            if die.tag not in ('DW_TAG_structure_type', 'DW_TAG_class_type', 'DW_TAG_union_type'):
                continue
            if 'DW_AT_name' not in die.attributes or not die.has_children:
                continue
            name = die.attributes['DW_AT_name'].value.decode()
            if ('*' not in want and name not in want) or name in out:
                continue
            mem = []
            members(die, 0, '', mem)
            out[name] = {'size': die.attributes['DW_AT_byte_size'].value if 'DW_AT_byte_size' in die.attributes else None,
                         'members': mem}
    json.dump(out, open(out_path, 'w'), indent=0)
    print(len(out), 'structs ->', out_path)


if __name__ == '__main__':
    main()
