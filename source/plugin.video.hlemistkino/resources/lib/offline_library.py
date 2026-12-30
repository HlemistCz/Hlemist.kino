"""Private offline metadata, poster copies and explicit playback tickets.

No network, provider sources, credentials or original poster paths are stored.
"""
import contextlib
import hashlib
import json
import math
import os
import re
import stat
import struct
import tempfile
import time
import uuid
import zlib
from .offline_store import OfflineError

MAX_POSTER = 3 * 1024 * 1024
MAX_INDEX = 16 * 1024 * 1024
MAX_SECONDS = 14 * 86400
TICKET_TTL = 120
ID_RE = re.compile(r"[0-9a-f]{32}\Z")
POSTER_RE = re.compile(r"[0-9a-f]{32}-[0-9a-f]{32}\.(jpg|png)\Z")
URL_RE = re.compile(r"[a-z][a-z0-9+.-]*://", re.I)


def _err(message="Soukromou offline knihovnu nelze bezpečně načíst nebo uložit."):
    return OfflineError(message)


def _id(value):
    if not isinstance(value, str) or not ID_RE.fullmatch(value):
        raise _err("Neplatné ID offline videa.")
    return value


def _profile(value):
    if value != "main":
        _id(value)
    return value


def _text(value, limit, multiline=False):
    if not isinstance(value, str):
        raise _err("Neplatná metadata offline videa.")
    value = value.strip()
    if (len(value) > limit or URL_RE.search(value) or
            any(not c.isprintable() and not (multiline and c == "\n") for c in value)):
        raise _err("Metadata obsahují nepovolený text nebo odkaz.")
    return value.replace("[", "(").replace("]", ")")


def _year(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or (value and not re.fullmatch(r"[12][0-9]{3}", value)):
        raise _err("Rok musí mít čtyři číslice, nebo být prázdný.")
    return value


def _times(pos, total):
    if type(pos) not in (int, float) or type(total) not in (int, float):
        raise ValueError()
    try:
        pos, total = float(pos), float(total)
    except OverflowError:
        raise ValueError() from None
    if not math.isfinite(pos) or not math.isfinite(total) or not 0 <= pos <= total <= MAX_SECONDS:
        raise ValueError()
    return pos, total


def _plain_path(value):
    """Ordinary canonical local path, not a URL, traversal or symlink."""
    value = os.fspath(value)
    if (not isinstance(value, str) or not value or "\x00" in value or "://" in value
            or value.startswith(("//", "\\\\")) or not os.path.isabs(value)
            or os.path.normpath(value) != value or os.path.realpath(value) != value):
        raise ValueError()
    return value


def _regular_read(path, limit):
    path = _plain_path(path)
    first = os.stat(path, follow_symlinks=False)
    if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1 or not 0 <= first.st_size <= limit:
        raise ValueError()
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        initial = os.fstat(stream.fileno())
        if ((first.st_dev, first.st_ino, first.st_size) != (initial.st_dev, initial.st_ino, initial.st_size)
                or not stat.S_ISREG(initial.st_mode) or initial.st_nlink != 1):
            raise ValueError()
        data = stream.read(limit + 1)
        last = os.fstat(stream.fileno())
        if (len(data) != initial.st_size or len(data) > limit or
                (last.st_size, last.st_mtime_ns) != (initial.st_size, initial.st_mtime_ns)):
            raise ValueError()
        return data


def _dimensions(width, height):
    if not 1 <= width <= 8192 or not 1 <= height <= 8192 or width * height > 12000000:
        raise ValueError()


def _png(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError()
    at, header, compressed, out, palette, ended = 8, None, [], [data[:8]], False, False
    while at < len(data):
        if at + 12 > len(data):
            raise ValueError()
        n = struct.unpack_from(">I", data, at)[0]
        end = at + 12 + n
        if end > len(data):
            raise ValueError()
        tag = data[at+4:at+8]
        payload = data[at+8:at+8+n]
        if zlib.crc32(tag + payload) & 0xffffffff != struct.unpack_from(">I", data, at+8+n)[0]:
            raise ValueError()
        if header is None:
            if tag != b"IHDR" or n != 13:
                raise ValueError()
            w,h,depth,color,comp,filt,interlace = struct.unpack(">IIBBBBB", payload)
            _dimensions(w,h)
            modes = {0:(1,(1,2,4,8,16)),2:(3,(8,16)),3:(1,(1,2,4,8)),4:(2,(8,16)),6:(4,(8,16))}
            if color not in modes or depth not in modes[color][1] or comp or filt or interlace not in (0,1):
                raise ValueError()
            header = (w,h,depth,color,modes[color][0],interlace)
            out.append(data[at:end])
        elif tag == b"IHDR":
            raise ValueError()
        elif tag == b"PLTE":
            if palette or compressed or not n or n % 3 or n > 768:
                raise ValueError()
            palette = True
            out.append(data[at:end])
        elif tag == b"IDAT":
            compressed.append(payload)
            out.append(data[at:end])
        elif tag == b"IEND":
            if n or end != len(data):
                raise ValueError()
            ended = True
            out.append(data[at:end])
        elif tag == b"tRNS":
            if compressed:
                raise ValueError()
            out.append(data[at:end])
        elif not (tag[0] & 32):
            raise ValueError()
        # Omit ancillary EXIF/text/embedded profiles.
        at = end
    if not ended or not compressed or (header[3] == 3 and not palette):
        raise ValueError()
    w,h,depth,color,channels,interlace = header
    passes = [(w,h)] if not interlace else [
        ((w-x+dx-1)//dx if w>x else 0,(h-y+dy-1)//dy if h>y else 0)
        for x,y,dx,dy in ((0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),(0,2,2,4),(1,0,2,2),(0,1,1,2))]
    rows = [(1 + (pw*channels*depth+7)//8, ph) for pw,ph in passes if pw and ph]
    expected = sum(length*count for length,count in rows)
    if not 0 < expected <= 48 * 1024 * 1024:
        raise ValueError()
    decoder = zlib.decompressobj()
    raw = decoder.decompress(b"".join(compressed), expected+1)
    if len(raw) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError()
    at = 0
    for length,count in rows:
        for _ in range(count):
            if raw[at] > 4:
                raise ValueError()
            at += length
    return b"".join(out)


def _jpeg(data):
    if not data.startswith(b"\xff\xd8"):
        raise ValueError()
    at, frame, scan, tables = 2, False, False, set()
    out = [data[:2]]
    while at < len(data):
        start = at
        if data[at] != 255:
            raise ValueError()
        while at < len(data) and data[at] == 255:
            at += 1
        if at >= len(data):
            raise ValueError()
        marker = data[at]; at += 1
        if marker == 0xd9:
            if not frame or not scan or not {0xdb,0xc4} <= tables or at != len(data):
                raise ValueError()
            out.append(data[start:at])
            return b"".join(out)
        if marker in (0, 0xd8) or 0xd0 <= marker <= 0xd7 or at+2 > len(data):
            raise ValueError()
        n = struct.unpack_from(">H", data, at)[0]
        end = at+n
        if n < 2 or end > len(data):
            raise ValueError()
        payload = data[at+2:end]
        if marker in (0xc0,0xc1,0xc2):
            if frame or len(payload) < 6:
                raise ValueError()
            precision,h,w,components = struct.unpack_from(">BHHB",payload)
            _dimensions(w,h)
            if precision not in (8,12) or not 1 <= components <= 4 or len(payload) != 6+3*components:
                raise ValueError()
            frame = True
        elif marker in (0xdb,0xc4):
            if not payload:
                raise ValueError()
            tables.add(marker)
        elif marker == 0xda:
            if not frame or len(payload) < 6:
                raise ValueError()
            scan = True
        # Keep image coding data, JFIF and Adobe color-transform markers only.
        if not (0xe0 <= marker <= 0xef or marker == 0xfe) or (marker == 0xe0 and payload.startswith(b"JFIF\0")) or (marker == 0xee and payload.startswith(b"Adobe")):
            out.append(data[start:end])
        at = end
        if marker == 0xda:
            start = at
            while True:
                j = data.find(b"\xff", at)
                if j < 0 or j+1 >= len(data):
                    raise ValueError()
                if data[j+1] == 0 or 0xd0 <= data[j+1] <= 0xd7:
                    at = j+2; continue
                if j == start:
                    raise ValueError()
                out.append(data[start:j]); at=j; break
    raise ValueError()


def _poster_bytes(path):
    try:
        source = _plain_path(path)
        data = _regular_read(source, MAX_POSTER)
        suffix = os.path.splitext(source)[1].lower()
        if suffix == ".png":
            return _png(data), ".png"
        if suffix in (".jpeg", ".jpg"):
            return _jpeg(data), ".jpg"
    except (OSError, ValueError, TypeError, struct.error, zlib.error, OverflowError):
        pass
    raise _err("Plakát musí být místní platný JPEG nebo PNG do 3 MiB.")


def _empty():
    return {"title":"", "year":"", "plot":"", "poster":"", "poster_hash":"", "pos":0.0, "total":0.0}


class OfflineLibrary:
    def __init__(self, path, store, profile_id=None, clock=time.time):
        self.store, self.clock = store, clock
        try:
            self.path = _plain_path(os.path.abspath(os.fspath(path)))
            self.root = os.path.dirname(self.path)
            if os.path.dirname(os.path.abspath(store.manifest_path)) != self.root:
                raise ValueError()
            st = os.stat(self.root, follow_symlinks=False)
            if not stat.S_ISDIR(st.st_mode):
                raise ValueError()
            self.root_id = (st.st_dev, st.st_ino)
            basename = os.path.basename(self.root)
            self.profile_id = _profile(profile_id if profile_id is not None else (basename if ID_RE.fullmatch(basename) else "main"))
        except (OSError, ValueError, TypeError, AttributeError):
            raise _err() from None
        self.posters = os.path.join(self.root, "offline-posters")

    def _root_check(self):
        try:
            _plain_path(self.root)
            st = os.stat(self.root, follow_symlinks=False)
            if not stat.S_ISDIR(st.st_mode) or (st.st_dev,st.st_ino) != self.root_id:
                raise ValueError()
        except (OSError, ValueError, TypeError):
            raise _err() from None

    def _entry(self, identity, available=False):
        _id(identity)
        row = self.store.get(identity)
        if not isinstance(row, dict) or row.get("id") != identity or (available and not row.get("available")):
            raise _err("Offline video v tomto profilu není dostupné.")
        return row

    def _poster_name(self, identity, name):
        return (isinstance(name, str) and POSTER_RE.fullmatch(name) is not None
                and name.startswith(identity + "-"))

    def _validate(self, data):
        if (not isinstance(data, dict) or set(data) != {"version","rows","ticket"}
                or type(data["version"]) is not int or data["version"] != 1 or not isinstance(data["rows"],dict)):
            raise ValueError()
        for identity,row in data["rows"].items():
            _id(identity)
            if not isinstance(row,dict) or set(row) != set(_empty()):
                raise ValueError()
            if (_text(row["title"],250) != row["title"] or _text(row["plot"],4000,True) != row["plot"]
                    or _year(row["year"]) != row["year"]):
                raise ValueError()
            _times(row["pos"],row["total"])
            if row["poster"]:
                if not self._poster_name(identity,row["poster"]) or not isinstance(row["poster_hash"],str) or not re.fullmatch(r"[0-9a-f]{64}",row["poster_hash"]):
                    raise ValueError()
            elif row["poster"] != "" or row["poster_hash"] != "":
                raise ValueError()
        ticket=data["ticket"]
        if ticket is not None:
            if (not isinstance(ticket, dict) or set(ticket) != {"id","profile","issued","offset","resume"}
                    or ticket["profile"] != self.profile_id or type(ticket["resume"]) is not bool):
                raise ValueError()
            _id(ticket["id"])
            if type(ticket["issued"]) not in (int,float) or not math.isfinite(ticket["issued"]) or ticket["issued"] < 0:
                raise ValueError()
            _times(ticket["offset"], MAX_SECONDS)
            if not ticket["resume"] and ticket["offset"] != 0:
                raise ValueError()

    def _read(self):
        self._root_check()
        try:
            if not os.path.lexists(self.path):
                return {"version":1,"rows":{},"ticket":None}
            data=json.loads(_regular_read(self.path,MAX_INDEX).decode("utf-8"))
            self._validate(data)
            return data
        except (OSError, ValueError, TypeError, KeyError, OfflineError, OverflowError):
            raise _err("Evidence metadat offline knihovny je poškozená; žádná data nebyla změněna.") from None

    @contextlib.contextmanager
    def _lock(self):
        self._root_check()
        path=self.path+".lock"
        try:
            if os.path.lexists(path):
                _plain_path(path)
                st=os.stat(path,follow_symlinks=False)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
                    raise ValueError()
            fd=os.open(path,os.O_RDWR|os.O_CREAT|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0),0o600)
        except (OSError,ValueError,TypeError):
            raise _err() from None
        try:
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
                raise _err()
            try:
                if os.name=="nt":
                    import msvcrt
                    if not st.st_size:
                        os.write(fd,b"\x00")
                    os.lseek(fd,0,os.SEEK_SET)
                    msvcrt.locking(fd,msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError:
                raise _err("Probíhá jiná offline operace. Zkuste to později.") from None
            self._root_check()
            yield
        finally:
            os.close(fd)

    def _write(self,data):
        tmp=None
        try:
            self._validate(data)
            raw=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8")
            if len(raw)>MAX_INDEX:
                raise ValueError()
            self._root_check()
            fd,tmp=tempfile.mkstemp(prefix=".offline-library-",suffix=".tmp",dir=self.root)
            with os.fdopen(fd,"wb") as f:
                f.write(raw); f.flush(); os.fsync(f.fileno())
            self._root_check()
            if os.path.lexists(self.path):
                st=os.stat(self.path,follow_symlinks=False)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
                    raise ValueError()
            os.replace(tmp,self.path)
        except (OSError,ValueError,TypeError,KeyError,OverflowError):
            raise _err() from None
        finally:
            if tmp and os.path.lexists(tmp):
                try:
                    self._root_check(); os.unlink(tmp)
                except (OSError,OfflineError):
                    pass

    def _poster_dir(self,create=False):
        self._root_check()
        if create:
            try: os.mkdir(self.posters,0o700)
            except FileExistsError: pass
        _plain_path(self.posters)
        st=os.stat(self.posters,follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode):
            raise ValueError()
        return self.posters

    def _new_poster(self,identity,source):
        image,suffix=_poster_bytes(source)
        target=None
        created=False
        try:
            directory=self._poster_dir(True)
            name=identity+"-"+uuid.uuid4().hex+suffix
            target=os.path.join(directory,name)
            fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0),0o600)
            created=True
            with os.fdopen(fd,"wb") as f:
                f.write(image); f.flush(); os.fsync(f.fileno())
            self._poster_dir()
            return name,hashlib.sha256(image).hexdigest()
        except (OSError,ValueError,TypeError):
            if created and target:
                self._unlink_poster(identity,os.path.basename(target))
            raise _err("Plakát nelze bezpečně uložit.") from None

    def _unlink_poster(self,identity,name):
        if not self._poster_name(identity,name):
            return
        try:
            target=os.path.join(self._poster_dir(),name)
            _plain_path(target)
            st=os.stat(target,follow_symlinks=False)
            if stat.S_ISREG(st.st_mode) and st.st_nlink==1:
                os.unlink(target)
        except (OSError,ValueError,OfflineError):
            pass

    def _poster_path(self,identity,row):
        if not self._poster_name(identity,row["poster"]):
            return ""
        try:
            path=os.path.join(self._poster_dir(),row["poster"])
            if hashlib.sha256(_regular_read(path,MAX_POSTER)).hexdigest()==row["poster_hash"]:
                return path
        except (OSError,ValueError,TypeError,OfflineError):
            pass
        return ""

    def metadata(self,id):
        item=self._entry(id)
        row=self._read()["rows"].get(id,_empty())
        return {"title":row["title"] or item["title"],"year":row["year"],"plot":row["plot"],
                "poster":self._poster_path(id,row)}

    def set_metadata(self,id,title=None,year=None,plot=None,poster_path=None):
        self._entry(id)
        with self._lock():
            data=self._read(); row=data["rows"].setdefault(id,_empty()); old=row["poster"]
            if title is not None: row["title"]=_text(title,250)
            if year is not None: row["year"]=_year(year)
            if plot is not None: row["plot"]=_text(plot,4000,True)
            new=""
            if poster_path is not None:
                if poster_path:
                    new,digest=self._new_poster(id,poster_path)
                    row["poster"],row["poster_hash"]=new,digest
                else:
                    row["poster"],row["poster_hash"]="",""
            try:
                self._entry(id)
                self._write(data)
            except Exception:
                if new: self._unlink_poster(id,new)
                raise
            if poster_path is not None and old and old!=row["poster"]:
                self._unlink_poster(id,old)
        return self.metadata(id)

    def position(self,id):
        self._entry(id)
        row=self._read()["rows"].get(id,_empty())
        return _times(row["pos"],row["total"])

    def save_position(self,id,pos,total):
        self._entry(id)
        try: pos,total=_times(pos,total)
        except ValueError: raise _err("Neplatná pozice přehrávání.") from None
        if total<=0: return False
        with self._lock():
            data=self._read(); self._entry(id)
            row=data["rows"].setdefault(id,_empty())
            row["pos"],row["total"]=pos,total
            self._write(data)
        return True

    def _finished_path(self,id):
        self._root_check()
        return os.path.join(self.root, ".finished-" + _profile(self.profile_id) + "-" + _id(id))

    def finished(self,id):
        return os.path.isfile(self._finished_path(id))

    def clear(self,id,completed=False):
        self._entry(id)
        with self._lock():
            data=self._read(); row=data["rows"].get(id)
            if completed:
                self._entry(id)
                try:
                    with open(self._finished_path(id),"xb"):
                        pass
                except FileExistsError:
                    pass
            if row:
                row["pos"],row["total"]=0.0,0.0
                self._write(data)

    def remove(self,id):
        _id(id)
        with self._lock():
            data=self._read(); row=data["rows"].pop(id,None)
            if data["ticket"] and data["ticket"]["id"]==id:
                data["ticket"]=None
            elif not row:
                return False
            self._write(data)
            try:
                os.unlink(self._finished_path(id))
            except FileNotFoundError:
                pass
            if row: self._unlink_poster(id,row["poster"])
            return bool(row)

    def request_play(self,id,profile_id,resume=False):
        if _profile(profile_id)!=self.profile_id or type(resume) is not bool:
            raise _err("Nesprávný offline profil.")
        self._entry(id,True)
        with self._lock():
            data=self._read(); self._entry(id,True)
            row=data["rows"].get(id,_empty())
            pos,total=_times(row["pos"],row["total"])
            offset=pos if resume and pos>=5 and total-pos>10 else 0.0
            issued=float(self.clock())
            data["ticket"]={"id":id,"profile":profile_id,"issued":issued,"offset":offset,"resume":resume}
            self._write(data)
            return offset

    def arm(self,id,resume=False):
        path=self._entry(id,True)["path"]
        return path,self.request_play(id,self.profile_id,resume)

    def claim_play(self,current_path,profile_id):
        if profile_id!=self.profile_id:
            return None
        try:
            _plain_path(current_path)
        except (ValueError,TypeError,OSError):
            return None
        ticket=self._read()["ticket"]
        if not ticket:
            return None
        with self._lock():
            data=self._read(); ticket=data["ticket"]
            if not ticket:
                return None
            age=float(self.clock())-ticket["issued"]
            if not 0<=age<=TICKET_TTL:
                data["ticket"]=None; self._write(data); return None
            try:
                row=self._entry(ticket["id"],True)
                path=_plain_path(current_path)
                expected=_plain_path(row["path"])
                if os.path.normcase(path)!=os.path.normcase(expected):
                    return None
            except (OfflineError,OSError,ValueError,TypeError):
                return None
            data["ticket"]=None
            if not ticket["resume"]:
                state=data["rows"].setdefault(ticket["id"],_empty())
                state["pos"],state["total"]=0.0,0.0
            self._write(data)
            return {"id":ticket["id"],"path":expected,"profile":self.profile_id,"offset":float(ticket["offset"])}

    def take_ticket(self,current_path):
        return self.claim_play(current_path,self.profile_id)


class OfflineTracker:
    """Explicit one-shot playback ticket only; never matches a provider URL."""
    def __init__(self,library,profile_id,clock=time.monotonic):
        self.library,self.clock=library,clock
        ticket=profile_id if isinstance(profile_id,dict) else None
        self.profile_id=_profile(ticket["profile"] if ticket else profile_id)
        self.ticket=None; self.last=None; self.seek_done=False; self.pending_seek=None; self.saved_at=self.clock()
        if ticket: self._begin(ticket)

    @property
    def active(self): return self.ticket is not None

    def _begin(self,ticket):
        self.ticket=ticket; self.last=None; self.seek_done=False; self.pending_seek=None; self.saved_at=self.clock()

    def abandon(self):
        self.ticket=None; self.last=None; self.seek_done=False; self.pending_seek=None

    def sample(self,current_path,current_profile,pos,total,playing=True,ended=False):
        if current_profile!=self.profile_id:
            self.abandon(); return None
        if ended:
            self.finish(current_profile,ended=True); return None
        if not playing:
            return None
        if not self.ticket:
            try: ticket=self.library.claim_play(current_path,current_profile)
            except (OfflineError,OSError,ValueError,TypeError): return None
            if not ticket: return None
            self._begin(ticket)
        try:
            path=_plain_path(current_path)
            row=self.library._entry(self.ticket["id"],True)
            expected=_plain_path(row["path"])
            if os.path.normcase(path)!=os.path.normcase(expected) or expected!=self.ticket["path"]:
                self.abandon(); return None
        except (OfflineError,OSError,ValueError,TypeError):
            self.abandon(); return None
        try: pos,total=_times(pos,total)
        except ValueError: return None
        if total<=0:return None
        if not self.seek_done:
            self.seek_done=True
            offset=self.ticket["offset"]
            if offset>=5 and total-offset>10 and pos<offset-3:
                self.saved_at=self.clock()
                self.pending_seek=(offset,self.clock()+3)
                return offset
        if self.pending_seek:
            target,until=self.pending_seek
            if pos<target-3 and self.clock()<until:
                return None
            self.pending_seek=None
        self.last=(pos,total)
        now=self.clock()
        if now-self.saved_at>=10:
            self._flush(); self.saved_at=now
        return None

    def _flush(self):
        if self.ticket and self.last:
            try: self.library.save_position(self.ticket["id"],*self.last)
            except (OfflineError,OSError,ValueError,TypeError): pass

    def finish(self,current_profile,ended=False):
        try:
            if self.ticket and current_profile==self.profile_id:
                if ended:
                    try: self.library.clear(self.ticket["id"],completed=True)
                    except (OfflineError,OSError,ValueError,TypeError): pass
                else:
                    self._flush()
        finally:
            self.abandon()
