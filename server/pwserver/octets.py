"""GNET marshalling (big-endian, CompactUINT lengths) and little-endian game structs."""
import struct


class MarshalError(Exception):
    pass


def cu_encode(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    if n < 0x4000:
        return struct.pack('>H', n | 0x8000)
    if n < 0x20000000:
        return struct.pack('>I', n | 0xC0000000)
    return b'\xe0' + struct.pack('>I', n)


def cu_decode(buf, pos=0):
    """Returns (value, newpos) or None if incomplete."""
    if pos >= len(buf):
        return None
    b = buf[pos]
    t = b & 0xE0
    if t == 0xE0:
        if pos + 5 > len(buf):
            return None
        return struct.unpack_from('>I', buf, pos + 1)[0], pos + 5
    if t == 0xC0:
        if pos + 4 > len(buf):
            return None
        return struct.unpack_from('>I', buf, pos)[0] & 0x3FFFFFFF, pos + 4
    if t in (0x80, 0xA0):
        if pos + 2 > len(buf):
            return None
        return struct.unpack_from('>H', buf, pos)[0] & 0x7FFF, pos + 2
    return b, pos + 1


class Writer:
    """GNET OctetsStream writer (network byte order)."""

    def __init__(self):
        self.buf = bytearray()

    def byte(self, v):
        self.buf.append(v & 0xff); return self

    def short(self, v):
        self.buf += struct.pack('>H', v & 0xffff); return self

    def int(self, v):
        self.buf += struct.pack('>i', v if v < 0x80000000 else v - 0x100000000); return self

    def uint(self, v):
        self.buf += struct.pack('>I', v & 0xffffffff); return self

    def float(self, v):
        self.buf += struct.pack('>f', v); return self

    def cu(self, v):
        self.buf += cu_encode(v); return self

    def octets(self, data: bytes):
        self.buf += cu_encode(len(data)) + bytes(data); return self

    def raw(self, data: bytes):
        self.buf += data; return self

    def bytes(self):
        return bytes(self.buf)


class Reader:
    def __init__(self, data: bytes):
        self.d = data
        self.p = 0

    def _need(self, n):
        if self.p + n > len(self.d):
            raise MarshalError(f'need {n} bytes at {self.p}/{len(self.d)}')

    def byte(self):
        self._need(1); v = self.d[self.p]; self.p += 1; return v

    def short(self):
        self._need(2); v = struct.unpack_from('>H', self.d, self.p)[0]; self.p += 2; return v

    def int(self):
        self._need(4); v = struct.unpack_from('>i', self.d, self.p)[0]; self.p += 4; return v

    def uint(self):
        self._need(4); v = struct.unpack_from('>I', self.d, self.p)[0]; self.p += 4; return v

    def float(self):
        self._need(4); v = struct.unpack_from('>f', self.d, self.p)[0]; self.p += 4; return v

    def cu(self):
        r = cu_decode(self.d, self.p)
        if r is None:
            raise MarshalError('bad compact uint')
        v, self.p = r
        return v

    def octets(self):
        n = self.cu(); self._need(n)
        v = self.d[self.p:self.p + n]; self.p += n
        return bytes(v)

    def rest(self):
        v = self.d[self.p:]; self.p = len(self.d); return bytes(v)

    def eof(self):
        return self.p >= len(self.d)


class LE:
    """Little-endian struct builder for game (S2C) commands."""

    def __init__(self):
        self.buf = bytearray()

    def u8(self, v):
        self.buf += struct.pack('<B', v & 0xff); return self

    def u16(self, v):
        self.buf += struct.pack('<H', v & 0xffff); return self

    def i16(self, v):
        self.buf += struct.pack('<h', v); return self

    def i32(self, v):
        self.buf += struct.pack('<i', v); return self

    def u32(self, v):
        self.buf += struct.pack('<I', v & 0xffffffff); return self

    def f32(self, v):
        self.buf += struct.pack('<f', v); return self

    def raw(self, b):
        self.buf += b; return self

    def bytes(self):
        return bytes(self.buf)


def utf16(s: str) -> bytes:
    return s.encode('utf-16-le')


def from_utf16(b: bytes) -> str:
    return b.decode('utf-16-le', 'replace').rstrip('\0')
