"""PIN hashing and strictly selected child playback sources. Local HK policy only."""
import hashlib
import hmac
import re
import secrets
import time
import uuid

ITERATIONS = 240000
MAX_FAILURES = 5
LOCK_SECONDS = 300
SRC = re.compile(r"(?:webshare://[A-Za-z0-9_-]{1,128}|hellspy://[0-9]{1,24}/[A-Za-z0-9]{1,128})\Z")
HEX32 = re.compile(r"[0-9a-f]{32}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
CHILD_ROUTES = frozenset(("", "home", "kids_play", "kids_exit"))


def valid_pin(pin):
    return isinstance(pin, str) and bool(re.fullmatch(r"[0-9]{6}", pin))


def _digest(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode("ascii"), bytes.fromhex(salt), ITERATIONS).hex()


def make_pin(pin):
    if not valid_pin(pin):
        raise ValueError("PIN must contain six digits")
    salt = secrets.token_hex(16)
    return dict(salt=salt, digest=_digest(pin, salt), failures=0, locked_until=0)


def valid_record(record):
    return (isinstance(record, dict) and isinstance(record.get("salt"), str)
            and HEX32.fullmatch(record["salt"]) is not None
            and isinstance(record.get("digest"), str)
            and HEX64.fullmatch(record["digest"]) is not None
            and type(record.get("failures")) is int and 0 <= record["failures"] < MAX_FAILURES
            and type(record.get("locked_until")) in (int, float)
            and 0 <= record["locked_until"] < 10**12)


def check_pin(record, pin, now=None):
    """Update persistent attempt state, including in the wrong-PIN case."""
    if not valid_record(record):
        return False
    now = time.time() if now is None else now
    if now < record["locked_until"]:
        return False
    if valid_pin(pin) and hmac.compare_digest(_digest(pin, record["salt"]), record["digest"]):
        record.update(failures=0, locked_until=0)
        return True
    failures = record["failures"] + 1
    if failures >= MAX_FAILURES:
        record.update(failures=0, locked_until=now + LOCK_SECONDS)
    else:
        record.update(failures=failures, locked_until=0)
    return False


def source_allowed(src):
    return isinstance(src, str) and SRC.fullmatch(src) is not None


def approval(name, src):
    if not source_allowed(src):
        raise ValueError("Only stable provider file identifiers are accepted")
    name = str(name).strip()
    if not name or len(name) > 250 or any(not c.isprintable() for c in name):
        raise ValueError("Invalid title")
    # Strip Kodi markup from externally sourced names.
    name = name.replace("[", "(").replace("]", ")")
    return {"id": uuid.uuid4().hex, "name": name, "src": src}


def valid_approval(row):
    return (isinstance(row, dict) and isinstance(row.get("id"), str)
            and HEX32.fullmatch(row["id"]) is not None
            and source_allowed(row.get("src")) and isinstance(row.get("name"), str)
            and 0 < len(row["name"]) <= 250 and all(c.isprintable() and c not in "[]" for c in row["name"]))


def child_route(action):
    return action in CHILD_ROUTES
