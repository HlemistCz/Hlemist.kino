"""Local, non-destructive version transitions and bounded backups."""
import json
import os
import shutil
import tempfile
from .cache_io import atomic_json
from .updates import version_key
from . import profile_backup
from .news_lock import locked

FILES = ('history.json', 'watched.json', 'progress.json', 'completed.json', 'mylist.json', 'lastsearch.json', 'setup_state.json', 'filter-files-movies.json', 'filter-files-series.json', 'filter-catalog-movies.json', 'filter-catalog-series.json')


def _state(profile):
    try:
        with open(os.path.join(profile, 'lifecycle.json'), encoding='utf-8') as stream:
            state = json.load(stream)
        return state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        return {}


def notice_pending(profile, version):
    state = _state(profile)
    return state.get('version') == version and state.get('notice_pending') is True


def acknowledge_notice(profile, version):
    state = _state(profile)
    if state.get('version') == version and state.pop('notice_pending', False):
        atomic_json(os.path.join(profile, 'lifecycle.json'), state)


def prepare(profile, version):
    os.makedirs(profile, exist_ok=True)
    with locked(os.path.join(profile, ".profile-change.lock")) as acquired:
        if not acquired:
            return False
        return _prepare_locked(profile, version)


def _prepare_locked(profile, version):
    marker = os.path.join(profile, 'lifecycle.json')
    old = _state(profile)
    if old.get('version') == version:
        return False
    # A verified complete profile archive is saved before marking an upgrade.
    profile_backup.create(profile, version, automatic=True)
    # Preserve the older root-only snapshot for backwards compatibility.
    backup = os.path.join(profile, 'lifecycle-backup')
    os.makedirs(backup, exist_ok=True)
    for name in FILES:
        source = os.path.join(profile, name)
        if os.path.islink(source) or not os.path.isfile(source):
            continue
        fd, temp = tempfile.mkstemp(prefix='.snapshot-', dir=backup)
        os.close(fd)
        try:
            shutil.copyfile(source, temp)
            os.replace(temp, os.path.join(backup, name))
        finally:
            if os.path.exists(temp):
                os.unlink(temp)
    previous = old.get('version', '')
    state = {'version': version, 'previous': previous, 'schema': 1}
    try:
        if previous and version_key(version) > version_key(previous):
            state['notice_pending'] = True
    except (TypeError, ValueError):
        pass
    atomic_json(marker, state)
    return True
