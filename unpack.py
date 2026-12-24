"""Corda compresses serialized data with framed Snappy, sometimes nested. Unpack every layer before searching."""
import re, cramjam

MAGIC = b'\xff\x06\x00\x00sNaPpY'

def unframe(data, pos):
    out = b''
    while pos + 4 <= len(data):
        kind, size = data[pos], int.from_bytes(data[pos + 1:pos + 4], 'little')
        body = data[pos + 4:pos + 4 + size]
        if kind not in (0x00, 0x01, 0xff) or len(body) < size: break
        try:
            if kind == 0x00: out += bytes(cramjam.snappy.decompress_raw(body[4:]))
            elif kind == 0x01: out += body[4:]
        except Exception: break
        pos += 4 + size
    return out

def layers(data, depth=0):
    """The input plus the content of every compressed stream found inside it, recursively."""
    found = [data]
    if depth < 8:
        for m in re.finditer(re.escape(MAGIC), data):
            inner = unframe(data, m.start())
            if inner: found += layers(inner, depth + 1)
    return found
