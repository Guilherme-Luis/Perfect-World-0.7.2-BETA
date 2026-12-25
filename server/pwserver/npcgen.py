"""Reader for Perfect World server npcgen.data (version 10, as found in the 1.2.6 server).

Header : i32 version, i32 n_areas, i32 n_resources, i32 n_dynamics, i32 n_triggers
Area   : i32 type, i32 n_groups, f32 pos[3], f32 dir[3], f32 spread[3], i32 npc_type, i32 group_type,
         u8 init_gen, u8 auto_revive, u8 valid_once, i32 gen_id, i32 trigger, i32 life_time, i32 max_num
         (71 bytes) followed by n_groups x Group
Group  : i32 template_id, i32 amount, i32 respawn, i32 dead_time, i32 aggressive, f32 offset_water,
         f32 offset_turn, i32 group, i32 group_help, i32 need_help, u8 has_name?, u8 patrol?, u8 ?,
         i32 path_id, i32 path_type, i32 speed, i32 dead_time2  (60 bytes)
ResArea: f32 pos[3], f32 ext_x, f32 ext_z, i32 n_res, u8 init_gen, u8 auto_revive, u8 valid_once,
         i32 gen_id, u8 dir[2], u8 rad, i32 ctrl_id, i32 max_num  (42 bytes) followed by n_res x Res
Res    : i32 res_type, i32 template_id, u32 refresh_time, u32 number, f32 height_offset  (20 bytes)
(field names from the 1.2.6 gs DWARF info: NPCGENFILERESAREA7 / NPCGENFILERES)
"""
import struct
from dataclasses import dataclass, field
from typing import List


@dataclass
class Group:
    tid: int
    amount: int
    respawn: int
    aggressive: int


@dataclass
class Area:
    type: int
    pos: tuple
    dir: tuple
    spread: tuple
    npc_type: int
    groups: List[Group] = field(default_factory=list)


@dataclass
class Res:
    type: int
    tid: int
    refresh: int
    number: int
    hei_off: float


@dataclass
class ResArea:
    pos: tuple
    ext: tuple
    init_gen: int
    auto_revive: int
    dir: tuple
    ctrl_id: int
    max_num: int
    res: List[Res] = field(default_factory=list)


def read(path):
    d = open(path, 'rb').read()
    version, n_areas, n_res, n_dyn, n_trig = struct.unpack_from('<5i', d, 0)
    p = 20
    areas = []
    for _ in range(n_areas):
        typ, n = struct.unpack_from('<2i', d, p)
        pos = struct.unpack_from('<3f', d, p + 8)
        dr = struct.unpack_from('<3f', d, p + 20)
        sp = struct.unpack_from('<3f', d, p + 32)
        npc_type = struct.unpack_from('<i', d, p + 44)[0]
        p += 71
        a = Area(typ, pos, dr, sp, npc_type)
        for _g in range(n):
            tid, amount, respawn, dead, aggr = struct.unpack_from('<5i', d, p)
            a.groups.append(Group(tid, amount, respawn, aggr))
            p += 60
        areas.append(a)
    end = p
    res_areas = []
    for _ in range(n_res):
        pos = struct.unpack_from('<3f', d, p)
        ext = struct.unpack_from('<2f', d, p + 12)
        n = struct.unpack_from('<i', d, p + 20)[0]
        init_gen, auto_revive = d[p + 24], d[p + 25]
        dr = (d[p + 31], d[p + 32])
        ctrl, max_num = struct.unpack_from('<2i', d, p + 34)
        p += 42
        ra = ResArea(pos, ext, init_gen, auto_revive, dr, ctrl, max_num)
        for _r in range(n):
            t, tid, refresh, number = struct.unpack_from('<2i2I', d, p)
            ra.res.append(Res(t, tid, refresh, number, struct.unpack_from('<f', d, p + 16)[0]))
            p += 20
        res_areas.append(ra)
    return {'version': version, 'areas': areas, 'res_areas': res_areas, 'end': end, 'size': len(d)}
