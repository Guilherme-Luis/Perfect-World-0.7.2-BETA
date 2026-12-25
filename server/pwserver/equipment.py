"""Equipment instances: the attribute "content" the 0.7.2 client expects for weapons.

Generation follows the 1.2.6 game server [1.2.6: itemdataman::generate_weapon<NORMAL>] using the 0.7.2
WEAPON_ESSENCE / WEAPON_SUB_TYPE values.  The byte layout is the one the 0.7.2 client parses
(CECIvtrEquip::SetItemInfo 0x472580 + CECIvtrWeapon::SetItemInfo 0x478600), identical to 1.2.6:
  prerequisition  { i16 level, race(class mask), strength, vitality, agility, energy; i32 durability, max }
  i16 essence size, u8 made tag, u8 maker-name length (+ name)
  weapon_essence  { i16 weapon_type, weapon_delay; i32 class, level, require_projectile, damage_low,
                    damage_high, magic_damage_low, magic_damage_high, attack_speed; f32 range, short_range }
  i16 socket count, i16 socket flag, i32 sockets[count], i32 addon count, addons...
Armor and decorations use the same frame with their own 36-byte essence.
Addons: i32 count, then per addon i32 (id | arg count << 13 | embedded << 15) and the args (client
CECIvtrEquip::SetItemInfo).  Dropped equipment rolls random addons as the 1.2.6 server does, with the
0.7.2 addon lists/values and the per-id behaviour table data/addons126.json.
"""
import random, struct

DURABILITY_UNIT = 100       # the client shows durability / 100 (CECIvtrWeapon defaults use essence * 100)


def rand_normal(lo, hi):
    """[1.2.6: abase::RandNormal] lo + int((hi - lo + 1) * (u1 + u2) / 2)"""
    if hi < lo:
        lo, hi = hi, lo
    return lo + min(hi - lo, int((hi - lo + 1) * (random.random() + random.random()) * 0.5))


ADDON_RULES = {}           # addon id (str) -> behaviour, loaded by the world from data/addons126.json


def _f(i):
    return struct.unpack('<f', struct.pack('<i', i))[0]


def _i(f):
    return struct.unpack('<i', struct.pack('<f', f))[0]


def roll_addon(aid, table):
    """[1.2.6: itemdataman::generate_addon -> <handler>::GenerateParam] -> [id, [args]] or None"""
    ent = table.get(aid)
    if not ent:
        return None
    num, params = ent[0], list(ent[1:1 + max(0, min(3, ent[0]))])
    g = ADDON_RULES.get(str(aid), {}).get('gen', 'copy')
    if g == 'normal' and num >= 2:
        args = [rand_normal(params[0], params[1])]
    elif g == 'normal2' and num >= 3:
        args = [rand_normal(params[0] - params[2], params[0] + params[2]),
                rand_normal(params[1] - params[2], params[1] + params[2])]
    elif g == 'float' and num >= 2:
        lo, hi = sorted((_f(params[0]), _f(params[1])))
        args = [_i(random.uniform(lo, hi))]
    elif g == 'x20' and num >= 1:
        args = [int(_f(params[0]) * 20)]
    elif g == 'pct' and num >= 1:
        args = [int(_f(params[0]) * 100 + 0.1)]
    elif g == 'pct_normal' and num >= 2:
        args = [rand_normal(int(_f(params[0]) * 100 + 0.1), int(_f(params[1]) * 100 + 0.1))]
    else:
        args = params
    return [aid, args]


def generate_addons(e, table):
    """[1.2.6: generate_* -> RandSelect(probability_addon_num) addons, each RandSelect(addons[32])
    (generate_equipment_addon_buffer); items with fixed_props get all their listed addons]"""
    if e.get('fixed_props'):
        ids = [aid for aid, _p in e['addons'] if aid > 0]
    else:
        ids = []
        for _ in range(rand_select(e['addon_num'])):
            aid = e['addons'][rand_select([p for _a, p in e['addons']])][0]
            # item_addon_random (a placeholder for the "make" list) is not generated here
            if aid > 0 and ADDON_RULES.get(str(aid), {}).get('kind') != 'item_addon_random':
                ids.append(aid)
    return [x for x in (roll_addon(a, table) for a in ids) if x]


def apply_addons(a, kind):
    """[1.2.6: <handler>::ApplyAtGeneration] addons that change the item's own essence values"""
    for aid, args in a.get('addons', ()):
        ess = ADDON_RULES.get(str(aid), {}).get('ess')
        if not ess or ess[0] not in (kind, '*') or not args:
            continue
        v = args[0]
        if ess[1] == 'dur_scale':
            a['durability'] = int(a['durability'] * _f(v))
            a['max_durability'] = int(a['max_durability'] * _f(v))
        elif ess[1] == 'speed_sub':                     # weapon attack interval in 50 ms ticks
            a['attack_speed'] = max(1, a['attack_speed'] - v)
        elif ess[1] == 'range_add':
            a['attack_range'] += _f(v)
        elif ess[1] == 'res_pair':
            up, down, how = ess[2], ess[3], ess[4]
            v2 = args[1] if len(args) > 1 else 0
            if how == 'scale':          # floats: resistance * (1 + f1), other * (1 - f2)
                a['resistance'][up] = int(a['resistance'][up] * (1 + _f(v)))
                a['resistance'][down] = int(a['resistance'][down] * (1 - _f(v2)))
            else:
                a['resistance'][up] += v
                a['resistance'][down] -= v2
        elif ess[1] == 'resistance':
            for i in (range(5) if ess[2] == 'all' else (ess[2],)):
                a['resistance'][i] += v
        elif ess[1] in ('damage_both', 'magic_both'):
            f = 'damage' if ess[1] == 'damage_both' else 'magic'
            a[f + '_low'] += v
            a[f + '_high'] += v
        elif ess[1] in a:
            a[ess[1]] += v
    return a


def addon_bonus(items):
    """Totals of the equipped items' player-property addons.  [1.2.6: EPSA_addon / EPSA_EQ_addon /
    enhance_*_addon ::Activate] -> {property name: value}"""
    t = {}
    for a in items:
        if not a or a.get('kind') in ('flysword', 'wing'):
            continue
        for aid, args in a.get('addons', ()):
            r = ADDON_RULES.get(str(aid), {})
            prop = r.get('prop')
            if not prop or not args:
                continue
            v = _f(args[0]) if r.get('float') else args[0]
            v *= r.get('sign', 1)
            for p in (prop if isinstance(prop, list) else [prop]):
                if p.startswith('item_pct_'):       # percent of this item's own value
                    base = {'damage': 'damage', 'magic': 'magic', 'defense': 'defense', 'armor': 'armor'}[p[9:]]
                    own = a.get(base, a.get(base + '_low', 0)) or 0
                    t[base if base in ('defense', 'armor') else base + '_low'] = \
                        t.get(base if base in ('defense', 'armor') else base + '_low', 0) + own * v // 100
                else:
                    t[p] = t.get(p, 0) + v
    return t


def addon_bytes(addons):
    b = struct.pack('<i', len(addons))
    for aid, args in addons:
        b += struct.pack('<i', (aid & 0x1fff) | (len(args) & 3) << 13) + struct.pack('<%di' % len(args), *args)
    return b


def rand_select(probs):
    """[1.2.6: abase::RandSelect] cumulative pick, index 0 when nothing matches"""
    r = random.random()
    for i, p in enumerate(probs):
        if r <= p:
            return i
        r -= p
    return 0


def generate_weapon(w, sub, dropped=False, sockets=(1.0, 0.0, 0.0)):
    """Returns the weapon's attribute dict.  [1.2.6: itemdataman::generate_weapon]"""
    dur_max = rand_normal(w['dur_min'], w['dur_max'])
    dur = min(rand_normal(w['dur_drop_min'], w['dur_drop_max']), dur_max) if dropped else dur_max
    speed = int((sub['attack_speed'] if sub else 0.8) * 20.0 + 0.1) + rand_select(sub['speed_probs'] if sub else (0, 0, 1)) - 2
    return {
        'level': w['req_level'], 'race': w['class_mask'], 'strength': w['req_str'], 'vitality': w['req_vit'],
        'agility': w['req_agi'], 'energy': w['req_eng'],
        'durability': dur * DURABILITY_UNIT, 'max_durability': dur_max * DURABILITY_UNIT,
        'weapon_type': 0 if w['short_range_mode'] == 1 else 1,      # 1 = ranged (uses agility)
        'weapon_class': w['major'], 'weapon_level': w['level'], 'require_projectile': w['require_projectile'],
        'damage_low': w['damage_low'], 'damage_high': rand_normal(w['damage_high_min'], w['damage_high_max']),
        'magic_low': w['magic_low'], 'magic_high': rand_normal(w['magic_high_min'], w['magic_high_max']),
        'attack_speed': speed, 'attack_range': w['attack_range'],
        'short_range': sub['short_range'] if sub else 0.0,
        'sockets': rand_select(sockets),
    }


def generate_armor(r, dropped=False, sockets=(1.0, 0.0, 0.0)):
    """[1.2.6: itemdataman::generate_armor] defence, armor, mp/hp enhance and the 5 resistances are
    RandNormal(low, high) of the ARMOR_ESSENCE ranges."""
    dur_max = rand_normal(r['dur_min'], r['dur_max'])
    dur = min(rand_normal(r['dur_drop_min'], r['dur_drop_max']), dur_max) if dropped else dur_max
    return {
        'level': r['req_level'], 'race': r['class_mask'], 'strength': r['req_str'], 'vitality': r['req_vit'],
        'agility': r['req_agi'], 'energy': r['req_eng'],
        'durability': dur * DURABILITY_UNIT, 'max_durability': dur_max * DURABILITY_UNIT,
        'defense': rand_normal(*r['defence']), 'armor': rand_normal(*r['armor_enhance']),
        'mp_enhance': rand_normal(*r['mp_enhance']), 'hp_enhance': rand_normal(*r['hp_enhance']),
        'resistance': [rand_normal(lo, hi) for lo, hi in r['magic_defences']],
        'sockets': rand_select(sockets), 'kind': 'armor',
    }


def armor_bytes(a):
    b = struct.pack('<6h2i', a['level'], a['race'], a['strength'], a['vitality'], a['agility'], a['energy'],
                    a['durability'], a['max_durability'])
    ess = struct.pack('<9i', a['defense'], a['armor'], a['mp_enhance'], a['hp_enhance'], *a['resistance'])
    b += struct.pack('<hBB', len(ess), 0, 0) + ess
    b += struct.pack('<hh', a['sockets'], 0) + b'\0\0\0\0' * a['sockets']
    b += addon_bytes(a.get('addons', ()))
    return b


def generate_decoration(r, dropped=False):
    """[1.2.6: itemdataman::generate_decoration] like armor: damage, magic damage, defence, armor and the
    5 resistances are RandNormal(low, high) of the DECORATION_ESSENCE ranges (no sockets)."""
    dur_max = rand_normal(r['dur_min'], r['dur_max'])
    dur = min(rand_normal(r['dur_drop_min'], r['dur_drop_max']), dur_max) if dropped else dur_max
    return {
        'level': r['req_level'], 'race': r['class_mask'], 'strength': r['req_str'], 'vitality': r['req_vit'],
        'agility': r['req_agi'], 'energy': r['req_eng'],
        'durability': dur * DURABILITY_UNIT, 'max_durability': dur_max * DURABILITY_UNIT,
        'damage': rand_normal(*r['damage']), 'magic': rand_normal(*r['magic']),
        'defense': rand_normal(*r['defence']), 'armor': rand_normal(*r['armor_enhance']),
        'resistance': [rand_normal(lo, hi) for lo, hi in r['magic_defences']], 'kind': 'decoration',
    }


def decoration_bytes(a):
    # client CECIvtrDecoration::SetItemInfo (0x4709e0): prerequisition, then the 36-byte
    # _decoration_essence { damage, magic_damage, defense, armor, resistance[5] }, then sockets/addons
    b = struct.pack('<6h2i', a['level'], a['race'], a['strength'], a['vitality'], a['agility'], a['energy'],
                    a['durability'], a['max_durability'])
    ess = struct.pack('<9i', a['damage'], a['magic'], a['defense'], a['armor'], *a['resistance'])
    b += struct.pack('<hBB', len(ess), 0, 0) + ess
    b += struct.pack('<hh', 0, 0)                   # sockets
    b += addon_bytes(a.get('addons', ()))
    return b


FLY_SLOT = 12               # equipment slot of flying swords and wings (client CECHostPlayer fly command)


def generate_flysword(f):
    """[1.2.6: itemdataman::generate_flysword] max time = RandNormal(time_max_min, time_max_max),
    starting with half of it; speeds Rand(min, max)."""
    t = rand_normal(int(f['time'][0]), int(f['time'][1]))
    return {'kind': 'flysword', 'cur_time': int(t * 0.5), 'max_time': t, 'req_level': f['req_level'],
            'level': f['level'], 'race': f['class_mask'], 'time_per_element': int(f['time_per_element']),
            'speed': random.uniform(*f['speed']), 'rush': random.uniform(*f['rush'])}


def generate_wing(w):
    """[1.2.6: itemdataman::generate_wingmanwing] values copied from the essence"""
    return {'kind': 'wing', 'req_level': w['req_level'], 'mp_launch': w['mp_launch'],
            'mp_per_second': w['mp_per_second'], 'speed': w['speed']}


def flysword_bytes(a):
    # client CECIvtrFlySword::SetItemInfo: 28-byte essence, then made tag + maker name
    return struct.pack('<2i2h2i2f', a['cur_time'], a['max_time'], a['req_level'], a['level'], a['race'],
                       a['time_per_element'], a['speed'], a['rush']) + b'\0\0'


def wing_bytes(a):
    # client CECIvtrWing::SetItemInfo: 16-byte essence, then made tag + maker name
    return struct.pack('<3if', a['req_level'], a['mp_launch'], a['mp_per_second'], a['speed']) + b'\0\0'


def item_bytes(a):
    k = a.get('kind')
    if k == 'flysword':
        return flysword_bytes(a)
    if k == 'wing':
        return wing_bytes(a)
    if k == 'decoration':
        return decoration_bytes(a)
    return armor_bytes(a) if k == 'armor' else weapon_bytes(a)


def equip_slot(mask):
    """Equipment slot = index of the (lowest) bit of the sub type's equip_mask."""
    for i in range(32):
        if mask >> i & 1:
            return i
    return -1


def weapon_bytes(a):
    b = struct.pack('<6h2i', a['level'], a['race'], a['strength'], a['vitality'], a['agility'], a['energy'],
                    a['durability'], a['max_durability'])
    ess = struct.pack('<2h8i2f', a['weapon_type'], 0, a['weapon_class'], a['weapon_level'], a['require_projectile'],
                      a['damage_low'], a['damage_high'], a['magic_low'], a['magic_high'], a['attack_speed'],
                      a['attack_range'], a['short_range'])
    b += struct.pack('<hBB', len(ess), 0, 0) + ess
    b += struct.pack('<hh', a['sockets'], 0) + b'\0\0\0\0' * a['sockets']
    b += addon_bytes(a.get('addons', ()))
    return b


def armor_totals(items):
    """Sum of the armor pieces' and decorations' enhancements.  [1.2.6: armor/decoration_equip_item::
    EssenceActivate -> gactive_imp::NormalEnhance + EnhanceResistance]; a decoration's damage and magic
    damage go to both the low and high values (decoration_equip_item::UpdateEssence)."""
    t = {'defense': 0, 'armor': 0, 'hp': 0, 'mp': 0, 'damage': 0, 'magic': 0, 'resistance': [0] * 5}
    for a in items:
        if a and a.get('kind') in ('armor', 'decoration'):
            t['defense'] += a['defense']; t['armor'] += a['armor']
            t['hp'] += a.get('hp_enhance', 0); t['mp'] += a.get('mp_enhance', 0)
            t['damage'] += a.get('damage', 0); t['magic'] += a.get('magic', 0)
            t['resistance'] = [x + y for x, y in zip(t['resistance'], a['resistance'])]
    return t


def weapon_props(a):
    """Weapon part of the player's properties (rules126.player_stats weapon argument)."""
    return {'damage_low': a['damage_low'], 'damage_high': a['damage_high'], 'magic_low': a['magic_low'],
            'magic_high': a['magic_high'], 'attack_speed': a['attack_speed'], 'attack_range': a['attack_range'],
            'ranged': a['weapon_type'] == 1}


def can_equip(a, cls, level, stats):
    """[1.2.6: prerequisition check] level, class bit, strength/agility/vitality/energy."""
    return (level >= a['level'] and (a['race'] >> cls) & 1 and stats['strength'] >= a['strength']
            and stats['agility'] >= a['agility'] and stats['vitality'] >= a['vitality']
            and stats['energy'] >= a['energy'])
