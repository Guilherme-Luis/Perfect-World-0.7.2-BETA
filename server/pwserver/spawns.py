"""Generate NPC / monster placements.

The original spawn tables (server-side npcgen) are not part of the client, so placements are generated:
* service NPCs (real templates from elements.data) around every town listed in maps/world/world_targets.txt;
* camps of real monster templates around each town, their level growing with the distance to the three
  race starting cities.
Heights come from the client terrain, so everything stands on the ground. The result is cached in
data/spawns.json, which can be edited by hand (delete it to regenerate).
"""
import json, math, os, random, re

START_CITIES = [(1550.0, 900.0), (-758.5, -1342.1), (-1479.5, 988.5)]   # 祖龙城, 积羽城, 万化城
SERVICE_KINDS = ['药师', '铁匠', '货郎', '传送', '钱庄', '裁缝', '巧匠', '驿站', '卫兵']
SMALL_TOWN_KINDS = ['药师', '铁匠', '货郎', '传送', '卫兵']
# the set the player meets at the default spawn (祖龙城南): human-town services + 城南郑药师
HOME_SET = list(range(2161, 2177)) + [2109]


def load_towns(map_dir):
    txt = open(os.path.join(map_dir, 'world_targets.txt'), 'rb').read().decode('utf-16')
    towns = []
    for m in re.finditer(r'(\d+)\t(\S+)\t"([-\d.]+)[,，]([-\d.]+)[,，]([-\d.]+)"', txt):
        towns.append({'id': int(m[1]), 'name': m[2], 'x': float(m[3]), 'y': float(m[4]), 'z': float(m[5])})
    return towns


def zone_level(x, z):
    d = min(math.hypot(x - cx, z - cz) for cx, cz in START_CITIES)
    return max(1, min(90, 1 + int(d / 80)))


def model_index(element_dir):
    import sys
    sys.path.insert(0, os.path.join(element_dir, '..', '..', 'tools'))
    from pck import Pck
    files = set()
    for name in ('models', 'litmodels'):
        fn = os.path.join(element_dir, name + '.pck')
        if os.path.exists(fn):
            files |= {e.path.lower() for e in Pck(fn).entries}
    return files


def generate(gamedata, terrain, map_dir, seed=2005):
    rnd = random.Random(seed)
    files = model_index(os.path.join(map_dir, '..', '..'))
    ok = lambda kind, tid: gamedata.has_model(kind, tid, files)
    towns = load_towns(map_dir)
    out = []

    def ground(x, z, fallback=None):
        h = terrain.height(x, z)
        return fallback if h is None else h

    # ---- service NPCs ----
    pools = {k: [n.id for n in gamedata.npcs.values() if n.name.startswith(k) and ok('npc', n.id)]
             for k in SERVICE_KINDS}
    cursor = {k: 0 for k in SERVICE_KINDS}

    def take(kind):
        pool = pools[kind]
        if not pool:
            return None
        tid = pool[cursor[kind] % len(pool)]
        cursor[kind] += 1
        return tid

    for t in towns:
        if t['name'] == '祖龙城南':
            tids = [t_ for t_ in HOME_SET if ok('npc', t_)]
        else:
            kinds = SERVICE_KINDS if t['name'].endswith('城') or '城' in t['name'][:3] else SMALL_TOWN_KINDS
            tids = [x for x in (take(k) for k in kinds) if x]
        r = 10.0 if len(tids) <= 6 else 14.0
        for k, tid in enumerate(tids):
            a = 2 * math.pi * k / len(tids) + rnd.uniform(-0.1, 0.1)
            x, z = t['x'] + r * math.cos(a), t['z'] + r * math.sin(a)
            y = ground(x, z, t['y'])
            # face the centre of the plaza
            d = int(round((math.degrees(math.atan2(t['z'] - z, t['x'] - x)) % 360) / 1.40625)) & 0xff
            out.append({'kind': 'npc', 'tid': tid, 'name': gamedata.npcs[tid].name, 'x': x, 'y': y, 'z': z,
                        'dir': d, 'town': t['name']})

    # ---- monster camps ----
    monsters = [m for m in gamedata.monsters.values()
                if m.exp > 0 and 0 < m.hp < 1000000 and m.level > 0 and '错误' not in m.name and m.name
                and ok('monster', m.id)]
    town_xz = [(t['x'], t['z']) for t in towns]
    for t in towns:
        for _ in range(4):
            for _try in range(12):
                a = rnd.uniform(0, 2 * math.pi)
                dist = rnd.uniform(70, 220)
                cx, cz = t['x'] + dist * math.cos(a), t['z'] + dist * math.sin(a)
                cy = terrain.height(cx, cz)
                if cy is None or cy < 214 or min(math.hypot(cx - x, cz - z) for x, z in town_xz) < 50:
                    continue
                break
            else:
                continue
            lvl = zone_level(cx, cz)
            cands = [m for m in monsters if abs(m.level - lvl) <= 2] or \
                sorted(monsters, key=lambda m: abs(m.level - lvl))[:5]
            m = rnd.choice(cands)
            for _n in range(rnd.randint(4, 7)):
                x, z = cx + rnd.uniform(-12, 12), cz + rnd.uniform(-12, 12)
                y = terrain.height(x, z)
                if y is None or y < 214:
                    continue
                out.append({'kind': 'monster', 'tid': m.id, 'name': m.name, 'level': m.level,
                            'x': x, 'y': y, 'z': z, 'dir': rnd.randint(0, 255), 'town': t['name']})
    return out


def load_or_generate(path, gamedata, terrain, map_dir):
    if os.path.exists(path):
        return json.load(open(path, encoding='utf-8'))
    sp = generate(gamedata, terrain, map_dir)
    json.dump(sp, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return sp
