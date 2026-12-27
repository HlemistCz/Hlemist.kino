"""Private offline library for user-owned or otherwise authorised direct video files.

No provider access, authentication, cookies, playlists, DRM, or source-URL persistence.
The Kodi UI is responsible for explicit user confirmation before calling download().
"""
import contextlib
import hashlib
import http.client
import json
import os
import re
import shutil
import stat
import tempfile
import time
import urllib.parse
import urllib.request
import uuid

RESERVE_BYTES = 128 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024
TIMEOUT = 15
EXTENSIONS = frozenset((".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".ts", ".mpg", ".mpeg"))
KINDS = frozenset(("movies", "series"))
ID_RE = re.compile(r"^[0-9a-f]{32}$")


class OfflineError(Exception):
    """A safe, user-facing Czech error (no source URL or credentials)."""


class DownloadCancelled(OfflineError):
    def __init__(self):
        super().__init__("Stahování bylo zrušeno.")


def _error(msg):
    return OfflineError(msg)


def _canonical_existing_dir(path):
    try:
        path = os.fspath(path).strip()
        if not path or not os.path.isabs(path) or "://" in path or "\x00" in path:
            raise ValueError()
        resolved = os.path.realpath(path)
        st = os.stat(resolved, follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode):
            raise ValueError()
        if not os.access(resolved, os.W_OK | os.X_OK):
            raise ValueError()
        return resolved, [int(st.st_dev), int(st.st_ino)]
    except (OSError, ValueError, TypeError):
        raise _error("Úložiště není dostupné nebo zapisovatelné. Zkontrolujte připojení a oprávnění.") from None


def _check_root(path, identity):
    try:
        if os.path.realpath(path) != path:
            raise ValueError()
        st = os.stat(path, follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode) or [st.st_dev, st.st_ino] != identity:
            raise ValueError()
        return path
    except (OSError, ValueError, TypeError):
        raise _error("Vybrané úložiště není připojeno. Připojte je nebo vyberte jiné.") from None


def _disk_free(path):
    try:
        return int(shutil.disk_usage(path).free)
    except OSError:
        raise _error("Volné místo v úložišti nelze zjistit.") from None


def _valid_size(value):
    return type(value) is int and value > 0


def _valid_identity(value):
    return isinstance(value, list) and len(value) == 2 and all(type(v) is int and v >= 0 for v in value)


def _safe_title(title, required=True):
    if not isinstance(title, str):
        raise _error("Neplatný název videa.")
    title = title.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in title) or len(title) > 250 or (required and not title):
        raise _error("Neplatný název videa.")
    return title


def _safe_dir_component(parent, name, create=False):
    path = os.path.join(parent, name)
    try:
        if create:
            try:
                os.mkdir(path, mode=0o700)
            except FileExistsError:
                pass
        st = os.stat(path, follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode) or os.path.realpath(path) != path:
            raise ValueError()
        return path
    except (OSError, ValueError):
        raise _error("Spravovaná složka offline videí není bezpečně dostupná.") from None


def _validate_url(url):
    try:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme.lower() not in ("http", "https") or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment
                or any(ord(c) <= 32 or ord(c) == 127 for c in url)):
            raise ValueError()
        # Validate port as well; do not allow paths other than direct video files.
        parsed.port
        suffix = os.path.splitext(urllib.parse.unquote(parsed.path))[1].lower()
        if suffix not in EXTENSIONS:
            raise ValueError()
        return suffix
    except (ValueError, TypeError):
        raise _error("Zadejte přímý HTTP(S) odkaz na videosoubor bez přihlašovacích údajů, parametrů a seznamů stop.") from None


class _VideoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_url(newurl)
        if urllib.parse.urlsplit(req.full_url).scheme.lower() == "https" and urllib.parse.urlsplit(newurl).scheme.lower() != "https":
            raise _error("Přesměrování na nezabezpečené připojení bylo odmítnuto.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _looks_like_video(prefix, suffix):
    # Container signatures only; this deliberately does not extract streams or DRM.
    if suffix in (".mp4", ".m4v", ".mov"):
        return len(prefix) >= 12 and prefix[4:8] in (b"ftyp", b"moov", b"mdat", b"wide")
    if suffix in (".mkv", ".webm"):
        return prefix.startswith(b"\x1a\x45\xdf\xa3")
    if suffix == ".avi":
        return len(prefix) >= 12 and prefix[:4] == b"RIFF" and prefix[8:12] == b"AVI "
    if suffix in (".mpg", ".mpeg"):
        return prefix.startswith((b"\x00\x00\x01\xba", b"\x00\x00\x01\xb3"))
    if suffix == ".ts":
        return len(prefix) > 188 and prefix[0] == 0x47 and prefix[188] == 0x47
    return False


@contextlib.contextmanager
def _open_source(source):
    try:
        source = os.fspath(source).strip()
        if not source or "\x00" in source:
            raise ValueError()
        if "://" in source:
            _validate_url(source)
            opener = urllib.request.build_opener(_VideoRedirect())
            req = urllib.request.Request(source, headers={"Accept-Encoding": "identity", "User-Agent": "Hlemist.kino-offline/0.5.2"})
            with opener.open(req, timeout=TIMEOUT) as response:
                suffix = _validate_url(response.geturl())
                mime = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
                encoding = response.headers.get("Content-Encoding", "identity").strip().lower()
                lengths = response.headers.get_all("Content-Length", [])
                if response.getcode() != 200 or not (mime.startswith("video/") or mime == "application/octet-stream") or encoding != "identity":
                    raise _error("Server nevrátil přímý nekomprimovaný videosoubor.")
                if len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,20}", lengths[0].strip()):
                    raise _error("Server neuvádí známou velikost videosouboru.")
                total = int(lengths[0])
                if not _valid_size(total):
                    raise _error("Velikost videosouboru je neplatná.")
                yield response, total, suffix
        else:
            if not os.path.isabs(source):
                raise _error("Vyberte existující místní videosoubor.")
            suffix = os.path.splitext(source)[1].lower()
            if suffix not in EXTENSIONS:
                raise _error("Tento formát videosouboru není podporován.")
            # Opening only an ordinary existing file, not pipes, devices or links.
            st = os.stat(source, follow_symlinks=False)
            if not stat.S_ISREG(st.st_mode) or os.path.realpath(source) != os.path.abspath(source):
                raise _error("Vybraný zdroj není běžný místní videosoubor.")
            fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
            with os.fdopen(fd, "rb") as stream:
                current = os.fstat(stream.fileno())
                if (current.st_dev, current.st_ino) != (st.st_dev, st.st_ino) or not _valid_size(current.st_size):
                    raise _error("Videosoubor není dostupný nebo se mezitím změnil.")
                yield stream, int(current.st_size), suffix
    except OfflineError:
        raise
    except (OSError, ValueError, TypeError, urllib.error.URLError, http.client.HTTPException):
        raise _error("Zdroj videosouboru není dostupný nebo se přenos nepodařil.") from None


class OfflineStore:
    """One private JSON manifest per user profile; no URL or credentials stored."""

    def __init__(self, manifest_path, default_storage):
        manifest_path = os.path.abspath(os.fspath(manifest_path))
        self.manifest_path = os.path.join(os.path.realpath(os.path.dirname(manifest_path)), os.path.basename(manifest_path))
        self.default_storage = os.path.abspath(os.fspath(default_storage))
        key = os.path.normcase(self.manifest_path).encode("utf-8")
        self.profile_dir = "profile-" + hashlib.sha256(key).hexdigest()[:24]

    def _manifest(self):
        try:
            if not os.path.lexists(self.manifest_path):
                return {"version": 1, "storage": None, "items": []}
            st = os.stat(self.manifest_path, follow_symlinks=False)
            if not stat.S_ISREG(st.st_mode) or st.st_size > 16 * 1024 * 1024:
                raise ValueError()
            fd = os.open(self.manifest_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
            with os.fdopen(fd, "r", encoding="utf-8") as f:
                current = os.fstat(f.fileno())
                if (current.st_dev, current.st_ino) != (st.st_dev, st.st_ino):
                    raise ValueError()
                data = json.load(f)
            if (not isinstance(data, dict) or set(data) != {"version", "storage", "items"}
                    or data["version"] != 1 or not isinstance(data["items"], list)):
                raise ValueError()
            if data["storage"] is not None:
                self._validate_storage(data["storage"])
            ids = set()
            for item in data["items"]:
                self._validate_item(item)
                if item["id"] in ids:
                    raise ValueError()
                ids.add(item["id"])
            return data
        except (OSError, ValueError, TypeError, KeyError, OfflineError):
            raise _error("Evidence offline videí je poškozená; žádná data nebyla změněna.") from None

    def _validate_storage(self, selection):
        if not isinstance(selection, dict) or set(selection) != {"path", "identity"}:
            raise ValueError()
        root = selection["path"]
        if (not isinstance(root, str) or not os.path.isabs(root) or os.path.normpath(root) != root
                or "://" in root or "\x00" in root or not _valid_identity(selection["identity"])):
            raise ValueError()

    def _validate_item(self, item):
        if not isinstance(item, dict) or set(item) != {"id", "title", "kind", "series_title", "season", "episode", "storage", "path", "size", "created", "file_identity"}:
            raise ValueError()
        if not isinstance(item["id"], str) or not ID_RE.fullmatch(item["id"]) or item["kind"] not in KINDS:
            raise ValueError()
        self._validate_storage(item["storage"])
        suffix = os.path.splitext(item["path"])[1].lower()
        target = os.path.join(item["storage"]["path"], "Hlemist.kino-offline", self.profile_dir, item["id"] + suffix)
        if suffix not in EXTENSIONS or item["path"] != target or not _valid_size(item["size"]) or not _valid_identity(item["file_identity"]):
            raise ValueError()
        _safe_title(item["title"])
        _safe_title(item["series_title"], required=False)
        if any(type(item[k]) is not int or item[k] < 0 for k in ("season", "episode", "created")):
            raise ValueError()

    @contextlib.contextmanager
    def _locked(self):
        # OS locks release even on crashes; the lock file is never removed.
        parent = os.path.dirname(self.manifest_path)
        try:
            os.makedirs(parent, exist_ok=True)
            if os.path.lexists(self.manifest_path + ".lock") and os.path.islink(self.manifest_path + ".lock"):
                raise OSError()
            fd = os.open(self.manifest_path + ".lock", os.O_RDWR | os.O_CREAT |
                         getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0), 0o600)
        except OSError:
            raise _error("Evidenci offline videí nelze otevřít.") from None
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise _error("Evidenci offline videí nelze bezpečně uzamknout.")
            if os.name == "nt":
                import msvcrt
                if st.st_size == 0:
                    os.write(fd, b"\x00")
                os.lseek(fd, 0, os.SEEK_SET)
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                except OSError:
                    raise _error("Probíhá jiná offline operace. Zkuste to později.") from None
            else:
                import fcntl
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError:
                    raise _error("Probíhá jiná offline operace. Zkuste to později.") from None
            yield
        finally:
            os.close(fd)

    def _save(self, data):
        temp_path = None
        try:
            fd, temp_path = tempfile.mkstemp(prefix=".offline-", suffix=".tmp", dir=os.path.dirname(self.manifest_path))
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, self.manifest_path)
        except (OSError, ValueError, TypeError):
            raise _error("Evidenci offline videí nelze bezpečně uložit.") from None
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

    def _selection(self, data):
        selection = data["storage"]
        if selection is None:
            path, identity = _canonical_existing_dir(self.default_storage)
            return {"path": path, "identity": identity}
        _check_root(selection["path"], selection["identity"])
        return selection

    def storage(self):
        return self._selection(self._manifest())["path"]

    def set_storage(self, path):
        normalized, identity = _canonical_existing_dir(path)
        _disk_free(normalized)
        # Android scoped storage can report W_OK while actual writes are blocked.
        # Probe with a fresh empty file; never alter an existing user's file.
        try:
            fd, probe = tempfile.mkstemp(prefix=".hk-offline-probe-", dir=normalized)
            os.close(fd)
            os.unlink(probe)
        except OSError:
            raise _error("Do vybrané složky nelze zapisovat. Vyberte jinou složku nebo zkontrolujte oprávnění USB.") from None
        with self._locked():
            data = self._manifest()
            data["storage"] = {"path": normalized, "identity": identity}
            self._save(data)
        return normalized

    def free_bytes(self):
        return _disk_free(self.storage())

    def _managed_dir(self, selection, create=False):
        root = _check_root(selection["path"], selection["identity"])
        hk = _safe_dir_component(root, "Hlemist.kino-offline", create)
        return _safe_dir_component(hk, self.profile_dir, create)

    def _available(self, item):
        try:
            directory = self._managed_dir(item["storage"])
            if os.path.dirname(item["path"]) != directory:
                return False
            st = os.stat(item["path"], follow_symlinks=False)
            return (stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size == item["size"]
                    and [st.st_dev, st.st_ino] == item["file_identity"] and os.path.realpath(item["path"]) == item["path"])
        except (OSError, OfflineError):
            return False

    def _public(self, item):
        result = {k: v for k, v in item.items() if k not in ("storage", "file_identity")}
        result["available"] = self._available(item)
        return result

    def entries(self, kind=None):
        if kind is not None and kind not in KINDS:
            return []
        rows = [self._public(item) for item in self._manifest()["items"] if kind is None or item["kind"] == kind]
        return sorted(rows, key=lambda x: (x["created"], x["id"]), reverse=True)

    def get(self, id):
        for item in self._manifest()["items"]:
            if item["id"] == id:
                return self._public(item)
        return None

    def download(self, source, title, kind, *, series_title="", season=0, episode=0, progress=lambda downloaded, total: True):
        title = _safe_title(title)
        series_title = _safe_title(series_title, required=False)
        if kind not in KINDS or any(type(n) is not int or n < 0 for n in (season, episode)):
            raise _error("Neplatná kategorie nebo číslo epizody.")
        if kind == "series" and not series_title:
            series_title = title
        with self._locked():
            data = self._manifest()
            selection = self._selection(data)
            data["storage"] = selection
            with _open_source(source) as (stream, total, suffix):
                if _disk_free(selection["path"]) < total + RESERVE_BYTES:
                    raise _error("V úložišti není dostatek volného místa včetně rezervy 128 MiB.")
                directory = self._managed_dir(selection, create=True)
                identifier = uuid.uuid4().hex
                filename = identifier + suffix
                part = os.path.join(directory, identifier + ".part")
                target = os.path.join(directory, filename)
                published = False
                saved = False
                part_created = False
                part_identity = None
                try:
                    if progress(0, total) is False:
                        raise DownloadCancelled()
                    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
                    fd = os.open(part, flags, 0o600)
                    part_created = True
                    initial = os.fstat(fd)
                    part_identity = [initial.st_dev, initial.st_ino]
                    downloaded = 0
                    with os.fdopen(fd, "wb") as out:
                        first = stream.read(min(total, CHUNK_BYTES))
                        if not _looks_like_video(first, suffix):
                            raise _error("Obsah souboru neodpovídá podporovanému videokontejneru.")
                        chunk = first
                        while chunk:
                            if downloaded + len(chunk) > total:
                                raise _error("Velikost staženého souboru neodpovídá oznámené velikosti.")
                            _check_root(selection["path"], selection["identity"])
                            if _disk_free(directory) < len(chunk) + RESERVE_BYTES:
                                raise _error("Během přenosu došlo volné místo.")
                            out.write(chunk)
                            downloaded += len(chunk)
                            if progress(downloaded, total) is False:
                                raise DownloadCancelled()
                            chunk = stream.read(CHUNK_BYTES)
                        if downloaded != total:
                            raise _error("Přenos skončil předčasně; videosoubor nebyl uložen.")
                        out.flush()
                        os.fsync(out.fileno())
                    if self._managed_dir(selection) != directory:
                        raise _error("Úložiště se během přenosu změnilo.")
                    st = os.stat(part, follow_symlinks=False)
                    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size != total
                            or [st.st_dev, st.st_ino] != part_identity):
                        raise _error("Dočasný videosoubor se během přenosu změnil.")
                    if os.path.lexists(target):
                        raise _error("Cílový videosoubor již existuje.")
                    os.replace(part, target)
                    published = True
                    item = {
                        "id": identifier, "title": title, "kind": kind, "series_title": series_title,
                        "season": season, "episode": episode, "storage": selection, "path": target,
                        "size": total, "created": int(time.time()), "file_identity": part_identity,
                    }
                    self._validate_item(item)
                    data["items"].append(item)
                    self._save(data)
                    saved = True
                    return self._public(item)
                except OfflineError:
                    raise
                except (OSError, ValueError, TypeError):
                    raise _error("Stahování se nepodařilo. Zkontrolujte zdroj a úložiště.") from None
                finally:
                    cleanup = target if published and not saved else part if part_created and not published else None
                    if cleanup:
                        try:
                            # Never touch another volume after removal/replacement.
                            if self._managed_dir(selection) == directory:
                                st = os.stat(cleanup, follow_symlinks=False)
                                if stat.S_ISREG(st.st_mode) and [st.st_dev, st.st_ino] == part_identity:
                                    os.unlink(cleanup)
                        except (OSError, OfflineError):
                            pass

    def remove(self, id):
        with self._locked():
            data = self._manifest()
            item = next((x for x in data["items"] if x["id"] == id), None)
            if not item or not self._available(item):
                return False
            # Rename first. If manifest save fails, restore the original video.
            directory = self._managed_dir(item["storage"])
            target = item["path"]
            trash = os.path.join(directory, item["id"] + ".remove-" + uuid.uuid4().hex)
            try:
                os.replace(target, trash)
                data["items"].remove(item)
                try:
                    self._save(data)
                except OfflineError:
                    os.replace(trash, target)
                    raise
                os.unlink(trash)
                return True
            except OfflineError:
                raise
            except OSError:
                raise _error("Offline videosoubor se nepodařilo bezpečně odstranit.") from None

    def _finalize_queue_download(self, selection, identifier, identity, total, suffix,
                                 title, kind, series_title="", season=0, episode=0):
        """Atomically register a fully-written queue part on the same destination volume.

        Deterministic identity makes this safe to replay after a crash between rename
        and manifest save, or after a manifest save before the queue is acknowledged.
        No second copy and no access to the original source.
        """
        title = _safe_title(title)
        series_title = _safe_title(series_title, required=False)
        if (not isinstance(identifier, str) or not ID_RE.fullmatch(identifier)
                or suffix not in EXTENSIONS or not _valid_identity(identity)
                or not _valid_size(total) or kind not in KINDS
                or any(type(n) is not int or n < 0 for n in (season, episode))):
            raise _error("Neplatná evidence dokončené úlohy.")
        self._validate_storage(selection)
        with self._locked():
            data = self._manifest()
            existing = next((x for x in data["items"] if x["id"] == identifier), None)
            if existing:
                if (existing["storage"] != selection or existing["file_identity"] != identity
                        or existing["size"] != total or not self._available(existing)):
                    raise _error("Dokončená úloha neodpovídá evidenci offline videí.")
                return self._public(existing)
            directory = self._managed_dir(selection)
            part = os.path.join(directory, "queue-" + identifier + ".part")
            target = os.path.join(directory, identifier + suffix)
            source = target if os.path.lexists(target) else part
            if source == target and os.path.lexists(part):
                raise _error("Úlohu nelze bezpečně dokončit; existují dvě pracovní kopie.")
            try:
                st = os.stat(source, follow_symlinks=False)
                if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or
                        [st.st_dev, st.st_ino] != identity or st.st_size != total):
                    raise _error("Dokončený videosoubor neodpovídá evidenci úlohy.")
                fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
                with os.fdopen(fd, "rb") as f:
                    checked = os.fstat(f.fileno())
                    if [checked.st_dev, checked.st_ino] != identity or not _looks_like_video(f.read(min(4096, total)), suffix):
                        raise _error("Dokončený videosoubor neprošel kontrolou.")
                if source == part:
                    if os.path.lexists(target):
                        raise _error("Cílový videosoubor již existuje.")
                    os.replace(part, target)
                item = {"id": identifier, "title": title, "kind": kind,
                        "series_title": series_title, "season": season, "episode": episode,
                        "storage": selection, "path": target, "size": total,
                        "created": int(time.time()), "file_identity": identity}
                self._validate_item(item)
                data["items"].append(item)
                try:
                    self._save(data)
                except OfflineError:
                    # If the final path is still ours, restore staging for a retry.
                    st = os.stat(target, follow_symlinks=False)
                    if [st.st_dev, st.st_ino] == identity and not os.path.lexists(part):
                        os.replace(target, part)
                    raise
                return self._public(item)
            except OfflineError:
                raise
            except (OSError, ValueError, TypeError):
                raise _error("Úlohu nelze bezpečně dokončit v offline knihovně.") from None
