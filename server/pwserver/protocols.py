"""GNET protocol ids and layouts recovered from elementclient.exe (build 2005-11-10, version 0x702).

Layouts were obtained by emulating each protocol's unmarshal() in Unicorn (tools/re/emu.py).
"""
from dataclasses import dataclass, field
from typing import List
from .octets import Writer, Reader

CLIENT_VERSION = 0x702

# ---- protocol type ids ----
CHALLENGE = 0x01
RESPONSE = 0x02            # NOTE: 2 and 3 are swapped compared with later PW versions
KEYEXCHANGE = 0x03
ONLINEANNOUNCE = 0x04
ERRORINFO = 0x05
STATUSANNOUNCE = 0x06
ROLESTATUSANNOUNCE = 0x07
GAMEDATASEND = 0x22
PLAYERLOGOUT = 0x45
SELECTROLE = 0x46
SELECTROLE_RE = 0x47
ENTERWORLD = 0x48
PUBLICCHAT = 0x4F
CHATMESSAGE = 0x50
ROLELIST = 0x52
ROLELIST_RE = 0x53
CREATEROLE = 0x54
CREATEROLE_RE = 0x55
DELETEROLE = 0x56
DELETEROLE_RE = 0x57
UNDODELETEROLE = 0x58
UNDODELETEROLE_RE = 0x59
KEEPALIVE = 0x5A
PLAYERBASEINFO = 0x5B
PLAYERBASEINFO_RE = 0x5C
PRIVATECHAT = 0x60
PLAYERBASEINFOCRC = 0x62
PLAYERBASEINFOCRC_RE = 0x63
SETCUSTOMDATA = 0x64
SETCUSTOMDATA_RE = 0x65
SETUICONFIG = 0x66
SETUICONFIG_RE = 0x67
GETUICONFIG = 0x68
GETUICONFIG_RE = 0x69
GETPLAYERBRIEFINFO = 0x6B
GETPLAYERBRIEFINFO_RE = 0x6C
GETCUSTOMDATA = 0x74
GETCUSTOMDATA_RE = 0x75
GETPLAYERIDBYNAME = 0x76
GETPLAYERIDBYNAME_RE = 0x77
SETHELPSTATES = 0x80
SETHELPSTATES_RE = 0x81
GETHELPSTATES = 0x82
GETHELPSTATES_RE = 0x83
GETFRIENDS = 0xCE
GETFRIENDS_RE = 0xCF
GETSAVEDMSG = 0xD9
GETSAVEDMSG_RE = 0xDA
CHECKNEWMAIL = 0x1068
GETMAILLIST = 0x106A
GETMAILLIST_RE = 0x106B
GETPLAYERFACTIONINFO = 0x12D0
GETPLAYERFACTIONINFO_RE = 0x12D1
ACREPORT = 0x1389

NAMES = {v: k for k, v in globals().items() if k.isupper() and isinstance(v, int) and k != 'CLIENT_VERSION'}

ERR_SUCCESS = 0


def encode(ptype: int, payload: bytes) -> bytes:
    return Writer().cu(ptype).octets(payload).bytes()


# ---- shared data structures ----
@dataclass
class GRoleInventory:
    id: int = 0
    pos: int = 0
    count: int = 0
    max_count: int = 0
    flag: int = 0          # u8 (unknown, 0)
    data: bytes = b''
    proctype: int = 0
    expire_date: int = 0
    guid1: int = 0
    guid2: int = 0

    def marshal(self, w: Writer):
        w.int(self.id).int(self.pos).int(self.count).int(self.max_count).byte(self.flag).octets(self.data)
        w.int(self.proctype).int(self.expire_date).int(self.guid1).int(self.guid2)

    @classmethod
    def unmarshal(cls, r: Reader):
        return cls(r.int(), r.int(), r.int(), r.int(), r.byte(), r.octets(), r.int(), r.int(), r.int(), r.int())


@dataclass
class RoleInfo:
    roleid: int = 0
    gender: int = 0
    race: int = 0
    occupation: int = 0
    level: int = 1
    name: bytes = b''              # UTF-16LE
    custom_data: bytes = b''
    equipment: List[GRoleInventory] = field(default_factory=list)
    status: int = 0                # u8
    delete_time: int = 0
    create_time: int = 0
    lastlogin_time: int = 0
    posx: float = 0.0
    posy: float = 0.0
    posz: float = 0.0
    worldtag: int = 1
    custom_status: bytes = b''
    charactermode: bytes = b''

    def marshal(self, w: Writer):
        w.int(self.roleid).byte(self.gender).byte(self.race).byte(self.occupation).int(self.level)
        w.octets(self.name).octets(self.custom_data)
        w.cu(len(self.equipment))
        for e in self.equipment:
            e.marshal(w)
        w.byte(self.status).int(self.delete_time).int(self.create_time).int(self.lastlogin_time)
        w.float(self.posx).float(self.posy).float(self.posz).int(self.worldtag)
        w.octets(self.custom_status).octets(self.charactermode)

    @classmethod
    def unmarshal(cls, r: Reader):
        ri = cls()
        ri.roleid = r.int(); ri.gender = r.byte(); ri.race = r.byte(); ri.occupation = r.byte(); ri.level = r.int()
        ri.name = r.octets(); ri.custom_data = r.octets()
        ri.equipment = [GRoleInventory.unmarshal(r) for _ in range(r.cu())]
        ri.status = r.byte(); ri.delete_time = r.int(); ri.create_time = r.int(); ri.lastlogin_time = r.int()
        ri.posx = r.float(); ri.posy = r.float(); ri.posz = r.float(); ri.worldtag = r.int()
        ri.custom_status = r.octets(); ri.charactermode = r.octets()
        return ri


# ---- builders (server -> client) ----
def challenge(nonce: bytes, version=CLIENT_VERSION):
    return encode(CHALLENGE, Writer().octets(nonce).int(version).bytes())


def keyexchange(nonce: bytes, blkickuser=0):
    return encode(KEYEXCHANGE, Writer().octets(nonce).byte(blkickuser).bytes())


def onlineannounce(userid, localsid, remain_time=0, zoneid=1):
    return encode(ONLINEANNOUNCE, Writer().int(userid).int(localsid).int(remain_time).byte(zoneid).bytes())


def errorinfo(code, info=b''):
    return encode(ERRORINFO, Writer().byte(code).octets(info).bytes())


def rolelist_re(result, handle, userid, localsid, roles):
    w = Writer().int(result).int(handle).int(userid).int(localsid).cu(len(roles))
    for r in roles:
        r.marshal(w)
    return encode(ROLELIST_RE, w.bytes())


def createrole_re(result, roleid, localsid, roleinfo: RoleInfo):
    w = Writer().int(result).int(roleid).int(localsid)
    roleinfo.marshal(w)
    return encode(CREATEROLE_RE, w.bytes())


def deleterole_re(result, roleid, localsid):
    return encode(DELETEROLE_RE, Writer().int(result).int(roleid).int(localsid).bytes())


def undodeleterole_re(result, roleid, localsid):
    return encode(UNDODELETEROLE_RE, Writer().int(result).int(roleid).int(localsid).bytes())


def selectrole_re(result, data=b''):
    return encode(SELECTROLE_RE, Writer().int(result).octets(data).bytes())


def gamedatasend(data: bytes):
    return encode(GAMEDATASEND, Writer().octets(data).bytes())


def keepalive(code=0):
    return encode(KEEPALIVE, Writer().byte(code).bytes())


def playerlogout(result, roleid, provider_link_id, localsid):
    return encode(PLAYERLOGOUT, Writer().int(result).int(roleid).int(provider_link_id).int(localsid).bytes())
