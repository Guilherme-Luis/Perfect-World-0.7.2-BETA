"""Build server/data/addons126.json: how each equipment addon id behaves, from the 1.2.6 game server.

The 1.2.6 gs registers one handler class per addon id in InitAllAddon (addon_inserter<Handler>(id)).
Addon ids are the same in 0.7.2 (EQUIPMENT_ADDON list 0: same ids and names), only the values differ,
so the server keeps the 0.7.2 parameters and uses this table for the behaviour:

  gen    how the arguments are generated (GenerateParam): 'normal' = one int RandNormal(p1, p2),
         'float' = one float Rand(p1, p2), 'copy' = the EQUIPMENT_ADDON parameters as they are,
         'pct' = int(p1 * 100 + 0.1), 'pct_normal' = RandNormal(pct(p1), pct(p2)),
         'x20' = int(p1 * 20) (seconds -> 50 ms ticks), 'normal2' = two args, RandNormal(p1 - p3, p1 + p3) and RandNormal(p2 - p3, p2 + p3)
  ess    essence change applied when the item is generated (ApplyAtGeneration), e.g. ['armor', 'defense']
  prop   player property (or list of them) increased by the first argument while the item is equipped
         (EPSA_addon<offset, mode>: gactive_imp offset -> name below; 'pct_' = percent scale)
  kind   the handler class name (reference)

usage: python extract_addons126.py   (reads ref126/gamed/addon_handlers.json made from the gs symbols)
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'ref126', 'gamed', 'addon_handlers.json')
OUT = os.path.join(HERE, '..', '..', 'server', 'data', 'addons126.json')

ARMOR = {0: 'defense', 4: 'armor', 8: 'mp_enhance', 12: 'hp_enhance'}       # _armor_essence
DECO = {0: 'damage', 4: 'magic', 8: 'defense', 12: 'armor'}                   # _decoration_essence
# gactive_imp property offsets used by EPSA_addon (1.2.6 gs DWARF: enhanced_param at 632, scale_enhanced_param
# at 756 - checked against property_policy::UpdateLife/UpdateMana/UpdateDefense/UpdateSpeed; 608 is read by
# gactive_imp::DoDamageReduce, 612 by property_policy::UpdateCrit, 620 by gplayer_imp::ReceiveExp)
_ENH = ['max_mp', 'max_hp', 'hp_gen', 'mp_gen', 'vit', 'eng', 'agi', 'str', 'damage_low', 'damage_high', 'attack',
        'attack_speed', 'attack_range', 'walk_speed', 'run_speed', 'flight_speed'] + \
       ['addon_damage%d' % i for i in range(5)] + ['resistance%d' % i for i in range(5)] + \
       ['magic_low', 'magic_high', 'defense', 'armor']
_SCALE = ['max_mp', 'max_hp', 'hp_gen', 'mp_gen', 'walk_speed', 'run_speed', 'swim_speed', 'flight_speed',
          'mount_speed', 'attack_speed', 'damage', 'attack', 'base_damage', 'base_magic', 'magic'] + \
         ['resistance%d' % i for i in range(5)] + ['defense', 'armor']
PROPS = {632 + 4 * i: n for i, n in enumerate(_ENH)}
PROPS.update({756 + 4 * i: 'pct_' + n for i, n in enumerate(_SCALE)})
PROPS.update({608: 'pct_damage_reduce', 612: 'pct_crit', 620: 'pct_exp'})
# EPSA_EQ_addon: the equipment item's own base_data / scale_data (equip_item +0x7c..: damage_low, damage_high,
# magic_low, magic_high, defense 140, armor 144, then scale 148 damage, 152 magic, 156 defense, 160 armor)
EQ_PROPS = {140: 'defense', 144: 'armor', 148: 'item_pct_damage', 152: 'item_pct_magic',
            156: 'item_pct_defense', 160: 'item_pct_armor'}


def classify(t):
    t = re.sub(r'N74_GLOBAL__N__ZN5abase6vectorIPvNS_13default_allocEED1Evitem_addon\.cppOFdO9a', '', t)
    m = re.match(r'\d+(\w+?)(I.*)?$', t)
    name = m.group(1) if m else t
    e = {'kind': name}
    n = lambda: int(re.search(r'ILj(\d+)E', t).group(1))
    if name in ('IA_EA_ESS', 'IA_ED_ESS'):
        e['gen'] = 'normal'
        e['ess'] = ['armor', ARMOR.get(n())] if name == 'IA_EA_ESS' else ['decoration', DECO.get(n())]
    elif name in ('item_armor_enhance_resistance', 'item_decoration_enchance_resistance'):
        e['gen'] = 'normal'
        e['ess'] = ['armor' if 'armor' in name else 'decoration', 'resistance', n()]
    elif name in ('item_armor_enhance_all_resistance', 'item_decoration_enhance_all_resistance'):
        e['gen'] = 'normal'
        e['ess'] = ['armor' if 'armor' in name else 'decoration', 'resistance', 'all']
    elif name in ('enhance_weapon_damage_addon', 'enhance_weapon_max_damage_addon',
                  'enhance_weapon_magic_addon', 'enhance_weapon_max_magic_addon'):
        e['gen'] = 'normal'
        f = 'magic' if 'magic' in name else 'damage'
        e['ess'] = ['weapon', f + '_high'] if '_max_' in name else ['weapon', f + '_both']
    elif name in ('item_decoration_magic_resistance_addon', 'item_armor_enhance_resistance_addon',
                  'item_armor_enhance_resistance_addon_2', 'item_armor_enhance_resistance_addon_3'):
        # one resistance up by arg1, another one down by arg2 (ApplyAtGeneration): ints, except
        # item_armor_enhance_resistance_addon which scales them by (1 + f1) and (1 - f2)
        up, down = (int(x) for x in re.search(r'ILj(\d+)ELj(\d+)E', t).groups())
        e['gen'] = 'normal2' if name.endswith('_2') else 'copy'
        e['ess'] = ['decoration' if 'decoration' in name else 'armor', 'res_pair', up, down,
                    'scale' if name == 'item_armor_enhance_resistance_addon' else 'add']
    elif name == 'enhance_weapon_speed_addon':          # GenerateParam int(f * 20); weapon attack_speed -= arg
        e['gen'], e['ess'] = 'x20', ['weapon', 'speed_sub']
    elif name == 'enhance_durability_addon':            # ApplyAtGeneration: durability and max *= f
        e['gen'], e['ess'] = 'copy', ['*', 'dur_scale']
    elif name == 'enhance_weapon_attack_range':         # ApplyAtGeneration: attack_range += f
        e['gen'], e['ess'] = 'copy', ['weapon', 'range_add']
    elif name in ('IA_EA_ESS_SCALE', 'item_armor_scale_enhance_resistance', 'reduce_require_addon'):
        e['gen'] = 'float'
    else:
        e['gen'] = 'copy'
    m = re.search(r'EPSA(?:_EQ)?_addonI(?:i)?Li(\d+)E\d*(\w+?)EE', t)
    if m:
        # arg_addon<MODE>::GenerateParam: POINT keeps the value, DOUBLE_POINT = RandNormal(p1, p2),
        # PERCENT = int(p * 100 + 0.1), DOUBLE_PERCENT = RandNormal of both converted that way
        mode = m.group(2)
        e['gen'] = {'POINT': 'copy', 'DOUBLE_POINT': 'normal', 'PERCENT': 'pct',
                    'DOUBLE_PERCENT': 'pct_normal'}.get(mode, 'copy')
        off = int(m.group(1))
        e['prop'] = (EQ_PROPS if m.group(0).startswith('EPSA_EQ') else PROPS).get(off, off)
    elif name == 'enhance_attack_speed_addon':          # GenerateParam: int(f * 20); Activate: attack_speed -= arg
        e['gen'], e['prop'], e['sign'] = 'x20', 'attack_speed', -1
    elif name == 'enhance_speed_addon':                 # arg_addon<PERCENT>; Activate: walk/run scale += arg
        e['gen'], e['prop'] = 'pct', ['pct_walk_speed', 'pct_run_speed']
    elif name == 'reduce_cast_time_addon':              # GenerateParam: int(f * 100 + 0.1)
        e['gen'] = 'pct'
    elif name == 'enhance_speed_addon_point':           # Activate: walk/run speed += arg (float)
        e['prop'], e['float'] = ['walk_speed', 'run_speed'], True
    return e


def main():
    h = json.load(open(SRC))
    out = {k: classify(v) for k, v in h.items()}
    data = {'_source': '1.2.6 gs InitAllAddon handlers (behaviour only); parameters come from the 0.7.2 '
                       'EQUIPMENT_ADDON list', 'addons': out}
    json.dump(data, open(OUT, 'w', encoding='utf-8'), indent=0)
    from collections import Counter
    print(len(out), Counter(e['gen'] for e in out.values()), Counter(tuple(e.get('ess', ['-']))[:1] for e in out.values()))
    print('wrote', OUT)


if __name__ == '__main__':
    main()
