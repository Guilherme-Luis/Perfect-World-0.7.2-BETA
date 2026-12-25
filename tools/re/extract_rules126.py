"""Extract game-rule VALUES into server/data/rules126.json.

The 0.7.2 elements.data ships its own server config lists (CHARRACTER_CLASS_CONFIG, PARAM_ADJUST_CONFIG,
PLAYER_LEVELEXP_CONFIG): those values are taken from the 0.7.2 file.  Only what 0.7.2 does not contain
comes from 1.2.6: ptemplate.conf (server-only file) and PLAYER_SECONDLEVEL_CONFIG (death exp loss).

Reference only: nothing of 1.2.6 is shipped or loaded at runtime except the numbers written here.
Sources (all inside tools/ref126/, copied from the 1.2.6 VM / client):
  * gamed/ptemplate.conf   [SWORDSMAN]..[ANGEL]: base hp/mp/vitality/energy/strength/agility
  * PW 126 CLIENTE elements.data, server-side config lists that the 0.7.2 elements.data ships EMPTY:
      CHARRACTER_CLASS_CONFIG (list 71 after talk_proc), PARAM_ADJUST_CONFIG, PLAYER_LEVELEXP_CONFIG,
      PLAYER_SECONDLEVEL_CONFIG  (layouts from the gs DWARF info, see tools/re/gsdwarf.py)
How the gs combines them (player_template::__Load + __LoadDataFromDataMan): the class config overrides
the ptemplate values for hp_gen, mp_gen, speeds, attack_speed (x20 -> ticks of 50 ms), attack_range,
crit, vit_hp, eng_mp, agi_attack, agi_armor and the lvlup_* growth; ptemplate keeps hp/mp and the 4 stats.
"""
import json, os, struct

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, '..', 'ref126')
ELEM126 = os.path.join(HERE, '..', '..', 'PW 126 CLIENTE', 'element', 'data', 'elements.data')
ELEM072 = os.path.join(HERE, '..', '..', 'pw-2005', 'element', 'data', 'elements.data')
# lists after talk_proc, in the client's DT order (sizes = 1.2.6 gs DWARF sizes, which 0.7.2 shares here)
TAIL = [('FACE_TEXTURE', 476), ('FACE_SHAPE', 348), ('FACE_EMOTION_TYPE', 196), ('FACE_EXPRESSION', 336),
        ('FACE_HAIR', 468), ('FACE_MOUSTACHE', 340), ('COLORPICKER', 208), ('CUSTOMIZEDATA', 204),
        ('RECIPE_MAJOR', 68), ('RECIPE_SUB', 68), ('RECIPE', 400), ('ENEMY_FACTION_CONFIG', 196),
        ('CHARRACTER_CLASS_CONFIG', 160), ('PARAM_ADJUST_CONFIG', 612), ('PLAYER_ACTION_INFO_CONFIG', 488),
        ('TASKDICE', 404), ('TASKNORMALMATTER', 344), ('FACE_FALING', 340), ('PLAYER_LEVELEXP_CONFIG', 668),
        ('MINE_TYPE', 68), ('MINE_ESSENCE', 452)]


def tail_lists(path, layout_json):
    """Offsets of the lists after talk_proc: walk talk_proc, then the fixed-size lists."""
    d = open(path, 'rb').read()
    lay = json.load(open(layout_json))
    t = [L for L in lay if L['size'] == 'talk'][0]
    p = t['offset']
    for _ in range(t['count']):
        p += 4 + 0x80
        nw = struct.unpack_from('<i', d, p)[0]; p += 4
        for _ in range(nw):
            p += 8
            tl = struct.unpack_from('<i', d, p)[0]; p += 4 + tl * 2
            no = struct.unpack_from('<i', d, p)[0]; p += 4 + no * 0x88
    out = {}
    for name, sz in TAIL:
        c = struct.unpack_from('<I', d, p)[0]
        out[name] = (p + 4, c, sz)
        p += 4 + c * sz
    return d, out
OUT = os.path.join(HERE, '..', '..', 'server', 'data', 'rules126.json')
CLASS_SECTIONS = ['SWORDSMAN', 'MAGE', 'MONK', 'HAG', 'ORGE', 'GENIE', 'ARCHER', 'ANGEL']


def read_ptemplate():
    sec, out = None, {}
    for line in open(os.path.join(REF, 'gamed', 'ptemplate.conf'), encoding='latin1'):
        line = line.split(';')[0].strip()
        if line.startswith('['):
            sec = line.strip('[]')
            out[sec] = {}
        elif '=' in line and sec:
            k, v = (s.strip() for s in line.split('=', 1))
            out[sec][k] = v
    return out


def main():
    pt = read_ptemplate()
    d126 = open(ELEM126, 'rb').read()
    lists126 = json.load(open(os.path.join(REF, 'gamed', 'elements126_configs.json')))
    # 0.7.2 values (its own elements.data)
    d, lists = tail_lists(ELEM072, os.path.join(HERE, 'elements_layout.json'))

    o, c, sz = lists['CHARRACTER_CLASS_CONFIG']
    names = ['class', 'faction', 'enemy_faction', 'attack_speed', 'attack_range', 'hp_gen', 'mp_gen', 'walk_speed',
             'run_speed', 'swim_speed', 'fly_speed', 'crit_rate', 'vit_hp', 'eng_mp', 'agi_attack', 'agi_armor',
             'lvlup_hp', 'lvlup_mp', 'lvlup_dmg', 'lvlup_magic', 'lvlup_defense', 'lvlup_magicdefence', 'aggro_increase']
    cfg = {}
    for i in range(c):
        v = struct.unpack_from('<3I2f2i4f5i2i4fi', d, o + i * sz + 68)
        r = dict(zip(names, v))
        cfg[r['class']] = r
    classes = []
    for k, sec in enumerate(CLASS_SECTIONS):
        p, cc = pt[sec], cfg[k]
        classes.append({
            'name': sec,
            # ptemplate.conf
            'hp': int(p['hp']), 'mp': int(p['mp']), 'vitality': int(p['vitality']), 'energy': int(p['energy']),
            'strength': int(p['strength']), 'agility': int(p['agility']),
            # CHARRACTER_CLASS_CONFIG of the 0.7.2 elements.data (overrides ptemplate, as the 1.2.6 gs does)
            'attack_speed': int(cc['attack_speed'] * 20.0), 'attack_range': round(cc['attack_range'], 3),
            'hp_gen': cc['hp_gen'], 'mp_gen': cc['mp_gen'], 'walk_speed': round(cc['walk_speed'], 3),
            'run_speed': round(cc['run_speed'], 3), 'swim_speed': round(cc['swim_speed'], 3),
            'fly_speed': round(cc['fly_speed'], 3),
            'crit_rate': cc['crit_rate'], 'vit_hp': cc['vit_hp'], 'eng_mp': cc['eng_mp'],
            'agi_attack': cc['agi_attack'], 'agi_armor': cc['agi_armor'], 'lvlup_hp': cc['lvlup_hp'],
            'lvlup_mp': cc['lvlup_mp'], 'lvlup_dmg': round(cc['lvlup_dmg'], 4), 'lvlup_magic': round(cc['lvlup_magic'], 4),
            'lvlup_defense': round(cc['lvlup_defense'], 4)})

    o, c, sz = lists['PARAM_ADJUST_CONFIG']
    level_adjust = [dict(zip(('level_diff', 'exp', 'sp', 'money', 'item', 'attack'),
                             (lambda t: (t[0],) + tuple(round(x, 4) for x in t[1:]))(struct.unpack_from('<i5f', d, o + 68 + 24 * k))))
                    for k in range(16)]
    o, c, sz = lists['PLAYER_LEVELEXP_CONFIG']
    exp = None
    for i in range(c):                                  # the 1.2.6 gs takes the player curve (id 202)
        if struct.unpack_from('<I', d, o + i * sz)[0] == 202 or c == 1:
            exp = list(struct.unpack_from('<150i', d, o + i * sz + 68))
    o, c, sz = lists126['PLAYER_SECONDLEVEL_CONFIG']           # not present in 0.7.2
    exp_lost = [round(x, 4) for x in struct.unpack_from('<256f', d126, o + 68)]

    rules = {
        '_source': 'classes (except base hp/mp/stats), level_adjust, level_exp: 0.7.2 elements.data config lists; '
                   'base hp/mp/stats: 1.2.6 ptemplate.conf; exp_lost: 1.2.6 PLAYER_SECONDLEVEL_CONFIG. '
                   'See tools/re/extract_rules126.py. Formulas (1.2.6 gs) live in server/pwserver/rules126.py.',
        'classes': classes, 'level_exp': exp, 'level_adjust': level_adjust, 'exp_lost': exp_lost,
        'status_points_per_level': 5,                   # player_template::GetStatusPointPerLevel
    }
    json.dump(rules, open(OUT, 'w', encoding='utf-8'), indent=1)
    print('wrote', OUT)
    for cl in classes:
        print(cl)


if __name__ == '__main__':
    main()
