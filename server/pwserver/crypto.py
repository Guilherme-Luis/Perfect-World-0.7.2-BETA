"""GNET security layer used by the 2005 Perfect World client.

* Client -> Server : ARCFour (RC4)
* Server -> Client : MPPC compression, then ARCFour
* Keys             : HMAC_MD5(key=identity, msg=response || nonce)
"""
import hashlib
import hmac


def hmac_md5(key: bytes, msg: bytes) -> bytes:
    return hmac.new(key, msg, hashlib.md5).digest()


def challenge_response(username: bytes, password: bytes, nonce: bytes) -> bytes:
    """What the client sends in Response.response."""
    return hmac_md5(hashlib.md5(username + password).digest(), nonce)


def session_key(identity: bytes, response: bytes, nonce: bytes) -> bytes:
    return hmac_md5(identity, response + nonce)


class RC4:
    def __init__(self, key: bytes):
        s = list(range(256))
        j = 0
        for i in range(256):
            j = (j + s[i] + key[i % len(key)]) & 0xff
            s[i], s[j] = s[j], s[i]
        self.s = s
        self.i = 0
        self.j = 0

    def update(self, data: bytes) -> bytes:
        s, i, j = self.s, self.i, self.j
        out = bytearray(len(data))
        for k, b in enumerate(data):
            i = (i + 1) & 0xff
            j = (j + s[i]) & 0xff
            s[i], s[j] = s[j], s[i]
            out[k] = b ^ s[(s[i] + s[j]) & 0xff]
        self.i, self.j = i, j
        return bytes(out)


class MPPCCompressor:
    """Minimal MPPC encoder producing only literals plus the end-of-block flush.

    Literal  < 0x80 :  0 + 7 bits
    Literal >= 0x80 : 10 + 7 bits
    Flush           : 1111 + 000000 (copy offset 0) then pad to byte boundary
    A literals-only stream never references history, so it is always valid for the
    client's 8 KiB history decompressor.
    """

    HIST = 0x2000  # client history size; it only rewinds when a flush lands exactly on it

    def __init__(self):
        self.bits = 0
        self.nbits = 0
        self.hist = 0

    def _put(self, value, n, out):
        self.bits = (self.bits << n) | (value & ((1 << n) - 1))
        self.nbits += n
        while self.nbits >= 8:
            self.nbits -= 8
            out.append((self.bits >> self.nbits) & 0xff)
        self.bits &= (1 << self.nbits) - 1

    def update(self, data: bytes) -> bytes:
        out = bytearray()
        for b in data:
            if b < 0x80:
                self._put(b, 8, out)
            else:
                self._put(0b10 << 7 | (b & 0x7f), 9, out)
            self.hist += 1
            if self.hist == self.HIST:
                self._flush(out)
                self.hist = 0
        self._flush(out)
        return bytes(out)

    def _flush(self, out):
        # offset-0 marker then align to byte
        self._put(0b1111, 4, out)
        self._put(0, 6, out)
        if self.nbits:
            self._put(0, 8 - self.nbits, out)


class Security:
    """Base: no-op."""

    def update(self, data: bytes) -> bytes:
        return data


class ARCFourSecurity(Security):
    def __init__(self, key):
        self.rc4 = RC4(key)

    def update(self, data):
        return self.rc4.update(data)


class CompressARCFourSecurity(Security):
    def __init__(self, key):
        self.rc4 = RC4(key)
        self.mppc = MPPCCompressor()

    def update(self, data):
        return self.rc4.update(self.mppc.update(data))
