"""Scripted client mirroring elementclient.exe's handshake, for testing the server."""
import os, socket, sys, struct, hashlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from pwserver import protocols as P
from pwserver.octets import Writer, Reader, cu_decode, utf16, from_utf16
from pwserver.crypto import RC4, session_key, challenge_response


class MPPCDecoder:
    """Bit reader that understands literals and the offset-0 flush (enough for our server)."""
    def __init__(self):
        self.bits = ''

    def update(self, data):
        self.bits += ''.join(f'{b:08b}' for b in data)
        out = bytearray(); i = 0; b = self.bits
        while True:
            if b.startswith('0', i) and len(b) - i >= 8:
                out.append(int(b[i + 1:i + 8], 2)); i += 8
            elif b.startswith('10', i) and len(b) - i >= 9:
                out.append(int(b[i + 2:i + 9], 2) | 0x80); i += 9
            elif b.startswith('1111000000', i):
                i += 10; i += (-i) % 8
            else:
                break
        self.bits = b[i:]
        return bytes(out)


class Client:
    def __init__(self, host='127.0.0.1', port=29000):
        self.s = socket.create_connection((host, port), timeout=5)
        self.buf = bytearray()
        self.rc4_in = None; self.mppc = None; self.rc4_out = None

    def send(self, raw):
        self.s.sendall(self.rc4_out.update(raw) if self.rc4_out else raw)

    def recv(self):
        while True:
            r1 = cu_decode(self.buf, 0)
            if r1:
                r2 = cu_decode(self.buf, r1[1])
                if r2 and len(self.buf) >= r2[1] + r2[0]:
                    t, p, n = r1[0], r2[1], r2[0]
                    data = bytes(self.buf[p:p + n]); del self.buf[:p + n]
                    return t, Reader(data)
            d = self.s.recv(65536)
            if not d:
                raise EOFError
            if self.rc4_in:
                d = self.mppc.update(self.rc4_in.update(d))
            self.buf += d

    def login(self, user=b'tester', pw=b'secret'):
        t, r = self.recv(); assert t == P.CHALLENGE, t
        nonce = r.octets(); ver = r.int(); print('challenge version', hex(ver))
        resp = challenge_response(user, pw, nonce)
        self.send(P.encode(P.RESPONSE, Writer().octets(user).octets(resp).bytes()))
        t, r = self.recv(); assert t == P.KEYEXCHANGE, t
        ns = r.octets()
        self.rc4_out = RC4(session_key(user, resp, ns))
        nc = os.urandom(16)
        self.rc4_in = RC4(session_key(user, resp, nc)); self.mppc = MPPCDecoder()
        self.send(P.encode(P.KEYEXCHANGE, Writer().octets(nc).byte(0).bytes()))
        t, r = self.recv(); assert t == P.ONLINEANNOUNCE, t
        self.userid, self.localsid = r.int(), r.int()
        print('online: userid', self.userid, 'localsid', self.localsid)


if __name__ == '__main__':
    c = Client()
    c.login()
    c.send(P.encode(P.ROLELIST, Writer().int(c.userid).int(0).int(-1).bytes()))
    t, r = c.recv(); assert t == P.ROLELIST_RE
    res, handle, uid, lsid = r.int(), r.int(), r.int(), r.int()
    roles = [P.RoleInfo.unmarshal(r) for _ in range(r.cu())]
    print('roles:', [(x.roleid, from_utf16(x.name)) for x in roles])
    if not roles:
        ri = P.RoleInfo(name=utf16('Teste'), gender=0, race=0, occupation=0, custom_data=b'\x01\x02')
        w = Writer().int(c.userid).int(c.localsid); ri.marshal(w)
        c.send(P.encode(P.CREATEROLE, w.bytes()))
        t, r = c.recv(); assert t == P.CREATEROLE_RE
        res, roleid = r.int(), r.int(); r.int(); ri2 = P.RoleInfo.unmarshal(r)
        print('create result', res, 'roleid', roleid, from_utf16(ri2.name), ri2.posx, ri2.posz)
        roles = [ri2]
    c.send(P.encode(P.SELECTROLE, Writer().int(roles[0].roleid).bytes()))
    t, r = c.recv(); print('selectrole_re', t, r.int())
    c.send(P.encode(P.ENTERWORLD, Writer().int(roles[0].roleid).int(0).int(c.localsid).bytes()))
    t, r = c.recv(); d = r.octets(); print('gamedata', t, d[:2][::-1].hex(), len(d) - 2, d.hex())
    print('OK')
