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

from . import profiles

FOLDER = "profile-backups"
AUTO_KEEP = 3
MAX_FILE = 16 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
AUTO_NAME = re.compile(r"auto-\d{8}T\d{12}Z-[0-9a-f]{12}\.zip\Z")


def _safe_path(root, relative):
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
    for row in rows:
        identity = row["id"]
        prefix = "" if identity == profiles.MAIN else "viewers/" + identity + "/"
        expected.extend(prefix + name for name in sorted(profiles.PERSONAL))
        if row.get("child"):
            expected.append(prefix + "kids-approved.json")
    total = sum(len(v) for v in entries.values())
    for relative in expected:
        raw = _payload(root, relative)
        if raw is not None:
            total += len(raw)
            if total > MAX_TOTAL:
                raise ValueError("Backup size limit")
            entries[relative] = raw
    # Manifest lists absent managed files too, to support exact offline restoration.
    stamp = datetime.datetime.now(datetime.timezone.utc)
    manifest = {"schema": 1, "version": str(version), "created_utc": stamp.isoformat(),
                "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in entries.items()},
                "absent": sorted(set(expected) - set(entries))}
    entries["snapshot-manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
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
