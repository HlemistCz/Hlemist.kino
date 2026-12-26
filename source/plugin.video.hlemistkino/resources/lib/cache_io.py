"""Bounded, atomic local JSON cache storage."""
import json
import os
import tempfile
import time


def prune(data, ttl, limit, now=None):
    now = time.time() if now is None else now
    if not isinstance(data, dict):
        return {}
    valid = []
    for key, value in data.items():
        if not isinstance(value, dict):
            continue
        stamp = value.get('t', 0)
        if isinstance(stamp, (int, float)) and 0 <= now - stamp < ttl:
            valid.append((key, value))
    return dict(sorted(valid, key=lambda pair: pair[1]['t'], reverse=True)[:limit])


def atomic_json(path, data):
    fd, temp = tempfile.mkstemp(prefix='.cache-', dir=os.path.dirname(path) or '.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
