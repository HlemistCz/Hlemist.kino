"""Opt-in local Kodi library links. No media paths, provider URLs or credentials."""
import hashlib
import os
import stat
import tempfile
import xml.etree.ElementTree as ET

from .offline_store import ID_RE, OfflineError, _safe_dir_component


def folder(viewer):
    if viewer != "main" and not ID_RE.fullmatch(viewer):
        raise OfflineError("Neplatný profil.")
    return "HK-" + viewer


def _write(directory, name, data):
    path = os.path.join(directory, name)
    if os.path.lexists(path):
        if not stat.S_ISREG(os.lstat(path).st_mode):
            raise OfflineError("Neplatná cesta exportu.")
        with open(path, "rb") as old:
            content = old.read(len(data) + 1)
        if content == data:
            return
        if not content.startswith(b"<!-- HK library -->"):
            raise OfflineError("Cílový soubor nepatří exportu HK. Nebyl přepsán.")
    fd, tmp = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _nfo(tag, **fields):
    node = ET.Element(tag)
    for field, value in fields.items():
        if value is not None and value != "":
            ET.SubElement(node, field).text = str(value)
    return b"<!-- HK library -->\n" + ET.tostring(node, encoding="utf-8", xml_declaration=False)


def export(profile_root, rows, library, current):
    viewer = library.profile_id
    if not current():
        raise OfflineError("Profil se změnil.")
    base = _safe_dir_component(os.path.realpath(profile_root), folder(viewer), True)
    movies = _safe_dir_component(base, "Filmy", True)
    shows = _safe_dir_component(base, "Serialy", True)
    count = skipped = 0
    for row in rows:
        identity = row["id"]
        if not ID_RE.fullmatch(identity) or row["kind"] not in ("movies", "series"):
            raise OfflineError("Neplatná položka knihovny.")
        if not row.get("available"):
            skipped += 1
            continue
        meta = library.metadata(identity)
        if not current():
            raise OfflineError("Profil se změnil. Export zastaven.")
        info = dict(title=meta.get("title") or row["title"], plot=meta.get("plot"))
        directory, stem, tag = movies, identity, "movie"
        if row["kind"] == "series":
            show = row.get("series_title") or row["title"]
            key = hashlib.sha256(show.encode("utf-8")).hexdigest()[:24]
            directory = _safe_dir_component(shows, key, True)
            _write(directory, "tvshow.nfo", _nfo("tvshow", title=show))
            tag = "episodedetails"
            info.update(showtitle=show, season=row["season"], episode=row["episode"])
            stem = "S%02dE%02d-%s" % (row["season"], row["episode"], identity)
        elif meta.get("year"):
            info["year"] = meta["year"]
        link = "plugin://plugin.video.hlemistkino/?action=offline_play&id=%s&_viewer=%s" % (identity, viewer)
        _write(directory, stem + ".nfo", _nfo(tag, **info))
        _write(directory, stem + ".strm", (link + "\n").encode("ascii"))
        count += 1
    return count, skipped
