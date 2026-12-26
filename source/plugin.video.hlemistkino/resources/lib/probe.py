# -*- coding: utf-8 -*-
"""Read audio/subtitle languages from the first bytes of an MKV or MP4 file (no external tools)."""
import struct
import urllib.parse
import urllib.request

HEAD_BYTES = 786432  # ~0.75 MB
LANGS = {"ces": "CZ", "cze": "CZ", "cs": "CZ", "slk": "SK", "slo": "SK", "sk": "SK", "eng": "EN", "en": "EN",
         "deu": "DE", "ger": "DE", "de": "DE", "rus": "RU", "ru": "RU", "pol": "PL", "pl": "PL", "hun": "HU",
         "hu": "HU", "fra": "FR", "fre": "FR", "fr": "FR", "spa": "ES", "es": "ES", "ita": "IT", "it": "IT",
         "ukr": "UK", "uk": "UK", "und": "?", "": "?"}


def split_kodi_url(url):
    """'https://host/f.mkv|Cookie=a%3Db' -> (url, {'Cookie': 'a=b'}); Kodi's pipe suffix is not part of the URL."""
    if "|" not in url:
        return url, {}
    base, _, tail = url.partition("|")
    headers = {}
    for k, v in urllib.parse.parse_qsl(tail, keep_blank_values=True):
        headers[k] = v
    return base, headers


def fetch_head(url, n=HEAD_BYTES, timeout=20):
    url, extra = split_kodi_url(url)
    if not url.lower().startswith(("http://", "https://")):
        raise RuntimeError("Tento typ odkazu nejde ověřit.")
    hdrs = {"User-Agent": "HlemistKino/0.4.4.52 Kodi", "Range": "bytes=0-%d" % (n - 1)}
    hdrs.update(extra)
    req = urllib.request.Request(url, headers=hdrs)
    buf = b""
    with urllib.request.urlopen(req, timeout=timeout) as r:
        while len(buf) < n:
            chunk = r.read(min(65536, n - len(buf)))
            if not chunk:
                break
            buf += chunk
    return buf


def _mp4_metadata(url, head):
    # The mdat size points to the next top-level box, even outside our buffer.
    offset = None
    for typ, start, end, truncated in _boxes(head, 0, len(head)):
        if truncated:
            if typ == b"moov":
                offset = 0
            elif typ == b"mdat":
                offset = end
            break
    limit = 4 * 1024 * 1024
    base, headers = split_kodi_url(url)
    headers.update({"User-Agent": "HlemistKino/0.4.9.9 Kodi", "Accept-Encoding": "identity",
                    "Range": "bytes=-%d" % limit if offset is None else
                             "bytes=%d-%d" % (offset, offset + limit - 1)})
    with urllib.request.urlopen(urllib.request.Request(base, headers=headers), timeout=12) as resp:
        if resp.getcode() != 206:
            raise RuntimeError("Server nepodporuje čtení části MP4.")
        data = resp.read(limit)
    if offset is not None:
        return parse_mp4(data)
    # A suffix range can start inside a video frame.
    at = data.rfind(b"moov")
    for _ in range(32):
        if at < 4:
            break
        candidate = data[at-4:]
        size = int.from_bytes(candidate[:4], "big")
        if 8 <= size <= len(candidate) and b"trak" in candidate[:size]:
            result = parse_mp4(candidate[:size])
            if result and (result["audio"] or result["width"]):
                return result
        at = data.rfind(b"moov", 0, at)
    return None


def _lang(code):
    code = (code or "").strip().lower().split("-")[0]
    return LANGS.get(code, code.upper() or "?")


# ---------------- Matroska ----------------
def _vint(data, pos, keep_marker):
    if pos >= len(data):
        raise ValueError("eof")
    b = data[pos]
    length = 1
    mask = 0x80
    while length <= 8 and not (b & mask):
        length += 1
        mask >>= 1
    if length > 8 or pos + length > len(data):
        raise ValueError("bad vint")
    value = b if keep_marker else (b & (mask - 1))
    for i in range(1, length):
        value = (value << 8) | data[pos + i]
    unknown = (not keep_marker) and value == (1 << (7 * length)) - 1
    return value, length, unknown


def _children(data, start, end):
    pos = start
    while pos < end:
        try:
            eid, l1, _ = _vint(data, pos, True)
            size, l2, unknown = _vint(data, pos + l1, False)
        except ValueError:
            return
        body = pos + l1 + l2
        stop = end if unknown else min(body + size, end)
        yield eid, body, stop, (not unknown and body + size > end)
        if unknown or body + size > end:
            return
        pos = body + size


def _uint(data, a, b):
    return int.from_bytes(data[a:b], "big")


def _text(data, a, b):
    return data[a:b].split(b"\x00")[0].decode("utf-8", "ignore")


def parse_mkv(data):
    audio, subs = [], []
    video_width = video_height = 0
    for eid, a, b, _ in _children(data, 0, len(data)):
        if eid != 0x18538067:  # Segment
            continue
        for sid, sa, sb, _ in _children(data, a, b):
            if sid != 0x1654AE6B:  # Tracks
                continue
            for tid, ta, tb, _ in _children(data, sa, sb):
                if tid != 0xAE:  # TrackEntry
                    continue
                kind, lang, bcp, codec, name, ch = 0, "eng", "", "", "", 0
                width = height = 0
                for fid, fa, fb, _ in _children(data, ta, tb):
                    if fid == 0x83:
                        kind = _uint(data, fa, fb)
                    elif fid == 0x22B59C:
                        lang = _text(data, fa, fb)
                    elif fid == 0x22B59D:
                        bcp = _text(data, fa, fb)
                    elif fid == 0x86:
                        codec = _text(data, fa, fb)
                    elif fid == 0x536E:
                        name = _text(data, fa, fb)
                    elif fid == 0xE0:
                        for vid, va, vb, _ in _children(data, fa, fb):
                            if vid == 0xB0:
                                width = _uint(data, va, vb)
                            elif vid == 0xBA:
                                height = _uint(data, va, vb)
                    elif fid == 0xE1:
                        for aid, aa, ab, _ in _children(data, fa, fb):
                            if aid == 0x9F:
                                ch = _uint(data, aa, ab)
                entry = {"lang": _lang(bcp or lang), "codec": codec.replace("A_", "").replace("S_TEXT/", "").replace("S_", ""), "name": name, "ch": ch}
                if kind == 1:
                    video_width, video_height = width, height
                elif kind == 2:
                    audio.append(entry)
                elif kind == 17:
                    subs.append(entry)
            return {"audio": audio, "subs": subs, "container": "mkv",
                    "width": video_width, "height": video_height}
    return None


# ---------------- MP4 ----------------
def _boxes(data, start, end):
    pos = start
    while pos + 8 <= end:
        size, typ = struct.unpack(">I4s", data[pos:pos + 8])
        hdr = 8
        if size == 1 and pos + 16 <= end:
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        if size < hdr:
            return
        yield typ, pos + hdr, pos + size, pos + size > end
        pos += size


def parse_mp4(data):
    for typ, a, b, truncated in _boxes(data, 0, len(data)):
        if typ != b"moov":
            continue
        if truncated:
            return None
        audio, subs = [], []
        video_width = video_height = 0
        for t1, a1, b1, _ in _boxes(data, a, b):
            if t1 != b"trak":
                continue
            lang, handler = "und", ""
            width = height = 0
            for t2, a2, b2, _ in _boxes(data, a1, b1):
                if t2 != b"mdia":
                    continue
                for t3, a3, b3, _ in _boxes(data, a2, b2):
                    if b3 > b2 or b3 > len(data):
                        return None
                    if t3 == b"mdhd" and b3 - a3 >= 22:
                        off = a3 + (32 if data[a3] == 1 else 20)
                        if off + 2 > b3:
                            return None
                        code = struct.unpack(">H", data[off:off + 2])[0]
                        lang = "".join(chr(((code >> s) & 0x1F) + 0x60) for s in (10, 5, 0))
                    elif t3 == b"hdlr":
                        handler = data[a3 + 8:a3 + 12].decode("ascii", "ignore")
                # tkhd dimensions are 16.16 fixed-point values at the end of the box.
                for t2, a2, b2, _ in _boxes(data, a1, b1):
                    if t2 == b"tkhd" and b2 - a2 >= 8:
                        width = struct.unpack(">I", data[b2 - 8:b2 - 4])[0] >> 16
                        height = struct.unpack(">I", data[b2 - 4:b2])[0] >> 16
            entry = {"lang": _lang(lang), "codec": "", "name": "", "ch": 0}
            if handler == "vide" and width and height:
                video_width, video_height = width, height
            elif handler == "soun":
                audio.append(entry)
            elif handler in ("sbtl", "subt", "text"):
                subs.append(entry)
        return {"audio": audio, "subs": subs, "container": "mp4",
                "width": locals().get("video_width", 0), "height": locals().get("video_height", 0)}
    return None


def probe(url):
    """Return {'audio': [...], 'subs': [...]} or raise RuntimeError with a Czech explanation."""
    data = fetch_head(url)
    if len(data) < 64:
        raise RuntimeError("Server vrátil příliš málo dat (možná chybí kredit nebo přihlášení).")
    result = None
    if data[:4] == b"\x1a\x45\xdf\xa3":
        result = parse_mkv(data)
    elif data[4:8] in (b"ftyp", b"moov", b"mdat", b"free", b"wide"):
        result = parse_mp4(data)
        if result is None:
            result = _mp4_metadata(url, data)
    else:
        raise RuntimeError("Formát souboru (např. AVI) tato verze nečte.")
    if result is None:
        raise RuntimeError("V načtené části souboru se nepodařilo najít úplné informace o stopách.")
    return result


def summarize(result):
    def fmt(items):
        return ", ".join(sorted({i["lang"] for i in items})) or "žádné"
    return fmt(result["audio"]), fmt(result["subs"])
