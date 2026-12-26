"""Read NPC and monster templates from the client's data/elements.data.

The list layout (record size of every list, in file order) was recovered from the client's loader
(elementdataman, 0x5ada80) with tools/re/elem_layout.py.  List 38 = MONSTER_ESSENCE (client data type
0x27), list 57 = NPC_ESSENCE (data type 0x3a), list 58 = NPC talk scripts (variable size).
"""
import struct
from dataclasses import dataclass

TRANSMIT_LIST = 50
EQUIP_LISTS = (3, 6, 9)                 # weapons, armor, decorations (need generated attributes)
# (price, shop price) offsets per item list, from the client's CECIvtr* constructors
PRICE_OFFSETS = {12: (0x164, 0x168), 15: (0x14c, 0x150), 17: (0x14c, 0x150), 19: (0x24c, 0x250),
                 21: (0x148, 0x14c), 22: (0x1c4, 0x1c8), 23: (0x1c4, 0x1c8), 24: (0x148, 0x14c),
                 26: (0x14c, 0x150), 27: (0x148, 0x14c), 29: (0x364, 0x368),
                 31: (0x358, 0x35c), 35: (0x150, 0x154)}
ITEM_LISTS = (3, 6, 9, 12, 15, 17, 19, 21, 22, 23, 24, 26, 27, 28, 29, 31, 33, 35)
LIST_SIZES = [84, 68, 356, 1396, 68, 72, 1096, 68, 72, 1148, 68, 68, 376, 68, 68, 368, 68, 364, 68, 624,
              68, 348, 516, 488, 348, 348, 352, 348, 208, 888, 68, 892, 68, 340, 68, 436, 84, 196, 1608, 72,
              1224, 72, 72, 200, 200, 196, 196, 644, 584, 72, 460, 328, 72, 68, 1224, 72, 68, 812]
MONSTER_LIST, NPC_LIST = 38, 57
# lists after the variable-size talk scripts (list 58), in file order; sizes from the 1.2.6 gs DWARF info,
# checked against the 0.7.2 file (MINE_ESSENCE is 448 bytes here: 0.7.2 has no level_required field)
TAIL_LISTS = [('FACE_TEXTURE', 476), ('FACE_SHAPE', 348), ('FACE_EMOTION_TYPE', 196), ('FACE_EXPRESSION', 336),
              ('FACE_HAIR', 468), ('FACE_MOUSTACHE', 340), ('COLORPICKER', 208), ('CUSTOMIZEDATA', 204),
              ('RECIPE_MAJOR', 68), ('RECIPE_SUB', 68), ('RECIPE', 400), ('ENEMY_FACTION_CONFIG', 196),
              ('CHARRACTER_CLASS_CONFIG', 160), ('PARAM_ADJUST_CONFIG', 612), ('PLAYER_ACTION_INFO_CONFIG', 488),
              ('TASKDICE', 404), ('TASKNORMALMATTER', 344), ('FACE_FALING', 340), ('PLAYER_LEVELEXP_CONFIG', 668),
              ('MINE_TYPE', 68), ('MINE_ESSENCE', 448)]


@dataclass
class MonsterTempl:
    id: int
    name: str
    level: int
    hp: int
    defense: int
    exp: int
    sp: int
    attack: int
    dmg_low: int
    dmg_high: int
    attack_range: float
    walk_speed: float
    run_speed: float
    model: str = ''
    aggressive: int = 0
    attack_interval: float = 2.0
    money_avg: int = 0
    money_var: int = 0
    drop_counts: tuple = (1.0, 0.0, 0.0, 0.0)      # probability of dropping 0..3 items
    drops: tuple = ()                               # ((item id, weight), ...)
    # AI (names/semantics from the 1.2.6 server's MONSTER_ESSENCE / aggro_param; values are the 0.7.2 ones)
    strategy: int = 0               # id_strategy (0 melee, 3 caster, 5 passive...)
    sight_range: float = 8.0        # aggressive monsters notice players this close
    aggro_range: float = 50.0       # target ignored beyond this distance ("ignore range")
    aggro_time: float = 15.0        # seconds without being hit before the monster forgets its target
    faction: int = 0
    monster_faction: int = 0
    ask_help: int = 0               # monster factions called for help when attacked
    can_help: int = 0
    patrol_mode: int = 0
    stand_mode: int = 0
    skill: int = 0                  # id_skill / skill_level: the monster's spell
    skill_level: int = 0
    mdmg_low: int = 0
    mdmg_high: int = 0
    armor: int = 0                  # evasion (1.2.6 name: armor)
    magic_defences: tuple = (0, 0, 0, 0, 0)     # metal, wood, water, fire, earth
    habitat: int = 0                # where it lives: 0 ground, 1 water, 2 air (MONSTER_ESSENCE +0x344)


@dataclass
class ItemTempl:
    id: int
    list: int
    name: str
    pile: int
    level: int = 0
    medicine: tuple = ()        # (cooldown ms, hp total, hp secs, mp total, mp secs)
    price: int = 0
    shop_price: int = 0


@dataclass
class NpcTempl:
    id: int
    name: str
    model: str = ''
    src_monster: int = 0
    transmit: int = 0          # NPC_TRANSMIT_SERVICE id (+0x308)


def _path(b):
    return b.split(b'\0', 1)[0].decode('gbk', 'replace').strip().lower()


def _name(b):
    return b.decode('utf-16-le', 'ignore').split('\0')[0].replace('\u3000', ' ')


class GameData:
    def __init__(self, path):
        d = open(path, 'rb').read()
        p = 0
        offsets = []
        for size in LIST_SIZES:
            cnt = struct.unpack_from('<I', d, p)[0]
            offsets.append((p + 4, cnt))
            p += 4 + cnt * size
        self.monsters = {}
        off, cnt = offsets[MONSTER_LIST]
        for k in range(cnt):
            r = d[off + k * 1608: off + (k + 1) * 1608]
            mid = struct.unpack_from('<I', r, 0)[0]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            f = lambda o: struct.unpack_from('<f', r, o)[0]
            self.monsters[mid] = MonsterTempl(
                mid, _name(r[8:72]), g(0x29c), g(0x2a4), g(0x2a8), g(0x2c4), g(0x2c8), g(0x2dc),
                g(0x2e4), g(0x2e8), f(0x314), f(0x350), f(0x354), _path(r[0x90:0x210]), g(0x330),
                min(5.0, max(1.0, f(0x318))), g(0x2cc), g(0x2d0), struct.unpack_from('<4f', r, 0x538),
                tuple(x for x in (struct.unpack_from('<If', r, 0x548 + 8 * i) for i in range(32)) if x[0] and x[1] > 0),
                strategy=g(0x298), sight_range=float(g(0x2d8)) or 8.0, aggro_range=f(0x33c) or 50.0,
                aggro_time=f(0x340) or 15.0, faction=g(0x88) & 0xffffffff, monster_faction=g(0x8c) & 0xffffffff,
                ask_help=g(0x334) & 0xffffffff, can_help=g(0x338) & 0xffffffff, patrol_mode=g(0x348),
                stand_mode=g(0x34c), skill=g(0x324), skill_level=g(0x328), mdmg_low=g(0x31c), mdmg_high=g(0x320),
                armor=g(0x2e0), magic_defences=struct.unpack_from('<5i', r, 0x2ac),
                habitat=g(0x344))
        self.npcs = {}
        off, cnt = offsets[NPC_LIST]
        for k in range(cnt):
            r = d[off + k * 812: off + (k + 1) * 812]
            nid = struct.unpack_from('<I', r, 0)[0]
            self.npcs[nid] = NpcTempl(nid, _name(r[4:68]), _path(r[0x50:0xd0]), struct.unpack_from('<i', r, 0x4c)[0],
                                      struct.unpack_from('<i', r, 0x308)[0])
        # items: id, [major, sub,] name[32] ... pile_num_max at record end - 12
        self.items = {}
        cjk = lambda s: sum('\u4e00' <= c <= '\u9fff' for c in s)
        for li in ITEM_LISTS:
            off, cnt = offsets[li]
            sz = LIST_SIZES[li]
            for k in range(cnt):
                r = d[off + k * sz: off + (k + 1) * sz]
                iid = struct.unpack_from('<I', r, 0)[0]
                n4, n12 = _name(r[4:68]), _name(r[12:76])
                it = ItemTempl(iid, li, n12 if cjk(n12) > cjk(n4) else n4,
                               max(1, struct.unpack_from('<i', r, sz - 12)[0]))
                po = PRICE_OFFSETS.get(li, (sz - 36, sz - 32))
                if po[1] + 4 <= sz:
                    it.price, it.shop_price = struct.unpack_from('<i', r, po[0])[0], struct.unpack_from('<i', r, po[1])[0]
                if li == 12:            # MEDICINE_ESSENCE
                    v = struct.unpack_from('<9i', r, 332)
                    it.level, it.medicine = v[0], v[1:6]
                self.items[iid] = it
        # weapons: WEAPON_ESSENCE (list 3) has the 1.2.6 field layout up to durability_max (field names from
        # the 1.2.6 gs DWARF info); 0.7.2 lacks levelup_addon/material_need, so price & co. sit 8 bytes earlier
        # EQUIPMENT_ADDON (list 0): id -> (num_params, p1, p2, p3) as raw ints (some params are float bits)
        self.addon_table = {}
        off, cnt = offsets[0]
        for k in range(cnt):
            r = d[off + k * 84: off + (k + 1) * 84]
            self.addon_table[struct.unpack_from('<I', r, 0)[0]] = struct.unpack_from('<4i', r, 68)
        # addon lists of an equipment record: probability_addon_num0..3 then addons[32] {id, probability}
        # (the "drop" list used for monster drops [1.2.6: generate_* GEN_ADDON_MODE 1])
        def addon_lists(r, at, list_at=None):
            list_at = at + 16 if list_at is None else list_at
            return {'addon_num': struct.unpack_from('<4f', r, at),
                    'addons': [struct.unpack_from('<If', r, list_at + 8 * i) for i in range(32)]}
        self.weapon_subs = {}
        off, cnt = offsets[2]
        for k in range(cnt):
            r = d[off + k * 356: off + (k + 1) * 356]
            self.weapon_subs[struct.unpack_from('<I', r, 0)[0]] = {
                'speed_probs': struct.unpack_from('<5f', r, 324), 'attack_speed': struct.unpack_from('<f', r, 344)[0],
                'short_range': struct.unpack_from('<f', r, 348)[0]}
        self.weapons = {}
        off, cnt = offsets[3]
        for k in range(cnt):
            r = d[off + k * 1396: off + (k + 1) * 1396]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            wid = g(0)
            self.weapons[wid] = {
                'major': g(4), 'sub': g(8), 'require_projectile': g(76),
                'req_str': g(0x250), 'req_agi': g(0x254), 'req_eng': g(0x258), 'req_vit': g(0x25c),
                'class_mask': g(0x260), 'req_level': g(0x264), 'level': g(0x268),
                'damage_low': g(0x270), 'damage_high_min': g(0x274), 'damage_high_max': g(0x278),
                'magic_low': g(0x27c), 'magic_high_min': g(0x280), 'magic_high_max': g(0x284),
                'attack_range': struct.unpack_from('<f', r, 0x288)[0], 'short_range_mode': g(0x28c),
                'dur_min': g(0x290), 'dur_max': g(0x294), 'dur_drop_min': g(0x550), 'dur_drop_max': g(0x554),
                'fixed_props': g(620), **addon_lists(r, 700, 720)}     # weapons: probability_unique at 716
            if wid in self.items:
                self.items[wid].price, self.items[wid].shop_price = g(0x298), g(0x29c)
        # armor: ARMOR_ESSENCE (list 6), same idea: 1.2.6 layout up to durability_max, price 8 bytes earlier;
        # ARMOR_SUB_TYPE (list 5) equip_mask gives the equipment slot (bit index)
        self.armor_subs = {}
        off, cnt = offsets[5]
        for k in range(cnt):
            r = d[off + k * 72: off + (k + 1) * 72]
            self.armor_subs[struct.unpack_from('<I', r, 0)[0]] = struct.unpack_from('<I', r, 68)[0]
        self.armors = {}
        off, cnt = offsets[6]
        for k in range(cnt):
            r = d[off + k * 1096: off + (k + 1) * 1096]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            aid = g(0)
            self.armors[aid] = {
                'major': g(4), 'sub': g(8), 'level': g(0x170), 'req_str': g(0x174), 'req_agi': g(0x178),
                'req_eng': g(0x17c), 'req_vit': g(0x180), 'class_mask': g(0x184), 'req_level': g(0x188),
                'defence': (g(0x190), g(0x194)), 'magic_defences': [(g(0x198 + 8 * i), g(0x19c + 8 * i)) for i in range(5)],
                'mp_enhance': (g(0x1c0), g(0x1c4)), 'hp_enhance': (g(0x1c8), g(0x1cc)), 'armor_enhance': (g(0x1d0), g(0x1d4)),
                'dur_min': g(0x1d8), 'dur_max': g(0x1dc), 'dur_drop_min': g(0x424), 'dur_drop_max': g(0x428),
                'equip_mask': self.armor_subs.get(g(8), 0), 'fixed_props': g(396), **addon_lists(r, 532)}
            if aid in self.items:
                self.items[aid].price, self.items[aid].shop_price = g(0x1e0), g(0x1e4)
        # decorations: DECORATION_ESSENCE (list 9), same idea as armor: 1.2.6 field layout up to durability_max
        # (offset 568); 0.7.2 has no levelup_addon/material_need, so price & co. sit 8 bytes earlier.
        # DECORATION_SUB_TYPE (list 8) equip_mask gives the slot(s) (rings: two bits)
        self.decoration_subs = {}
        off, cnt = offsets[8]
        for k in range(cnt):
            r = d[off + k * 72: off + (k + 1) * 72]
            self.decoration_subs[struct.unpack_from('<I', r, 0)[0]] = struct.unpack_from('<I', r, 68)[0]
        self.decorations = {}
        off, cnt = offsets[9]
        for k in range(cnt):
            r = d[off + k * 1148: off + (k + 1) * 1148]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            did = g(0)
            self.decorations[did] = {
                'major': g(4), 'sub': g(8), 'level': g(460), 'req_str': g(464), 'req_agi': g(468),
                'req_eng': g(472), 'req_vit': g(476), 'class_mask': g(480), 'req_level': g(484),
                'damage': (g(492), g(496)), 'magic': (g(500), g(504)), 'defence': (g(508), g(512)),
                'magic_defences': [(g(516 + 8 * i), g(520 + 8 * i)) for i in range(5)],
                'armor_enhance': (g(556), g(560)), 'dur_min': g(564), 'dur_max': g(568),
                'dur_drop_min': g(1112), 'dur_drop_max': g(1116),
                'equip_mask': self.decoration_subs.get(g(8), 0), 'fixed_props': g(488), **addon_lists(r, 584)}
            if did in self.items:
                self.items[did].price, self.items[did].shop_price = g(572), g(576)
        # flying items: FLYSWORD_ESSENCE (list 22) and WINGMANWING_ESSENCE (list 23) have the 1.2.6 layout
        self.flyswords = {}
        off, cnt = offsets[22]
        for k in range(cnt):
            r = d[off + k * 516: off + (k + 1) * 516]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            f = lambda o: struct.unpack_from('<f', r, o)[0]
            self.flyswords[g(0)] = {'level': g(460), 'req_level': g(464), 'speed': (f(468), f(472)),
                                    'rush': (f(476), f(480)), 'time': (f(484), f(488)), 'time_per_element': f(492),
                                    'class_mask': g(500)}
            if g(0) in self.items:
                self.items[g(0)].price, self.items[g(0)].shop_price = g(452), g(456)
        self.wings = {}
        off, cnt = offsets[23]
        for k in range(cnt):
            r = d[off + k * 488: off + (k + 1) * 488]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            self.wings[g(0)] = {'req_level': g(460), 'speed': struct.unpack_from('<f', r, 464)[0],
                                'mp_launch': g(468), 'mp_per_second': g(472)}
            if g(0) in self.items:
                self.items[g(0)].price, self.items[g(0)].shop_price = g(452), g(456)
        # teleport services: id, name[32], n, targets[32] {target id (world_targets), fee, min level}
        self.transmit = {}
        off, cnt = offsets[TRANSMIT_LIST]
        for k in range(cnt):
            r = d[off + k * 460: off + (k + 1) * 460]
            sid, n = struct.unpack_from('<I', r, 0)[0], struct.unpack_from('<i', r, 68)[0]
            self.transmit[sid] = [struct.unpack_from('<3i', r, 72 + 12 * i) for i in range(max(0, min(n, 32)))]
        # gathering points: MINE_ESSENCE, after the talk scripts.  Field names from the 1.2.6 gs DWARF info
        # (id, id_type, name, level, id_equipment_required, eliminate_tool, time_min/max, exp, skillpoint,
        # file_model, materials[16]{id, probability}, num1/probability1/num2/probability2, task_in/out,
        # uninterruptable, npcgen[4], aggros, permenent); values are the 0.7.2 ones.
        q = p + 4
        for _ in range(struct.unpack_from('<I', d, p)[0]):     # talk_proc: id, text[64], windows...
            q += 4 + 0x80
            nw = struct.unpack_from('<i', d, q)[0]; q += 4
            for _w in range(nw):
                q += 8
                tl = struct.unpack_from('<i', d, q)[0]; q += 4 + tl * 2
                no = struct.unpack_from('<i', d, q)[0]; q += 4 + no * 0x88
        tail = {}
        for name, sz in TAIL_LISTS:
            c = struct.unpack_from('<I', d, q)[0]
            tail[name] = (q + 4, c, sz)
            q += 4 + c * sz
        # experience from level n to n+1: PLAYER_LEVELEXP_CONFIG id 202 玩家升级曲线表1 (id, name, int exp[150] at
        # +0x44); the same 150 values as the 1.2.6 table (55, 220, 495 ... 23940000)
        off, cnt, sz = tail['PLAYER_LEVELEXP_CONFIG']
        self.level_exp = list(struct.unpack_from('<150i', d, off + 0x44)) if cnt else []
        self.mines = {}
        off, cnt, sz = tail['MINE_ESSENCE']
        for k in range(cnt):
            r = d[off + k * sz: off + (k + 1) * sz]
            g = lambda o: struct.unpack_from('<i', r, o)[0]
            f = lambda o: struct.unpack_from('<f', r, o)[0]
            self.mines[g(0)] = {
                'name': _name(r[8:72]), 'type': g(4), 'level': g(72), 'tool': g(76), 'eliminate_tool': g(80),
                'time': (g(84), g(88)), 'exp': g(92), 'sp': g(96), 'model': _path(r[100:228]),
                'materials': tuple((g(228 + 8 * i), f(232 + 8 * i)) for i in range(16) if g(228 + 8 * i)),
                'num1': g(356), 'prob1': f(360), 'num2': g(364), 'prob2': f(368),
                'task_in': g(372), 'task_out': g(376), 'uninterruptable': r[380], 'permanent': g(444)}

    def has_model(self, kind, tid, files):
        if kind == 'monster':
            m = self.monsters.get(tid)
            return bool(m and m.model in files)
        n = self.npcs.get(tid)
        if not n:
            return False
        if n.model:
            return n.model in files
        return self.has_model('monster', n.src_monster, files)
