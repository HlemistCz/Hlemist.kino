"""Private, bounded local profile snapshots. Never exports provider settings.

The roster includes salted parental PIN verification data, and history may
contain private media identifiers. These archives must remain private.
"""
import datetime
import hashlib
import json
import os
import re
import tempfile
import uuid
import zipfile

from . import profiles, profile_rows
from .offline_store import OfflineStore, OfflineError
from .offline_queue import OfflineQueue, ACTIVE
from .offline_library import OfflineLibrary, _regular_read, _poster_bytes

FOLDER = "profile-backups"
AUTO_KEEP = 3
OFFLINE_FILES = ("offline-index.json", "offline-library.json", "offline-queue.json")
MAX_FILE = 16 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
AUTO_NAME = re.compile(r"auto-\d{8}T\d{12}Z-[0-9a-f]{12}\.zip\Z")


def _safe_path(root, relative):
    if any(part in ("", ".", "..") or "\\" in part for part in relative.split("/")):
        raise ValueError("Unsafe backup path")
    path = os.path.join(root, *relative.split("/"))
    # Reject symlinks, including symlinked viewer directories.
    if os.path.realpath(path) != os.path.abspath(path):
        raise ValueError("Unsafe backup path")
    return path


def _payload(root, relative):
    path = _safe_path(root, relative)
    if not os.path.isfile(path):
        if os.path.exists(path):
            raise ValueError("Not a regular profile file")
        return None
    with open(path, "rb") as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise ValueError("Profile data exceeds backup size limit")
    json.loads(raw.decode("utf-8"))
    return raw


def _json_bytes(data):
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(raw) > MAX_FILE:
        raise ValueError("Profile data exceeds backup size limit")
    return raw


def _offline_snapshot(root, identity, prefix, add, interrupted, omitted_posters):
    """Snapshot one adult's journals without reading any video or source.

    Lock order follows the worker (worker -> queue -> store). Library writes
    do not acquire the store's exclusive lock, and locks are nonblocking
    except the bounded journal guard. Never wait for a long-running download.
    """
    directory = _safe_path(root, prefix.rstrip("/")) if prefix else root
    paths = {name: _safe_path(root, prefix + name) for name in OFFLINE_FILES}
    if not os.path.isdir(directory):
        if os.path.lexists(directory):
            raise ValueError("Invalid offline profile directory")
        return
    store = OfflineStore(paths["offline-index.json"], root)
    queue = OfflineQueue(paths["offline-queue.json"], store)
    library = OfflineLibrary(paths["offline-library.json"], store, profile_id=identity)
    try:
        with queue._worker._locked(), queue._guard(), library._lock(), store._locked():
            # Refuse non-regular or hard-linked journals even if an older
            # journal reader accepts them. Private copies stay inside profile.
            present = {name for name, path in paths.items() if os.path.lexists(path)}
            for name in present:
                _regular_read(paths[name], MAX_FILE)
            index = store._manifest()
            metadata = library._read()
            jobs = queue._read()
            items = {item["id"]: item for item in index["items"]}
            if "offline-index.json" in present:
                add(prefix + "offline-index.json", _json_bytes(index))
            if "offline-library.json" in present:
                # A crash between removing a video and its metadata can
                # leave orphan rows; never carry those into the snapshot.
                metadata["rows"] = {key: row for key, row in metadata["rows"].items() if key in items}
                metadata["ticket"] = None  # never replay a transient playback command
                for key, row in metadata["rows"].items():
                    if not row["poster"]:
                        continue
                    relative = prefix + "offline-posters/" + row["poster"]
                    path = _safe_path(root, relative)
                    try:
                        image, _ = _poster_bytes(path)
                        valid = hashlib.sha256(image).hexdigest() == row["poster_hash"]
                    except OfflineError:
                        valid = False
                    if not valid:
                        omitted_posters.append(relative)
                        row["poster"], row["poster_hash"] = "", ""
                        continue
                    add(relative, image)
                add(prefix + "offline-library.json", _json_bytes(metadata))
            if "offline-queue.json" in present:
                for job in jobs["jobs"]:
                    # Preserve evidence that a download was pending, but do
                    # not preserve a source URL/path or an active transaction.
                    # Never let restored cancellation delete a live part.
                    item = items.get(job["id"])
                    if (job["state"] in ACTIVE and item is not None
                            and job["total"] == job["done"] == item["size"]
                            and job["part_identity"] == item["file_identity"]):
                        job["state"] = "completed"
                    if job["state"] in ACTIVE:
                        interrupted.append({"profile": identity, "id": job["id"],
                                            "state": job["state"], "done": job["done"],
                                            "total": job["total"]})
                        job.update(state="cancelled", error="Obnovena záloha; zdroj přidejte znovu.",
                                   digest=hashlib.sha256(("backup:" + job["id"]).encode("ascii")).hexdigest())
                    if job["state"] == "cancelled":
                        job.update(done=0, total=0, selection=None, suffix="", part_identity=None)
                    # Validators and local fingerprints are not useful after
                    # restore and may contain information about the source.
                    job.update(source=None, validator=None, local_identity=None, speed=0,
                               eta=None, retry_at=0, retries=0)
                    queue._validate(job)
                add(prefix + "offline-queue.json", _json_bytes(jobs))
    except OfflineError:
        raise ValueError("Offline zálohu nelze bezpečně vytvořit; ukončete stahování a zkuste znovu.") from None


def create(root, version, automatic=False):
    """Call while holding the profile-change lock (no restore or remote upload)."""
    root = os.path.realpath(root)
    state = profiles.load(root)
    _safe_path(root, "hk-profiles.json")
    rows = state["profiles"] + state.get("archived", [])
    # Keep only schema-defined roster and PIN verifier fields.
    roster = {"schema": 1, "active": state["active"]}
    for key in ("profiles", "archived"):
        roster[key] = [{k: row[k] for k in ("id", "name", "child") if k in row}
                       for row in state.get(key, [])]
    if "parent_pin" in state:
        roster["parent_pin"] = {k: state["parent_pin"][k]
                                for k in ("salt", "digest", "failures", "locked_until")}
    entries = {"hk-profiles.json": json.dumps(roster, ensure_ascii=False).encode("utf-8")}
    expected = ["setup_state.json"]
    offline_profiles = []
    playback_profiles = []
    for row in rows:
        identity = row["id"]
        prefix = "" if identity == profiles.MAIN else "viewers/" + identity + "/"
        expected.extend(prefix + name for name in sorted(profiles.PERSONAL))
        playback_profiles.append(prefix)
        if row.get("child"):
            expected.append(prefix + "kids-approved.json")
        else:
            offline_profiles.append((identity, prefix))
    total = sum(len(v) for v in entries.values())

    def add(relative, raw):
        nonlocal total
        total += len(raw)
        if total > MAX_TOTAL:
            raise ValueError("Backup size limit")
        entries[relative] = raw

    playback_paths = set()
    for prefix in playback_profiles:
        names = [prefix + name for name in ("progress.json", "completed.json")]
        playback_paths.update(names)
        directory = _safe_path(root, prefix.rstrip("/")) if prefix else root
        for name in names:
            _safe_path(root, name)
        pair = profile_rows.playback_snapshot(directory, preserve_absence=True)
        for name, rows in zip(names, pair):
            if rows is not None:
                add(name, _json_bytes(rows))
    for relative in expected:
        if relative in playback_paths:
            continue
        raw = _payload(root, relative)
        if raw is not None:
            add(relative, raw)
    interrupted, omitted_posters = [], []
    for identity, prefix in offline_profiles:
        _offline_snapshot(root, identity, prefix, add, interrupted, omitted_posters)
        expected.extend(prefix + name for name in OFFLINE_FILES)
    # Manifest lists absent managed files too, to support exact offline restoration.
    stamp = datetime.datetime.now(datetime.timezone.utc)
    manifest = {"schema": 1, "version": str(version), "created_utc": stamp.isoformat(),
                "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in entries.items()},
                "absent": sorted(set(expected) - set(entries)),
                "offline_interrupted": interrupted, "offline_omitted_posters": omitted_posters}
    add("snapshot-manifest.json", _json_bytes(manifest))
    folder = _safe_path(root, FOLDER)
    os.makedirs(folder, exist_ok=True)
    tag = stamp.strftime("%Y%m%dT%H%M%S%fZ")
    name = ("auto-" if automatic else "manual-") + tag + "-" + uuid.uuid4().hex[:12] + ".zip"
    target = os.path.join(folder, name)
    fd, temporary = tempfile.mkstemp(prefix=".snapshot-", suffix=".tmp", dir=folder)
    os.close(fd)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for relative, raw in sorted(entries.items()):
                archive.writestr(relative, raw)
        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip() is not None or set(archive.namelist()) != set(entries):
                raise ValueError("Snapshot integrity check failed")
            for relative, digest in manifest["files"].items():
                if hashlib.sha256(archive.read(relative)).hexdigest() != digest:
                    raise ValueError("Snapshot checksum mismatch")
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    # Do not delete manual snapshots or unrelated files.
    if automatic:
        names = sorted((n for n in os.listdir(folder) if AUTO_NAME.fullmatch(n)), reverse=True)
        for old in names[AUTO_KEEP:]:
            path = os.path.join(folder, old)
            if os.path.isfile(path) and not os.path.islink(path):
                try:
                    os.unlink(path)
                except OSError:
                    pass
    return target
