"""Private persistent queue for authorised direct videos; no provider integration.

The UI must ask the user to confirm downloading rights. Queue records are private,
and no source URL/path is included in jobs(), logs or exceptions. Jobs are completed
on their selected local volume and registered atomically in OfflineStore.
"""
import contextlib
import email.utils
import hashlib
import http.client
import io
import json
import os
import re
import stat
import time
import urllib.parse
import urllib.request
import uuid

try:
    from . import offline_store as core
except ImportError:
    import offline_store as core

OfflineError = core.OfflineError
STATES = frozenset(("queued", "retry", "paused", "running", "completed", "failed", "cancelled"))
ACTIVE = frozenset(("queued", "retry", "paused", "running", "failed"))
MAX_RETRIES = 5
HTTP_IO_TIMEOUT = 3.0
HTTP_READ_BATCH = 64 * 1024
HTTP_BATCH_SECONDS = 0.5
RANGE_RE = re.compile(r"bytes ([0-9]+)-([0-9]+)/([0-9]+)$")
ETAG_RE = re.compile(r'^"[!#-~]{0,512}"$')


class _Interrupted(Exception):
    pass


class _Retryable(OfflineError):
    pass


class _Permanent(OfflineError):
    pass


def _source(source):
    try:
        source = os.fspath(source).strip()
        if not source or "\x00" in source:
            raise ValueError()
        if "://" in source:
            core._validate_url(source)
            parsed = urllib.parse.urlsplit(source)
            return urllib.parse.urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path, "", ""))
        if not os.path.isabs(source) or os.path.splitext(source)[1].lower() not in core.EXTENSIONS:
            raise ValueError()
        return os.path.abspath(source)
    except (OSError, ValueError, TypeError):
        raise OfflineError("Vyberte existující místní videosoubor nebo přímý HTTP(S) odkaz.") from None


def _source_digest(source, kind, series_title, season, episode):
    raw = json.dumps([source, kind, series_title.casefold(), season, episode], ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _http_validator(headers):
    etag = headers.get("ETag", "").strip()
    if ETAG_RE.fullmatch(etag):
        return ["etag", etag]
    modified = headers.get("Last-Modified", "").strip()
    if len(modified) <= 128 and "\r" not in modified and "\n" not in modified:
        try:
            if email.utils.parsedate_to_datetime(modified).tzinfo is not None:
                return ["last-modified", modified]
        except (ValueError, TypeError, OverflowError, AttributeError):
            pass
    return None


def _valid_validator(value):
    if value is None:
        return True
    if not isinstance(value, list) or len(value) != 2 or not all(isinstance(s, str) for s in value):
        return False
    if value[0] == "etag":
        return ETAG_RE.fullmatch(value[1]) is not None
    if value[0] == "last-modified":
        try:
            return len(value[1]) <= 128 and "\n" not in value[1] and "\r" not in value[1] and email.utils.parsedate_to_datetime(value[1]).tzinfo is not None
        except (TypeError, ValueError, OverflowError, AttributeError):
            return False
    return False


def _validator_matches(headers, validator):
    if validator is None:
        return False
    name = "ETag" if validator[0] == "etag" else "Last-Modified"
    return headers.get(name, "").strip() == validator[1]


def _size_header(headers):
    lengths = headers.get_all("Content-Length", [])
    if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,20}", lengths[0].strip()):
        raise _Permanent("Server neuvádí známou velikost videosouboru.")
    value = int(lengths[0])
    if not core._valid_size(value):
        raise _Permanent("Velikost videosouboru je neplatná.")
    return value


def _open_remote(source, offset, validator, known_total, expected_suffix=None):
    """Return (response,total,suffix,validator,append). A malformed range gets
    a fresh request, never blind append. Caller owns returned response."""
    opener = urllib.request.build_opener(core._VideoRedirect())
    want_range = bool(offset and validator and known_total)

    def request(ranged):
        headers = {"Accept-Encoding": "identity", "User-Agent": "Hlemist.kino-offline/0.5.2.1"}
        if ranged:
            headers.update({"Range": "bytes=%d-" % offset, "If-Range": validator[1]})
        req = urllib.request.Request(source, headers=headers)
        return opener.open(req, timeout=min(core.TIMEOUT, HTTP_IO_TIMEOUT))

    response = None
    try:
        try:
            response = request(want_range)
        except urllib.error.HTTPError as ex:
            if want_range and ex.code == 416:
                ex.close()
                response = request(False)
                want_range = False
            else:
                raise
        for attempt in range(2):
            suffix = core._validate_url(response.geturl())
            mime = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            encoding = response.headers.get("Content-Encoding", "identity").strip().lower()
            media_ok = (mime.startswith("video/") or mime == "application/octet-stream") and encoding == "identity"
            status = response.getcode()
            try:
                size = _size_header(response.headers)
            except _Permanent:
                if not (want_range and status == 206):
                    raise
                size = None
            found_validator = _http_validator(response.headers)
            if status == 200 and not response.headers.get("Content-Range") and media_ok and size:
                return response, size, suffix, found_validator, False
            if want_range and status == 206 and media_ok and size:
                match = RANGE_RE.fullmatch(response.headers.get("Content-Range", "").strip())
                if match:
                    start, end, total = map(int, match.groups())
                    valid = (start == offset and end == total - 1 and total == known_total
                             and size == end - start + 1 and suffix == expected_suffix
                             and _validator_matches(response.headers, validator))
                    if valid:
                        return response, total, suffix, validator, True
            response.close()
            response = None
            if not want_range or attempt:
                raise _Permanent("Server nevrátil bezpečný začátek videosouboru.")
            want_range = False
            response = request(False)
        raise _Permanent("Server nevrátil bezpečný začátek videosouboru.")
    except urllib.error.HTTPError as ex:
        try:
            ex.close()
        except OSError:
            pass
        if response is not None:
            response.close()
        if ex.code in (408, 425, 429, 500, 502, 503, 504):
            raise _Retryable("Server je dočasně nedostupný. Úloha bude opakována.") from None
        raise _Permanent("Server nepovolil stažení přímého videosouboru.") from None
    except (OSError, http.client.HTTPException, urllib.error.URLError):
        if response is not None:
            response.close()
        raise _Retryable("Spojení se zdrojem bylo přerušeno.") from None
    except OfflineError:
        if response is not None:
            response.close()
        raise


def _read_bounded(stream, size, remote, check):
    """Bound a network read by individual socket reads, not by a full MiB.

    urllib's HTTPResponse.read(n) can wait until all n bytes have arrived;
    a trickling server may never hit its socket inactivity timeout. read1()
    returns after an individual lower-level read, allowing playback/abort
    checks between reads. Short network batches keep checkpoints responsive
    without writing the queue journal on every 64 KiB socket read.
    """
    if size <= 0:
        return b""
    check()
    if not remote or isinstance(stream, io.BytesIO):
        data = stream.read(size)
        check()
        return data
    read_one = getattr(stream, "read1", None)
    if callable(read_one):
        limit = HTTP_READ_BATCH
    else:
        # Last-resort for wrappers lacking read1: never request a large
        # complete buffer from a potentially blocking network stream.
        read_one = stream.read
        limit = 1
    data = bytearray()
    started = last_check = time.monotonic()
    while len(data) < size:
        block = read_one(min(limit, size - len(data)))
        now = time.monotonic()
        # At high bandwidth avoid re-reading the queue journal and profile
        # on every socket read. Check at least every 100 ms of active reads,
        # and once more before the caller can write any returned bytes.
        if now - last_check >= 0.1:
            check()
            last_check = now
        if not block:
            break
        data.extend(block)
        if now - started >= HTTP_BATCH_SECONDS:
            break
    check()
    return bytes(data)


def _read_video_header(stream, total, suffix, remote, check):
    minimum = {".mp4":12, ".m4v":12, ".mov":12, ".mkv":4, ".webm":4,
               ".avi":12, ".mpg":4, ".mpeg":4, ".ts":189}.get(suffix,12)
    header = bytearray()
    # Read a regular chunk first. A remote read1 may return an arbitrarily
    # short prefix, so collect enough bytes before checking container magic.
    while len(header) < min(total,minimum):
        block = _read_bounded(stream, min(total-len(header),core.CHUNK_BYTES), remote,check)
        if not block:
            break
        header.extend(block)
    return bytes(header)


def _local_fingerprint(st):
    return [int(st.st_dev), int(st.st_ino), int(st.st_size), int(st.st_mtime_ns)]


def _open_local(source, offset, saved_fingerprint, expected_suffix):
    try:
        suffix = os.path.splitext(source)[1].lower()
        # Real Kodi browse paths can have aliased parents, but final source may
        # never be a symlink, pipe or device. Verify actual opened file identity.
        st = os.stat(source, follow_symlinks=False)
        if not stat.S_ISREG(st.st_mode) or not core._valid_size(st.st_size):
            raise _Permanent("Vybraný zdroj není běžný místní videosoubor.")
        fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
        stream = os.fdopen(fd, "rb")
        opened = os.fstat(stream.fileno())
        fingerprint = _local_fingerprint(opened)
        if _local_fingerprint(st) != fingerprint:
            stream.close()
            raise _Retryable("Místní zdroj se mezitím změnil.")
        append = bool(offset and saved_fingerprint == fingerprint and expected_suffix == suffix)
        if append:
            stream.seek(offset)
        return stream, int(opened.st_size), suffix, fingerprint, append
    except OfflineError:
        raise
    except OSError:
        raise _Retryable("Místní videosoubor není dostupný.") from None


class OfflineQueue:
    def __init__(self, queue_path, store):
        self.store = store
        # Reuse the audited atomic writer and portable advisory lock.
        self._io = core.OfflineStore(queue_path, store.default_storage)
        self.queue_path = self._io.manifest_path
        if self.queue_path == store.manifest_path:
            raise OfflineError("Fronta musí mít samostatnou soukromou evidenci.")
        self._worker = core.OfflineStore(self.queue_path + ".worker", store.default_storage)

    @contextlib.contextmanager
    def _guard(self):
        # UI operations and worker metadata writes may briefly overlap.
        until = time.monotonic() + 2.0
        while True:
            lock = self._io._locked()
            try:
                lock.__enter__()
                break
            except OfflineError:
                if time.monotonic() >= until:
                    raise
                time.sleep(0.03)
        try:
            yield
        finally:
            lock.__exit__(None, None, None)

    def _read(self):
        try:
            if not os.path.lexists(self.queue_path):
                return {"version": 1, "jobs": []}
            st = os.stat(self.queue_path, follow_symlinks=False)
            if not stat.S_ISREG(st.st_mode) or st.st_size > 16 * 1024 * 1024:
                raise ValueError()
            fd = os.open(self.queue_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
            with os.fdopen(fd, "r", encoding="utf-8") as f:
                opened = os.fstat(f.fileno())
                if (st.st_dev, st.st_ino) != (opened.st_dev, opened.st_ino):
                    raise ValueError()
                data = json.load(f)
            if not isinstance(data, dict) or set(data) != {"version", "jobs"} or data["version"] != 1 or not isinstance(data["jobs"], list):
                raise ValueError()
            ids = set()
            for j in data["jobs"]:
                self._validate(j)
                if j["id"] in ids:
                    raise ValueError()
                ids.add(j["id"])
            return data
        except (ValueError, TypeError, OSError, KeyError, OfflineError):
            raise OfflineError("Evidence fronty stahování je poškozená; žádná data nebyla změněna.") from None

    def _validate(self, j):
        fields = {"id","source","digest","title","kind","series_title","season","episode",
                  "state","done","total","speed","eta","error","created","updated","selection",
                  "suffix","part_identity","validator","local_identity","retries","retry_at"}
        if not isinstance(j, dict) or set(j) != fields or not isinstance(j["id"], str) or not core.ID_RE.fullmatch(j["id"]):
            raise ValueError()
        if j["kind"] not in core.KINDS or j["state"] not in STATES:
            raise ValueError()
        if not isinstance(j["digest"], str) or not re.fullmatch(r"[0-9a-f]{64}", j["digest"]):
            raise ValueError()
        core._safe_title(j["title"])
        core._safe_title(j["series_title"], required=False)
        if j["source"] is not None:
            if not isinstance(j["source"], str) or _source(j["source"]) != j["source"]:
                raise ValueError()
            if _source_digest(j["source"], j["kind"], j["series_title"], j["season"], j["episode"]) != j["digest"]:
                raise ValueError()
        if j["state"] in ACTIVE and j["source"] is None:
            raise ValueError()
        if any(type(j[k]) is not int or j[k] < 0 for k in ("season","episode","done","total","speed","created","updated","retries","retry_at")):
            raise ValueError()
        if j["done"] > j["total"]:
            raise ValueError()
        if j["eta"] is not None and (type(j["eta"]) is not int or j["eta"] < 0):
            raise ValueError()
        if not isinstance(j["error"], str) or len(j["error"]) > 300 or "://" in j["error"] or any(ord(c) < 32 for c in j["error"]):
            raise ValueError()
        if j["selection"] is not None:
            self.store._validate_storage(j["selection"])
        if j["suffix"] not in core.EXTENSIONS and j["suffix"] != "":
            raise ValueError()
        if j["part_identity"] is not None and not core._valid_identity(j["part_identity"]):
            raise ValueError()
        if j["done"] and (j["selection"] is None or j["part_identity"] is None or not j["suffix"]):
            raise ValueError()
        if not _valid_validator(j["validator"]):
            raise ValueError()
        f = j["local_identity"]
        if f is not None and (not isinstance(f, list) or len(f) != 4 or any(type(x) is not int or x < 0 for x in f)):
            raise ValueError()

    def _save(self, data):
        for j in data["jobs"]:
            self._validate(j)
        self._io._save(data)

    def _public(self, j):
        public = {k: j[k] for k in ("id","state","done","total","speed","eta","title","kind","error","series_title","season","episode")}
        public["percent"] = int(j["done"] * 100 // j["total"]) if j["total"] else 0
        public["restart_only"] = bool(j["total"] and "://" in (j["source"] or "") and not j["validator"])
        return public

    @staticmethod
    def _find(data, identifier):
        return next((j for j in data["jobs"] if j["id"] == identifier), None)

    def jobs(self):
        with self._guard():
            return [self._public(j) for j in self._read()["jobs"]]

    def saved_movie(self, source):
        """Resolve only a verified completed download in this profile."""
        digest = _source_digest(_source(source), "movies", "", 0, 0)
        for job in reversed(self._read()["jobs"]):
            if job["state"] == "completed" and job["digest"] == digest:
                entry = self.store.get(job["id"])
                if entry and entry["available"]:
                    return entry["path"]
        return None

    def enqueue(self, source, title, kind, **metadata):
        source = _source(source)
        title = core._safe_title(title)
        series_title = core._safe_title(metadata.pop("series_title", ""), required=False)
        season, episode = metadata.pop("season", 0), metadata.pop("episode", 0)
        if metadata or kind not in core.KINDS or any(type(n) is not int or n < 0 for n in (season, episode)):
            raise OfflineError("Neplatná metadata offline úlohy.")
        if kind == "series" and not series_title:
            series_title = title
        digest = _source_digest(source, kind, series_title, season, episode)
        with self._guard():
            data = self._read()
            for j in data["jobs"]:
                if j["digest"] != digest or j["state"] == "cancelled":
                    continue
                if j["state"] == "completed" and self.store.get(j["id"]) is None:
                    continue
                return self._public(j)
            now = int(time.time())
            j = {"id":uuid.uuid4().hex,"source":source,"digest":digest,"title":title,"kind":kind,
                 "series_title":series_title,"season":season,"episode":episode,"state":"queued",
                 "done":0,"total":0,"speed":0,"eta":None,"error":"","created":now,"updated":now,
                 "selection":None,"suffix":"","part_identity":None,"validator":None,
                 "local_identity":None,"retries":0,"retry_at":0}
            data["jobs"].append(j)
            self._save(data)
            return self._public(j)

    def _transition(self, identifier, allowed, state, **changes):
        with self._guard():
            data = self._read()
            j = self._find(data, identifier)
            if j is None or j["state"] not in allowed:
                return False
            j.update(state=state,speed=0,eta=None,updated=int(time.time()),**changes)
            self._save(data)
            return True

    def pause(self, identifier):
        return self._transition(identifier, ("queued","retry","running"), "paused", error="")

    def resume(self, identifier):
        return self._transition(identifier, ("paused",), "queued", error="", retry_at=0)

    def retry(self, identifier):
        return self._transition(identifier, ("failed","retry"), "queued", error="", retries=0, retry_at=0)

    def cancel(self, identifier):
        # A crash may have registered the finished file before acknowledging
        # the queue. Do not mark completed library content as cancelled.
        with self._guard():
            data = self._read()
            j = self._find(data, identifier)
            if j and j["state"] in ACTIVE and j["total"] and j["done"] == j["total"]:
                if self.store.get(identifier) is not None:
                    j.update(state="completed",source=None,error="",speed=0,eta=0,retry_at=0,updated=int(time.time()))
                    self._save(data)
                    return False
        changed = self._transition(identifier, ACTIVE, "cancelled", source=None, error="")
        if changed:
            # If no worker is using the part, clean immediately. Otherwise the
            # active worker observes cancellation and performs safe cleanup.
            try:
                with self._worker._locked():
                    self._cleanup_cancelled()
            except OfflineError:
                pass
        return changed

    def _current(self, identifier):
        with self._guard():
            return self._find(self._read(), identifier)

    def _patch(self, identifier, **changes):
        with self._guard():
            data = self._read()
            j = self._find(data, identifier)
            if j is None or j["state"] != "running":
                raise _Interrupted()
            j.update(updated=int(time.time()), **changes)
            self._save(data)
            return j

    def _check(self, identifier, should_pause):
        try:
            blocked = bool(should_pause())
        except Exception:
            blocked = True
        if blocked:
            raise _Interrupted()
        j = self._current(identifier)
        if not j or j["state"] != "running":
            raise _Interrupted()
        return j

    def _part_path(self, j, create=False):
        directory = self.store._managed_dir(j["selection"], create=create)
        return os.path.join(directory, "queue-" + j["id"] + ".part")

    def _cleanup_cancelled(self):
        with self._guard():
            data = self._read()
            changed = False
            for j in data["jobs"]:
                if j["state"] != "cancelled" or j["selection"] is None:
                    continue
                try:
                    part = self._part_path(j)
                    if os.path.lexists(part):
                        st = os.stat(part, follow_symlinks=False)
                        if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
                                (j["part_identity"] is not None and [st.st_dev, st.st_ino] != j["part_identity"]) or
                                (j["part_identity"] is None and st.st_size != 0)):
                            continue
                        os.unlink(part)
                    elif j["done"] and j["done"] == j["total"] and j["suffix"]:
                        target = os.path.join(os.path.dirname(part),j["id"]+j["suffix"])
                        if os.path.lexists(target):
                            # Finalization may have renamed the file before a crash.
                            # Only remove a verified unregistered target, never a
                            # file already accepted by the offline library.
                            existing = self.store.get(j["id"])
                            if existing is not None:
                                j.update(state="completed",source=None,error="",speed=0,eta=0,retry_at=0)
                                changed = True
                                continue
                            st = os.stat(target,follow_symlinks=False)
                            if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
                                    [st.st_dev,st.st_ino] != j["part_identity"] or st.st_size != j["total"]):
                                continue
                            os.unlink(target)
                    j.update(selection=None,part_identity=None,done=0,total=0,suffix="",validator=None,local_identity=None)
                    changed = True
                except (OSError, OfflineError):
                    # Detached volume: retain the known identity and retry cleanup
                    # only after the same volume becomes safely accessible.
                    continue
            if changed:
                self._save(data)

    def _stage(self, j):
        if j["selection"] is None:
            try:
                selection = self.store._selection(self.store._manifest())
            except OfflineError:
                raise _Retryable("Vybrané úložiště není dostupné.") from None
            j = self._patch(j["id"], selection=selection)
        try:
            path = self._part_path(j, create=True)
            if not os.path.lexists(path):
                fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0), 0o600)
                with os.fdopen(fd, "r+b") as f:
                    st = os.fstat(f.fileno())
                    j = self._patch(j["id"],part_identity=[st.st_dev,st.st_ino],
                                    done=0,total=0,suffix="",validator=None,local_identity=None)
                return path, j
            st = os.stat(path, follow_symlinks=False)
            identity = [st.st_dev,st.st_ino]
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or os.path.realpath(path) != path:
                raise _Permanent("Pracovní soubor fronty není bezpečně dostupný.")
            if j["part_identity"] is None:
                if st.st_size != 0:
                    raise _Permanent("Neznámý pracovní soubor fronty nebyl změněn.")
                if j["done"] != 0:
                    raise _Permanent("Evidence pracovního souboru je neúplná.")
                j = self._patch(j["id"],part_identity=identity)
            elif identity != j["part_identity"]:
                raise _Permanent("Pracovní soubor byl mezitím nahrazen.")
            # Crash can leave an uncommitted suffix. Truncate only our own file.
            if st.st_size != j["done"]:
                keep = j["done"] if st.st_size >= j["done"] else 0
                with self._open_part(path, j) as f:
                    f.truncate(keep)
                    f.flush()
                    os.fsync(f.fileno())
                j = self._patch(j["id"],done=keep)
            if j["done"] and j["suffix"]:
                with self._open_part(path, j) as f:
                    if not core._looks_like_video(f.read(min(4096,j["done"])), j["suffix"]):
                        raise _Permanent("Pracovní videosoubor neprošel kontrolou.")
            return path, j
        except _Permanent:
            raise
        except (OfflineError, OSError):
            raise _Retryable("Úložiště není bezpečně dostupné nebo došlo volné místo.") from None

    @contextlib.contextmanager
    def _open_part(self, path, j):
        fd = os.open(path, os.O_RDWR | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "r+b") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or [st.st_dev,st.st_ino] != j["part_identity"]:
                raise _Permanent("Pracovní soubor byl mezitím nahrazen.")
            yield f

    def _finish(self, identifier, should_pause):
        # Queue lock serializes the final transaction with pause/cancel.
        self._check(identifier, should_pause)
        with self._guard():
            data = self._read()
            j = self._find(data, identifier)
            if not j or j["state"] != "running":
                raise _Interrupted()
            if not j["total"] or j["done"] != j["total"]:
                raise _Permanent("Úloha neobsahuje úplný videosoubor.")
            try:
                self.store._finalize_queue_download(j["selection"],j["id"],j["part_identity"],j["total"],
                                                     j["suffix"],j["title"],j["kind"],j["series_title"],
                                                     j["season"],j["episode"])
            except OfflineError:
                raise _Retryable("Dokončený soubor nelze zatím uložit do knihovny.") from None
            j.update(state="completed",source=None,error="",speed=0,eta=0,retry_at=0,updated=int(time.time()))
            self._save(data)

    def _run(self, j, should_pause, attempt):
        identifier = j["id"]
        self._check(identifier, should_pause)
        # Replaying completed staging/rename after a crash must not fetch again.
        if j["total"] and j["done"] == j["total"] and j["part_identity"] and j["suffix"]:
            self._finish(identifier, should_pause)
            return
        path, j = self._stage(j)
        self._check(identifier, should_pause)
        source = j["source"]
        offset = j["done"]
        remote = "://" in source
        if remote:
            stream,total,suffix,validator,append = _open_remote(source,offset,j["validator"],j["total"],j["suffix"])
            local_identity = None
        else:
            stream,total,suffix,local_identity,append = _open_local(source,offset,j["local_identity"],j["suffix"])
            validator = None
        with stream:
            try:
                # A server may return a new 200 response even with an ETag.
                # Bytes replayed from zero must not reset the retry budget.
                attempt["continued"] = append
                start = offset if append else 0
                # Restarting can reuse the space occupied by our old part.
                # Check once before modifying it, then again before each write.
                free = core._disk_free(os.path.dirname(path))
                if free + (offset if not append else 0) < total - start + core.RESERVE_BYTES:
                    raise _Retryable("V úložišti není dostatek místa včetně rezervy 128 MiB.")
                self._check(identifier, should_pause)
                with self._open_part(path, j) as f:
                    if not append:
                        # Validate the new container before truncating a previous part.
                        first = _read_video_header(stream,total,suffix,remote,
                                                   lambda:self._check(identifier,should_pause))
                        if not core._looks_like_video(first,suffix):
                            raise _Permanent("Obsah souboru neodpovídá podporovanému videokontejneru.")
                        self._check(identifier, should_pause)
                        f.truncate(0)
                        f.flush()
                        os.fsync(f.fileno())
                        j = self._patch(identifier,done=0,total=total,suffix=suffix,validator=validator,local_identity=local_identity,speed=0,eta=None)
                        f.seek(0)
                        chunk = first
                    else:
                        f.seek(start)
                        j = self._patch(identifier,total=total,suffix=suffix,validator=validator,local_identity=local_identity)
                        chunk = None
                    done = start
                    began = time.monotonic()
                    while True:
                        self._check(identifier, should_pause)
                        if chunk is None:
                            chunk = _read_bounded(stream,core.CHUNK_BYTES,remote,
                                                  lambda:self._check(identifier,should_pause))
                        if not chunk:
                            break
                        self._check(identifier, should_pause)
                        if done + len(chunk) > total:
                            raise _Permanent("Velikost přenosu neodpovídá oznámené velikosti.")
                        core._check_root(j["selection"]["path"],j["selection"]["identity"])
                        if core._disk_free(os.path.dirname(path)) < len(chunk)+core.RESERVE_BYTES:
                            raise _Retryable("Během přenosu došlo volné místo.")
                        f.write(chunk)
                        f.flush()
                        os.fsync(f.fileno())
                        done += len(chunk)
                        # Before committing total, confirm the local source has
                        # not changed while reading. Remote size is bounded.
                        if not remote and _local_fingerprint(os.fstat(stream.fileno())) != local_identity:
                            raise _Retryable("Místní videosoubor se během přenosu změnil.")
                        if done == total:
                            # Do not publish a completed checkpoint until EOF
                            # is confirmed; a crash before this can only cause
                            # harmless truncation to the previous checkpoint.
                            if _read_bounded(stream,1,remote,lambda:self._check(identifier,should_pause)):
                                raise _Permanent("Velikost přenosu neodpovídá oznámené velikosti.")
                            if not remote and _local_fingerprint(os.fstat(stream.fileno())) != local_identity:
                                raise _Retryable("Místní videosoubor se během přenosu změnil.")
                        elapsed = max(time.monotonic()-began,0.001)
                        speed = int((done-start)/elapsed)
                        self._patch(identifier,done=done,speed=speed,eta=int((total-done)/speed) if speed else None)
                        if done == total:
                            break
                        chunk = None
                    if done != total:
                        raise _Retryable("Přenos skončil předčasně; bezpečná část zůstala zachována.")
            except (_Interrupted, OfflineError):
                raise
            except (OSError, http.client.HTTPException, urllib.error.URLError):
                raise _Retryable("Přenos nebo zápis videosouboru byl přerušen.") from None
        self._finish(identifier, should_pause)

    def work_once(self, should_pause=lambda:False):
        try:
            lock = self._worker._locked()
            lock.__enter__()
        except OfflineError:
            return False
        try:
            self._cleanup_cancelled()
            try:
                if should_pause():
                    return False
            except Exception:
                return False
            with self._guard():
                data = self._read()
                # This worker holds the OS lock, so any running job is from an
                # interrupted previous worker and can safely be recovered.
                for j in data["jobs"]:
                    if j["state"] == "running":
                        j.update(state="queued",speed=0,eta=None)
                now = int(time.time())
                job = next((j for j in data["jobs"] if j["state"] == "queued" or
                            (j["state"] == "retry" and j["retry_at"] <= now)),None)
                if job is None:
                    return False
                job.update(state="running",error="",speed=0,eta=None,updated=now)
                self._save(data)
            identifier = job["id"]
            start_done = job["done"]
            try:
                attempt = {"continued": False}
                self._run(job, should_pause, attempt)
            except _Interrupted:
                self._transition(identifier, ("running",), "queued", error="")
            except _Permanent as ex:
                self._transition(identifier, ("running",), "failed", error=str(ex))
            except OfflineError:
                # The core's errors contain safe generic Czech text, but keep
                # queue failures deliberately generic and do not expose paths.
                j = self._current(identifier)
                if j and j["state"] == "running":
                    # Count consecutive stalls only. Replaying a first chunk
                    # after a non-resumable restart is not durable progress.
                    advanced = (j["done"] > start_done and (j["validator"] or j["local_identity"])
                                and (not start_done or attempt["continued"]))
                    retries = 0 if advanced else j["retries"] + 1
                    state = "failed" if retries >= MAX_RETRIES else "retry"
                    self._transition(identifier, ("running",), state, retries=retries,
                                     retry_at=int(time.time())+min(300,5*(2**max(0,retries-1))),
                                     error="Přenos nebo úložiště není dostupné. Zkuste pokračovat později.")
            except Exception:
                # Malformed external replies must not crash the Kodi service
                # or be shown verbatim. Keep partial file for manual retry.
                self._transition(identifier, ("running",), "failed",
                                 error="Úlohu se nepodařilo bezpečně dokončit. Zkuste ji zopakovat.")
            finally:
                self._cleanup_cancelled()
            return True
        finally:
            lock.__exit__(None,None,None)
