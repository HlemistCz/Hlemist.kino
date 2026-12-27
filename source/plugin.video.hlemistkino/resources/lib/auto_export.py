"""Opt-in incremental offline export, scoped to one HK viewer and Kodi profile."""
import hashlib
import json
import os
import stat
import tempfile
import time

from . import kodi_export
from .offline_store import OfflineError


def _flag(directory):
    return os.path.join(directory, "auto-export.enabled")


def enabled(directory):
    try:
        path = _flag(directory)
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return False
        with open(path, "rb") as f:
            return f.read(12) == b"HK-auto-v1"
    except OSError:
        return False


def toggle(directory):
    if enabled(directory):
        os.unlink(_flag(directory))
        return False
    with open(_flag(directory), "xb") as f:
        f.write(b"HK-auto-v1")
    return True


def _rpc(kodi, method, **params):
    request = dict(jsonrpc="2.0", id=1, method=method, params=params)
    try:
        reply = json.loads(kodi.executeJSONRPC(json.dumps(request)))
    except (ValueError,TypeError):
        raise OfflineError("Nečitelná odpověď knihovny Kodi.") from None
    if (not isinstance(reply,dict) or "error" in reply or "result" not in reply
            or (method != "VideoLibrary.Scan" and not isinstance(reply["result"],dict))):
        raise OfflineError("Kodi neodpovědělo na požadavek knihovny.")
    return reply["result"]


def _save(path, value):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(value)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _indexed(kodi, group, base, current):
    """Match exact exported STRM paths, not titles or an accepted scan request."""
    import xbmcvfs
    movies = group[0]["kind"] == "movies"
    key = "movies" if movies else "episodes"
    method = "VideoLibrary.GetMovies" if movies else "VideoLibrary.GetEpisodes"

    def normalize(path):
        if path.startswith("special://"):
            path = xbmcvfs.translatePath(path)
        return os.path.normcase(os.path.normpath(path))

    expected = set()
    for row in group:
        name = row["id"] + ".strm"
        if not movies:
            show = row.get("series_title") or row["title"]
            folder = hashlib.sha256(show.encode("utf-8")).hexdigest()[:24]
            name = "%s/S%02dE%02d-%s" % (folder, row["season"], row["episode"], name)
        expected.add(normalize(base + name))
    start = 0
    while current():
        result = _rpc(kodi, method, properties=["file"], limits=dict(start=start, end=start+250))
        entries = result.get(key, [])
        if not isinstance(entries,list):
            raise OfflineError("Neúplná odpověď knihovny Kodi.")
        for item in entries:
            if not isinstance(item,dict) or not isinstance(item.get("file"),str):
                raise OfflineError("Neplatná cesta v odpovědi knihovny Kodi.")
            path = item["file"]
            if path.lower().endswith(".strm"):
                expected.discard(normalize(path))
        if not expected:
            return True
        if "limits" not in result:
            break
        limits = result["limits"]
        if not isinstance(limits,dict) or any(type(limits.get(k)) is not int for k in ("end","total")):
            raise OfflineError("Chybí stránkování knihovny Kodi.")
        end, total = limits["end"], limits["total"]
        if end < start or end > total or (end == start and total > start):
            raise OfflineError("Stránkování knihovny Kodi se zastavilo.")
        if end == total:
            break
        start = end
    return False


class AutoExport:
    def __init__(self):
        self.retries = {}
        self.last = None
        self.next_check = 0

    def run(self, runtime, viewer, store):
        directory = os.path.dirname(store.manifest_path)
        if not enabled(directory):
            self.last = None
            return
        try:
            st = os.stat(store.manifest_path)
        except FileNotFoundError:
            return
        stamp = viewer, st.st_mtime_ns, st.st_size, os.stat(_flag(directory)).st_mtime_ns
        now = time.monotonic()
        if self.last == stamp and now < self.next_check:
            return
        self.last, self.next_check = stamp, now + 60
        current = lambda: enabled(directory) and not runtime._defer(viewer)
        if not current() or runtime.kodi.getCondVisibility("Library.IsScanningVideo"):
            self.next_check = now + 5
            return
        import xbmcvfs
        root = xbmcvfs.translatePath("special://profile/")
        if not root or not os.path.isabs(root):
            return
        rows = store.entries()
        # v2 invalidates 0.5.2.10 stamps that only recorded an accepted request.
        pending = []
        for kind, name in (("movies", "Filmy"), ("series", "Serialy")):
            group = [r for r in rows if r["kind"] == kind and r["available"]]
            if not group:
                continue
            digest = hashlib.sha256("".join(sorted(r["id"] for r in group)).encode()).hexdigest().encode()
            marker = os.path.join(directory, "auto-export-" + kind + ".verified-v2.stamp")
            try:
                if stat.S_ISREG(os.lstat(marker).st_mode):
                    with open(marker, "rb") as f:
                        # Kodi may have cleaned the library since verification.
                        age = time.time() - os.fstat(f.fileno()).st_mtime
                        if 0 <= age < 6 * 3600 and f.read(65) == digest:
                            continue
            except FileNotFoundError:
                pass
            pending.append((name, group, marker, digest))
        if not pending:
            self.next_check = now + 300
            return
        sources = _rpc(runtime.kodi, "Files.GetSources", media="video").get("sources") or []
        for name, group, marker, digest in pending:
            base = "special://profile/" + kodi_export.folder(viewer) + "/" + name + "/"
            local = os.path.normcase(os.path.normpath(xbmcvfs.translatePath(base)))
            source = next((s["file"] for s in sources if s.get("file") and
                           (s["file"].rstrip("/") == base.rstrip("/") or
                            os.path.normcase(os.path.normpath(s["file"])) == local)), None)
            if not source or not current():
                continue
            previous, deadline, delay = self.retries.get(marker, (None, 0, 0))
            if previous == digest and now < deadline:
                self.next_check = min(self.next_check, deadline)
                continue
            if previous != digest:
                delay = 0
                kodi_export.export(root, group, runtime._library(viewer), current)
            if _indexed(runtime.kodi, group, base, current):
                if current():
                    _save(marker, digest)
                    self.retries.pop(marker, None)
                continue
            if current() and not runtime.kodi.getCondVisibility("Library.IsScanningVideo"):
                result = _rpc(runtime.kodi, "VideoLibrary.Scan", directory=source, showdialogs=False)
                if result == "OK":
                    # Poll after 30s, then back off to at most one retry per 30 min.
                    delay = min(1800, max(30, delay * 2))
                    self.retries[marker] = (digest, time.monotonic() + delay, delay)
                    self.next_check = now + 5
            return  # Kodi processes one video scan at a time.
