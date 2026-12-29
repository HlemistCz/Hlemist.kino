"""Local viewing profiles. Main profile keeps its existing files in place."""
import json
import os
import re
import uuid
from .cache_io import atomic_json
from . import parental

MAIN = "main"
MAX_PROFILES = 8
MAX_ARCHIVED = 32
ID_PATTERN = re.compile(r"[0-9a-f]{32}\Z")
PERSONAL = frozenset(("history.json", "watched.json", "progress.json",
                      "completed.json", "mylist.json", "lastsearch.json", "intro-markers.json",
                      "filter-files-movies.json", "filter-files-series.json",
                      "filter-catalog-movies.json", "filter-catalog-series.json"))


def default_state():
    return {"schema": 1, "active": MAIN,
            "profiles": [{"id": MAIN, "name": "Hlavní"}]}


def load(root):
    try:
        with open(os.path.join(root, "hk-profiles.json"), encoding="utf-8") as stream:
            state = json.load(stream)
    except FileNotFoundError:
        return default_state()
    if not isinstance(state, dict) or state.get("schema") != 1:
        raise ValueError("Invalid profile configuration")
    rows = state.get("profiles")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_PROFILES:
        raise ValueError("Invalid profile list")
    archived = state.get("archived", [])
    if not isinstance(archived, list) or len(archived) > MAX_ARCHIVED:
        raise ValueError("Invalid archive")
    ids = set()
    names = set()
    for row in rows + archived:
        if not isinstance(row, dict):
            raise ValueError("Invalid profile")
        identity, name = row.get("id"), row.get("name")
        if (not isinstance(identity, str) or
                (identity != MAIN and not ID_PATTERN.fullmatch(identity)) or
                identity in ids or not isinstance(name, str) or not name.strip() or
                len(name) > 24 or any(not c.isprintable() or c in "[]" for c in name)):
            raise ValueError("Invalid profile")
        if type(row.get("child", False)) is not bool or (identity == MAIN and row.get("child")):
            raise ValueError("Invalid child profile")
        ids.add(identity)
        if name.casefold() in names:
            raise ValueError("Duplicate profile name")
        names.add(name.casefold())
    active_ids = {row["id"] for row in rows}
    if MAIN not in active_ids or not isinstance(state.get("active"), str) or state["active"] not in active_ids:
        raise ValueError("Unknown active profile")
    if ("parent_pin" in state or any(p.get("child") for p in rows + archived)) and not parental.valid_record(state.get("parent_pin")):
        raise ValueError("Invalid parental configuration")
    return state


def active(root):
    return load(root)["active"]


def directory(root, identity):
    if not isinstance(identity, str) or identity not in {p["id"] for p in load(root)["profiles"]}:
        raise ValueError("Unknown profile")
    directory = root if identity == MAIN else os.path.join(root, "viewers", identity)
    os.makedirs(directory, exist_ok=True)
    return directory


def personal_path(root, identity, name):
    if name not in PERSONAL:
        raise ValueError("Not a personal file")
    return os.path.join(directory(root, identity), name)


def _save(root, state):
    os.makedirs(root, exist_ok=True)
    atomic_json(os.path.join(root, "hk-profiles.json"), state)


def create(root, name, expected, child=False, pin=None):
    state = load(root)
    if state["active"] != expected or is_child(state, expected):
        raise ValueError("Profile changed or restricted")
    if child:
        if "parent_pin" in state:
            _require_pin(root, state, pin)
        else:
            state["parent_pin"] = parental.make_pin(pin)
    name = str(name).strip()
    if (not 1 <= len(name) <= 24 or
            any(not c.isprintable() or c in "[]" for c in name)):
        raise ValueError("Invalid profile name")
    if len(state["profiles"]) >= MAX_PROFILES:
        raise ValueError("Profile limit")
    if any(p["name"].casefold() == name.casefold() for p in state["profiles"] + state.get("archived", [])):
        raise ValueError("Duplicate profile name")
    identity = uuid.uuid4().hex
    os.makedirs(os.path.join(root, "viewers", identity))
    state["profiles"].append({"id": identity, "name": name, "child": bool(child)})
    _save(root, state)
    return identity


def switch(root, identity, expected, pin=None):
    state = load(root)
    if state["active"] != expected or not isinstance(identity, str) or identity not in {p["id"] for p in state["profiles"]}:
        raise ValueError("Profile changed or unknown")
    if is_child(state, expected) and identity != expected:
        _require_pin(root, state, pin)
    state["active"] = identity
    _save(root, state)


def route_allowed(identity, requested, action):
    # Old untagged links are compatible only in the original profile.
    # An untagged home opens the current profile without switching it.
    # Native Kodi Settings actions don't include a viewer token. These two
    # neutral actions load current state and don't accept a target from the URL.
    neutral = requested is None and action in ("profile_manage", "check_sources", "intro_skip")
    return (action in ("", "home") or neutral or requested == identity or
            (identity == MAIN and requested is None))


def is_child(state, identity):
    for row in state["profiles"]:
        if row["id"] == identity:
            return row.get("child", False)
    raise ValueError("Unknown profile")


def _require_pin(root, state, pin):
    record = state.get("parent_pin")
    if not parental.valid_record(record):
        raise ValueError("Missing PIN")
    ok = parental.check_pin(record, pin)
    _save(root, state)
    if not ok:
        raise ValueError("PIN incorrect or temporarily locked")


def _approvals_path(root, identity):
    return os.path.join(directory(root, identity), "kids-approved.json")


def approvals(root, identity):
    state = load(root)
    if not is_child(state, identity):
        raise ValueError("Not a child profile")
    try:
        with open(_approvals_path(root, identity), encoding="utf-8") as f:
            rows = json.load(f)
    except FileNotFoundError:
        return []
    if not isinstance(rows, list) or not all(parental.valid_approval(row) for row in rows):
        raise ValueError("Invalid approvals")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate approval record")
    return rows


def add_approval(root, expected, identity, name, src, pin):
    state = load(root)
    if state["active"] != expected or is_child(state, expected) or not is_child(state, identity):
        raise ValueError("Adult profile required")
    _require_pin(root, state, pin)
    row = parental.approval(name, src)
    rows = approvals(root, identity)
    if any(r["src"] == src for r in rows):
        return
    if len(rows) >= 500:
        raise ValueError("Approval limit")
    atomic_json(_approvals_path(root, identity), rows + [row])


def remove_approval(root, expected, identity, approval_id, pin):
    state = load(root)
    if state["active"] != expected or is_child(state, expected) or not is_child(state, identity):
        raise ValueError("Adult profile required")
    _require_pin(root, state, pin)
    rows = approvals(root, identity)
    atomic_json(_approvals_path(root, identity), [r for r in rows if r["id"] != approval_id])


def approved_play(root, identity, approval_id):
    """Never use source URLs or names from the child's request."""
    state = load(root)
    if state["active"] != identity or not is_child(state, identity):
        raise ValueError("Child profile required")
    row = next((r for r in approvals(root, identity) if r["id"] == approval_id), None)
    if row is None:
        raise ValueError("File not approved")
    return {"src": row["src"], "name": row["name"], "section": "kids", "resume": "1"}


def _admin_state(root, expected, pin):
    state = load(root)
    if state["active"] != expected or is_child(state, expected):
        raise ValueError("Adult profile required")
    if "parent_pin" in state:
        _require_pin(root, state, pin)
    return state


def rename(root, expected, identity, name, pin=None):
    state = _admin_state(root, expected, pin)
    name = str(name).strip()
    if not 1 <= len(name) <= 24 or any(not c.isprintable() or c in "[]" for c in name):
        raise ValueError("Invalid name")
    rows = state["profiles"] + state.get("archived", [])
    row = next((p for p in state["profiles"] if p["id"] == identity), None)
    if row is None or any(p["id"] != identity and p["name"].casefold() == name.casefold() for p in rows):
        raise ValueError("Unknown or duplicate name")
    row["name"] = name
    _save(root, state)


def archive(root, expected, identity, pin=None):
    """Remove a nonactive profile from the chooser without deleting any files."""
    state = _admin_state(root, expected, pin)
    if identity in (MAIN, expected):
        raise ValueError("Main or active profile cannot be archived")
    rows = state.setdefault("archived", [])
    if len(rows) >= MAX_ARCHIVED:
        raise ValueError("Archive limit")
    row = next((p for p in state["profiles"] if p["id"] == identity), None)
    if row is None:
        raise ValueError("Unknown profile")
    state["profiles"].remove(row)
    rows.append(row)
    _save(root, state)


def restore(root, expected, identity, pin=None):
    state = _admin_state(root, expected, pin)
    if len(state["profiles"]) >= MAX_PROFILES:
        raise ValueError("Profile limit")
    rows = state.get("archived", [])
    row = next((p for p in rows if p["id"] == identity), None)
    if row is None:
        raise ValueError("Unknown archive")
    rows.remove(row)
    state["profiles"].append(row)
    _save(root, state)


def change_pin(root, expected, old_pin, new_pin):
    if not parental.valid_pin(new_pin):
        raise ValueError("Invalid new PIN")
    state = load(root)
    if state["active"] != expected or is_child(state, expected) or "parent_pin" not in state:
        raise ValueError("Adult profile and existing PIN required")
    _require_pin(root, state, old_pin)
    state["parent_pin"] = parental.make_pin(new_pin)
    _save(root, state)
