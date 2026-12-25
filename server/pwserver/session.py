"""Link session: GNET framing, security handshake, login and role selection."""
import asyncio, logging, os, time
from . import protocols as P
from .octets import Reader, Writer, cu_decode, from_utf16, MarshalError
from .crypto import Security, ARCFourSecurity, CompressARCFourSecurity, session_key

log = logging.getLogger('link')


class Session:
    _next_sid = 1

    def __init__(self, server, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.server = server
        self.reader = reader
        self.writer = writer
        self.peer = writer.get_extra_info('peername')
        self.localsid = Session._next_sid
        Session._next_sid += 1
        self.isec = Security()
        self.osec = Security()
        self.inbuf = bytearray()
        self.identity = b''
        self.response = b''
        self.userid = 0
        self.roleid = 0
        self.player = None          # world.Player once in game
        self.closed = False

    # ---------- io ----------
    def send(self, data: bytes, what=''):
        if self.closed:
            return
        if what and self.server.verbose:
            log.debug('[%s] >> %s %d bytes', self.localsid, what, len(data))
        self.writer.write(self.osec.update(data))

    def send_proto(self, raw: bytes):
        r = cu_decode(raw, 0)
        name = P.NAMES.get(r[0], hex(r[0])) if r else '?'
        self.send(raw, name)

    async def run(self):
        log.info('[%s] connection from %s', self.localsid, self.peer)
        self.nonce_s = os.urandom(16)
        self.send_proto(P.challenge(self.nonce_s))
        try:
            while True:
                data = await self.reader.read(65536)
                if not data:
                    break
                self.inbuf += self.isec.update(data)
                await self._drain_protocols()
                await self.writer.drain()
        except (ConnectionResetError, ConnectionAbortedError, asyncio.IncompleteReadError):
            pass
        except Exception:
            log.exception('[%s] session error', self.localsid)
        finally:
            self.closed = True
            if self.player:
                self.server.world.leave(self.player)
                self.player = None
            try:
                self.writer.close()
            except Exception:
                pass
            log.info('[%s] disconnected', self.localsid)

    async def _drain_protocols(self):
        while True:
            r1 = cu_decode(self.inbuf, 0)
            if r1 is None:
                return
            ptype, p = r1
            r2 = cu_decode(self.inbuf, p)
            if r2 is None:
                return
            size, p = r2
            if len(self.inbuf) < p + size:
                return
            payload = bytes(self.inbuf[p:p + size])
            del self.inbuf[:p + size]
            name = P.NAMES.get(ptype, hex(ptype))
            if ptype != P.GAMEDATASEND or self.server.verbose:
                log.debug('[%s] << %s (%d) %s', self.localsid, name, size, payload[:48].hex())
            handler = getattr(self, 'on_' + name.lower(), None)
            if handler is None:
                log.info('[%s] unhandled protocol %s (0x%x) %s', self.localsid, name, ptype, payload[:64].hex())
                continue
            try:
                handler(Reader(payload))
            except MarshalError as e:
                log.warning('[%s] bad %s: %s (%s)', self.localsid, name, e, payload.hex())

    # ---------- handshake ----------
    def on_response(self, r: Reader):
        self.identity = r.octets()
        self.response = r.octets()
        username = self.identity.decode('latin-1')
        self.userid = self.server.db.get_or_create_account(username)
        log.info('[%s] login "%s" -> userid %d', self.localsid, username, self.userid)
        # Our KeyExchange carries nonce_s2; the client encrypts everything it sends from now on with
        # ARCFour(HMAC_MD5(identity, response || nonce_s2)).
        nonce = os.urandom(16)
        self.send_proto(P.keyexchange(nonce, 0))
        self.isec = ARCFourSecurity(session_key(self.identity, self.response, nonce))

    def on_keyexchange(self, r: Reader):
        nonce_c = r.octets()
        r.byte()
        # The client decompresses+decrypts with HMAC_MD5(identity, response || nonce_c).
        self.osec = CompressARCFourSecurity(session_key(self.identity, self.response, nonce_c))
        log.info('[%s] key exchange done', self.localsid)
        self.send_proto(P.onlineannounce(self.userid, self.localsid, 0, 1))

    def on_keepalive(self, r: Reader):
        self.send_proto(P.keepalive(0))

    # ---------- roles ----------
    def on_rolelist(self, r: Reader):
        userid, localsid, handle = r.int(), r.int(), r.int()
        roles = self.server.db.roles(self.userid)
        log.info('[%s] role list: %d roles', self.localsid, len(roles))
        self.send_proto(P.rolelist_re(P.ERR_SUCCESS, -1, self.userid, self.localsid, roles))

    def on_createrole(self, r: Reader):
        userid, localsid = r.int(), r.int()
        ri = P.RoleInfo.unmarshal(r)
        name = from_utf16(ri.name)
        log.info('[%s] create role "%s" gender=%d race=%d occ=%d custom=%dB', self.localsid, name,
                 ri.gender, ri.race, ri.occupation, len(ri.custom_data))
        if not name or self.server.db.name_taken(name):
            self.send_proto(P.createrole_re(self.server.cfg['err_dup_name'], -1, self.localsid, ri))
            return
        x, y, z, tag = self.server.cfg['spawn']
        # [1.2.6: gamedbd clsconfig] birth point of each race (occupation 0-2 human, 3-5 untamed, 6-7 winged
        # elf): the class templates of the 1.2.6 database; the heights match the 0.7.2 terrain exactly
        born = {'human': (217.3, 218.52, 2838.37),        # 剑仙城郊外, by 鹏程客栈
                'untamed': (-1442.0, 242.16, 1383.11),    # 应龙谷, 北关营地
                'winged': (-317.43, 218.09, -910.99)}     # 羽嘉森林, 落缨村
        race = 'human' if ri.occupation in (0, 1, 2) else 'untamed' if ri.occupation in (3, 4, 5) else \
            'winged' if ri.occupation in (6, 7) else None
        if race:
            x, y, z = born[race]
        ri.level = 1
        ri.posx, ri.posy, ri.posz, ri.worldtag = x, y, z, tag
        ri.create_time = int(time.time())
        ri.status = 1
        roleid = self.server.db.create_role(self.userid, ri, name)
        if roleid is None:
            self.send_proto(P.createrole_re(self.server.cfg['err_no_slot'], -1, self.localsid, ri))
            return
        log.info('[%s] created roleid %d', self.localsid, roleid)
        self.send_proto(P.createrole_re(P.ERR_SUCCESS, roleid, self.localsid, ri))

    def on_deleterole(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        rr = self.server.db.role(roleid)
        if rr and rr[1]['userid'] == self.userid:
            self.server.db.delete_role(roleid)
            log.info('[%s] deleted role %d', self.localsid, roleid)
            self.send_proto(P.deleterole_re(P.ERR_SUCCESS, roleid, self.localsid))
        else:
            self.send_proto(P.deleterole_re(1, roleid, self.localsid))

    def on_undodeleterole(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        self.send_proto(P.undodeleterole_re(P.ERR_SUCCESS, roleid, self.localsid))

    def on_selectrole(self, r: Reader):
        roleid = r.int()
        rr = self.server.db.role(roleid)
        if not rr or rr[1]['userid'] != self.userid:
            self.send_proto(P.selectrole_re(1))
            return
        self.roleid = roleid
        log.info('[%s] select role %d', self.localsid, roleid)
        self.send_proto(P.selectrole_re(P.ERR_SUCCESS))

    def on_enterworld(self, r: Reader):
        roleid = r.int()
        log.info('[%s] enter world role %d (%s)', self.localsid, roleid, r.rest().hex())
        self.server.world.enter(self, self.roleid or roleid)

    def on_playerlogout(self, r: Reader):
        result, roleid, provider, localsid = r.int(), r.int(), r.int(), r.int()
        log.info('[%s] logout type=%d role=%d', self.localsid, result, roleid)
        if self.player:
            self.server.world.leave(self.player)
            self.player = None
        self.send_proto(P.playerlogout(result, roleid, provider, self.localsid))

    # ---------- in game ----------
    def on_gamedatasend(self, r: Reader):
        data = r.octets()
        if self.player:
            self.server.world.on_c2s(self.player, data)
        else:
            log.info('[%s] gamedata before enter world: %s', self.localsid, data.hex())

    def on_publicchat(self, r: Reader):
        channel, roleid, localsid = r.byte(), r.int(), r.int()
        msg = r.octets()
        if self.player:
            self.server.world.public_chat(self.player, channel, msg)

    # ---------- per-role client data ----------
    def on_getuiconfig(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        cfg = self.server.db.get_blob(self.roleid, 'ui_config')
        log.info('[%s] get ui config (%d bytes) -> entering world done', self.localsid, len(cfg))
        self.send_proto(P.encode(P.GETUICONFIG_RE, Writer().int(0).int(roleid).int(self.localsid).octets(cfg).bytes()))

    def on_setuiconfig(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        self.server.db.set_blob(self.roleid, 'ui_config', r.octets())
        self.send_proto(P.encode(P.SETUICONFIG_RE, Writer().int(0).int(roleid).int(self.localsid).bytes()))

    def on_gethelpstates(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        data = self.server.db.get_blob(self.roleid, 'help_states')
        self.send_proto(P.encode(P.GETHELPSTATES_RE, Writer().int(0).int(roleid).int(self.localsid).octets(data).bytes()))

    def on_sethelpstates(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        self.server.db.set_blob(self.roleid, 'help_states', r.octets())
        self.send_proto(P.encode(P.SETHELPSTATES_RE, Writer().int(0).int(roleid).int(self.localsid).bytes()))

    def on_getfriends(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        # roleid, u8 status, groups[], friends[], localsid
        self.send_proto(P.encode(P.GETFRIENDS_RE, Writer().int(roleid).byte(0).cu(0).cu(0).int(self.localsid).bytes()))

    def on_getsavedmsg(self, r: Reader):
        roleid, localsid = r.int(), r.int()
        self.send_proto(P.encode(P.GETSAVEDMSG_RE, Writer().byte(0).cu(0).int(roleid).int(self.localsid).bytes()))

    def on_acreport(self, r: Reader):
        pass                            # client anti-cheat module report: ignored

    def send_game(self, cmd_bytes: bytes):
        self.send(P.gamedatasend(cmd_bytes), 'GAMEDATA' if not self.server.verbose else f'S2C {cmd_bytes[:2][::-1].hex()}')
