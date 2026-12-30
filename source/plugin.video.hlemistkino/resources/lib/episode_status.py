"""Episode counts do not prove playback. Only a recent successful media probe proves access."""
import hashlib
import json
import time


def scope_id(viewer, settings):
    identity = [viewer] + [str(settings.get(key) or "") for key in (
        "webshare_enabled", "fastshare_enabled", "hellspy_enabled",
        "webshare_user", "webshare_token", "fastshare_user")]
    return hashlib.sha256(json.dumps(identity).encode()).hexdigest()


def confirmed(links, probes, scope):
    now = time.time()
    verified = {}
    for number, keys in links.items():
        if not (isinstance(number, str) and number.isascii() and number.isdigit()
                and len(number) <= 4 and isinstance(keys, list)):
            continue
        for key in set(k for k in keys if isinstance(k,str)):
            row = probes.get(key)
            if (isinstance(row, dict) and row.get("access_scope") == scope and row.get("container")
                    and type(row.get("t")) in (float,int) and 0 <= now-row["t"] < 900):
                n = int(number)
                verified[n] = verified.get(n, 0) + 1
    return verified
