# -*- coding: utf-8 -*-
"""Small self-contained QR code generator (byte mode, error correction M, versions 1-10) writing PNG."""
import struct
import zlib

# version: (ec codewords per block, [(number of blocks, data codewords per block), ...])
_EC_M = {
    1: (10, [(1, 16)]), 2: (16, [(1, 28)]), 3: (26, [(1, 44)]), 4: (18, [(2, 32)]), 5: (24, [(2, 43)]),
    6: (16, [(4, 27)]), 7: (18, [(4, 31)]), 8: (22, [(2, 38), (2, 39)]), 9: (22, [(3, 36), (2, 37)]),
    10: (26, [(4, 43), (1, 44)]),
}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
          9: [6, 26, 46], 10: [6, 28, 50]}

_EXP = [0] * 512
_LOG = [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i] = _x
    _LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _rs_generator(n):
    poly = [1]
    for i in range(n):
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            if c:
                nxt[j + 1] ^= _EXP[(_LOG[c] + i) % 255]
        poly = nxt
    return poly


def _rs_remainder(data, n):
    gen = _rs_generator(n)
    msg = list(data) + [0] * n
    for i in range(len(data)):
        coef = msg[i]
        if coef:
            for j in range(1, len(gen)):
                if gen[j]:
                    msg[i + j] ^= _EXP[(_LOG[gen[j]] + _LOG[coef]) % 255]
    return msg[len(data):]


def _capacity(version):
    ec, blocks = _EC_M[version]
    return sum(n * d for n, d in blocks)


def _encode(data_bytes):
    version = None
    for v in range(1, 11):
        header = 4 + (8 if v < 10 else 16)
        if header + 8 * len(data_bytes) <= 8 * _capacity(v):
            version = v
            break
    if version is None:
        raise ValueError("Text je pro QR kód příliš dlouhý")
    bits = "0100" + format(len(data_bytes), "08b" if version < 10 else "016b")
    bits += "".join(format(b, "08b") for b in data_bytes)
    total = 8 * _capacity(version)
    bits += "0" * min(4, total - len(bits))
    bits += "0" * (-len(bits) % 8)
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    pad_index = 0
    while len(words) < total // 8:
        words.append((0xEC, 0x11)[pad_index % 2])
        pad_index += 1
    ec_len, blocks = _EC_M[version]
    data_blocks, ec_blocks, pos = [], [], 0
    for count, size in blocks:
        for _ in range(count):
            chunk = words[pos:pos + size]
            pos += size
            data_blocks.append(chunk)
            ec_blocks.append(_rs_remainder(chunk, ec_len))
    out = []
    for i in range(max(len(b) for b in data_blocks)):
        for b in data_blocks:
            if i < len(b):
                out.append(b[i])
    for i in range(ec_len):
        for b in ec_blocks:
            out.append(b[i])
    return version, out


def _bch_digit(data):
    n = 0
    while data:
        n += 1
        data >>= 1
    return n


def _format_bits(mask):
    data = (0 << 3) | mask  # error correction M = 00
    d = data << 10
    while _bch_digit(d) - _bch_digit(0x537) >= 0:
        d ^= 0x537 << (_bch_digit(d) - _bch_digit(0x537))
    return ((data << 10) | d) ^ 0x5412


def _version_bits(version):
    d = version << 12
    while _bch_digit(d) - _bch_digit(0x1F25) >= 0:
        d ^= 0x1F25 << (_bch_digit(d) - _bch_digit(0x1F25))
    return (version << 12) | d


_MASKS = [
    lambda r, c: (r + c) % 2 == 0,
    lambda r, c: r % 2 == 0,
    lambda r, c: c % 3 == 0,
    lambda r, c: (r + c) % 3 == 0,
    lambda r, c: (r // 2 + c // 3) % 2 == 0,
    lambda r, c: (r * c) % 2 + (r * c) % 3 == 0,
    lambda r, c: ((r * c) % 2 + (r * c) % 3) % 2 == 0,
    lambda r, c: ((r * c) % 3 + (r + c) % 2) % 2 == 0,
]


def _build(version, codewords, mask):
    n = version * 4 + 17
    m = [[None] * n for _ in range(n)]

    def finder(r0, c0):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= r0 + r < n and 0 <= c0 + c < n:
                    m[r0 + r][c0 + c] = (0 <= r <= 6 and c in (0, 6)) or (0 <= c <= 6 and r in (0, 6)) or (2 <= r <= 4 and 2 <= c <= 4)

    finder(0, 0)
    finder(n - 7, 0)
    finder(0, n - 7)
    pos = _ALIGN[version]
    for r in pos:
        for c in pos:
            if m[r][c] is not None:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    m[r + dr][c + dc] = max(abs(dr), abs(dc)) != 1
    for i in range(8, n - 8):
        if m[i][6] is None:
            m[i][6] = i % 2 == 0
        if m[6][i] is None:
            m[6][i] = i % 2 == 0
    # format information
    bits = _format_bits(mask)
    for i in range(15):
        bit = ((bits >> i) & 1) == 1
        if i < 6:
            m[i][8] = bit
        elif i < 8:
            m[i + 1][8] = bit
        else:
            m[n - 15 + i][8] = bit
        if i < 8:
            m[8][n - i - 1] = bit
        elif i < 9:
            m[8][15 - i - 1 + 1] = bit
        else:
            m[8][15 - i - 1] = bit
    m[n - 8][8] = True
    if version >= 7:
        vb = _version_bits(version)
        for i in range(18):
            bit = ((vb >> i) & 1) == 1
            m[i // 3][i % 3 + n - 11] = bit
            m[i % 3 + n - 11][i // 3] = bit
    # data
    inc, row, bit_index, byte_index = -1, n - 1, 7, 0
    fn = _MASKS[mask]
    for col in range(n - 1, 0, -2):
        if col <= 6:
            col -= 1
        while True:
            for c in (0, 1):
                if m[row][col - c] is None:
                    dark = False
                    if byte_index < len(codewords):
                        dark = ((codewords[byte_index] >> bit_index) & 1) == 1
                    if fn(row, col - c):
                        dark = not dark
                    m[row][col - c] = dark
                    bit_index -= 1
                    if bit_index == -1:
                        byte_index += 1
                        bit_index = 7
            row += inc
            if row < 0 or n <= row:
                row -= inc
                inc = -inc
                break
    return m


def _penalty(m):
    n = len(m)
    score = 0
    for grid in (m, [list(r) for r in zip(*m)]):
        for row in grid:
            run, prev = 1, row[0]
            for v in row[1:]:
                if v == prev:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + run - 5
                    run, prev = 1, v
            if run >= 5:
                score += 3 + run - 5
            s = "".join("1" if v else "0" for v in row)
            score += 40 * (s.count("10111010000") + s.count("00001011101"))
    for r in range(n - 1):
        for c in range(n - 1):
            if m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1]:
                score += 3
    dark = sum(sum(1 for v in row if v) for row in m)
    score += 10 * (abs(dark * 100 // (n * n) - 50) // 5)
    return score


def make_matrix(text):
    version, words = _encode(text.encode("utf-8"))
    best = min((_build(version, words, mk) for mk in range(8)), key=_penalty)
    return best


def write_png(text, path, module=12, border=4):
    m = make_matrix(text)
    size = (len(m) + 2 * border) * module
    rows = bytearray()
    for y in range(size):
        r = y // module - border
        rows.append(0)
        line = bytearray(b"\xff" * ((size + 7) // 8))
        if 0 <= r < len(m):
            for c, v in enumerate(m[r]):
                if v:
                    for x in range((c + border) * module, (c + border + 1) * module):
                        line[x // 8] &= ~(0x80 >> (x % 8))
        rows += line

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 1, 0, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return path
