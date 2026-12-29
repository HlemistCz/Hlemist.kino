# -*- coding: utf-8 -*-
"""Experimental local metadata index, independent of user history and Kodi DB.

Only an explicitly authorized metadata snapshot may be passed to this module.
The caller owns source authorization, profile separation and source completeness.
No network, media files, credential storage, playback or Kodi settings access.
"""
import contextlib
import datetime
import re
import sqlite3
import unicodedata

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z")
_KINDS = ("movies", "series")
_MAX_ROWS = 100000
_MAX_ALIASES = 12


class CatalogIndexError(ValueError):
    pass


def _identifier(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise CatalogIndexError("Neplatný identifikátor metadat.")
    return value


def _text(value, required=False):
    if value is None and not required:
        return ""
    if not isinstance(value, str) or len(value) > 512:
        raise CatalogIndexError("Neplatný text metadat.")
    # Reject invalid Unicode and control characters before reaching SQLite.
    if any(unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise CatalogIndexError("Neplatný znak v metadatech.")
    value = value.strip()
    if required and not value:
        raise CatalogIndexError("Chybí název.")
    return value


def normalized(value):
    value = _text(value).casefold()
    value = unicodedata.normalize("NFKD", value)
    return " ".join("".join(c if c.isalnum() else " " if not unicodedata.combining(c) else ""
                            for c in value).split())


def bucket(title):
    key = normalized(title)
    return ("0-9" if key and "0" <= key[0] <= "9" else
            key[0].upper() if key and "a" <= key[0] <= "z" else "#")


def _row(raw):
    if not isinstance(raw, dict):
        raise CatalogIndexError("Neplatná položka metadat.")
    source = _identifier(raw.get("source"))
    identity = _identifier(raw.get("id"))
    title = _text(raw.get("title"), required=True)
    original = _text(raw.get("original_title"))
    year = raw.get("year")
    if year is not None and (type(year) is not int or not 1800 <= year <= 2200):
        raise CatalogIndexError("Neplatný rok.")
    aliases = raw.get("aliases", [])
    if not isinstance(aliases, (tuple, list)) or len(aliases) > _MAX_ALIASES:
        raise CatalogIndexError("Neplatné alternativní názvy.")
    names = {normalized(_text(a)) for a in aliases}
    title_key, original_key = normalized(title), normalized(original)
    names.update((title_key, original_key))
    # Keep both the literal original and the article-free alternative. Only
    # infer English articles on a distinct original title, never on a Czech
    # display title beginning with the conjunction A.
    article = re.fullmatch(r"(?:the|an|a) (.+)", original_key)
    if article and original_key != title_key:
        names.add(article.group(1))
    names.discard("")
    return source, identity, title, original, year, normalized(title), bucket(title), sorted(names)


class CatalogIndex:
    """One disposable SQLite cache. Scope is an opaque nonsecret profile/snapshot key."""
    def __init__(self, path):
        self.path = path

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=3)
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
        finally:
            conn.close()

    def initialize(self):
        with self._connect() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == 2:
                return
            if version != 0 or conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' LIMIT 1").fetchone():
                raise CatalogIndexError("Neznámá databáze katalogu; nebyla změněna.")
            conn.executescript("""
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS snapshots (
                    scope TEXT NOT NULL, kind TEXT NOT NULL, refreshed TEXT NOT NULL,
                    count INTEGER NOT NULL, revision INTEGER NOT NULL, PRIMARY KEY(scope, kind));
                CREATE TABLE IF NOT EXISTS titles (
                    scope TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL, external_id TEXT NOT NULL,
                    title TEXT NOT NULL, original_title TEXT NOT NULL, year INTEGER, sort_key TEXT NOT NULL,
                    initial TEXT NOT NULL, first_seen TEXT NOT NULL, new_item INTEGER NOT NULL,
                    PRIMARY KEY(scope,kind,source,external_id));
                CREATE INDEX IF NOT EXISTS titles_initial ON titles(scope,kind,initial,sort_key,source,external_id);
                CREATE INDEX IF NOT EXISTS titles_sort ON titles(scope,kind,sort_key,source,external_id);
                CREATE TABLE IF NOT EXISTS aliases (
                    scope TEXT NOT NULL, kind TEXT NOT NULL, source TEXT NOT NULL, external_id TEXT NOT NULL, name TEXT NOT NULL,
                    PRIMARY KEY(scope,kind,source,external_id,name),
                    FOREIGN KEY(scope,kind,source,external_id) REFERENCES titles(scope,kind,source,external_id) ON DELETE CASCADE);
                CREATE INDEX IF NOT EXISTS aliases_name ON aliases(scope,kind,name,source,external_id);
                CREATE TABLE IF NOT EXISTS facets (
                    scope TEXT, kind TEXT, source TEXT, external_id TEXT, field TEXT, value TEXT,
                    PRIMARY KEY(scope,kind,source,external_id,field,value),
                    FOREIGN KEY(scope,kind,source,external_id) REFERENCES titles(scope,kind,source,external_id) ON DELETE CASCADE);
                CREATE INDEX IF NOT EXISTS facet_values ON facets(scope,kind,field,value);
                PRAGMA user_version=2;
                COMMIT;
            """)

    @staticmethod
    def _scope(scope, kind):
        _identifier(scope)
        if kind not in _KINDS:
            raise CatalogIndexError("Neplatný typ katalogu.")
        return scope, kind

    def replace_snapshot(self, scope, kind, records, *, complete, expected_revision, cancel=None, progress=None, now=None):
        """Commit a complete authorized snapshot, or preserve the previous one.

        Source fetches must already be complete; no fetching inside the transaction.
        Pass the revision observed before fetching to prevent stale overwrites.
        Callback failures, malformed rows, cancellation and process death roll back.
        Initial import is not counted as new titles; later first observations are.
        """
        scope, kind = self._scope(scope, kind)
        if complete is not True:
            raise CatalogIndexError("Neúplný katalog nelze zveřejnit.")
        if expected_revision is not None and (type(expected_revision) is not int or expected_revision < 1):
            raise CatalogIndexError("Neplatná revize katalogu.")
        stamp = now or datetime.date.today()
        if type(stamp) is not datetime.date:
            raise CatalogIndexError("Neplatné datum indexace.")
        stamp = stamp.isoformat()
        self.initialize()
        with self._connect() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            prior = conn.execute("SELECT revision FROM snapshots WHERE scope=? AND kind=?", (scope, kind)).fetchone()
            revision = prior[0] if prior else None
            if revision != expected_revision:
                raise CatalogIndexError("Katalog mezitím aktualizován; starší snímek odmítnut.")
            old = {(a,b):(c,d) for a,b,c,d in conn.execute(
                "SELECT source,external_id,first_seen,new_item FROM titles WHERE scope=? AND kind=?", (scope, kind))}
            conn.execute("DELETE FROM titles WHERE scope=? AND kind=?", (scope, kind))
            count = 0
            for raw in records:
                if cancel and cancel():
                    raise CatalogIndexError("Aktualizace zrušena; původní katalog zachován.")
                if count >= _MAX_ROWS:
                    raise CatalogIndexError("Překročen limit katalogu.")
                src, eid, title, original, year, key, initial, aliases = _row(raw)
                seen, new = old.get((src, eid), (stamp, int(bool(prior))))
                try:
                    conn.execute("INSERT INTO titles VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                 (scope, kind, src, eid, title, original, year, key, initial, seen, new))
                except sqlite3.IntegrityError:
                    raise CatalogIndexError("Duplicitní identifikátor v katalogu.") from None
                conn.executemany("INSERT INTO aliases VALUES(?,?,?,?,?)",
                                 [(scope, kind, src, eid, a) for a in aliases])
                for field in ("genres", "languages", "audio_languages", "subtitle_languages", "qualities"):
                    values = raw.get(field, [])
                    if not isinstance(values, list) or len(values) > 64:
                        raise CatalogIndexError("Neplatná metadata filtru.")
                    conn.executemany("INSERT INTO facets VALUES(?,?,?,?,?,?)",
                                     [(scope, kind, src, eid, field, v)
                                      for v in {_text(v, True) for v in values}])
                count += 1
                if progress and count % 250 == 0:
                    progress(count)
            if cancel and cancel():
                raise CatalogIndexError("Aktualizace zrušena; původní katalog zachován.")
            if progress:
                progress(count)
            # Recheck after the final callback before committing.
            if cancel and cancel():
                raise CatalogIndexError("Aktualizace zrušena; původní katalog zachován.")
            conn.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?)", (scope,kind,stamp,count,(revision or 0)+1))
            return count

    def status(self, scope, kind):
        scope, kind = self._scope(scope, kind)
        self.initialize()
        with self._connect() as conn:
            row = conn.execute("SELECT refreshed,count,revision FROM snapshots WHERE scope=? AND kind=?", (scope,kind)).fetchone()
            return dict(refreshed=row[0], count=row[1], revision=row[2]) if row else None

    def browse(self, scope, kind, *, initial=None, query=None, year=None, genre=None, language=None,
               audio=None, subtitle=None, quality=None, page=1, size=50):
        """Filter the entire committed snapshot, then paginate; no external lookup."""
        scope, kind = self._scope(scope, kind)
        if type(page) is not int or not 1 <= page <= 100000 or type(size) is not int or not 1 <= size <= 100:
            raise CatalogIndexError("Neplatná stránka.")
        where, params = ["t.scope=?", "t.kind=?"], [scope, kind]
        cte, join, prefix_params, sort = "", "", [], "t.sort_key,t.source,t.external_id"
        source = "titles t"
        if initial is not None:
            if not isinstance(initial, str) or initial not in tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ#") + ("0-9",):
                raise CatalogIndexError("Neplatné počáteční písmeno.")
            if initial == "#":
                # Other scripts and display titles with no alphanumeric key.
                cte = ("WITH matched AS (SELECT scope,kind,source,external_id,MIN(name) AS match_key FROM aliases "
                       "WHERE scope=? AND kind=? AND (name<? OR (name>=? AND name<?) OR name>=?) "
                       "GROUP BY scope,kind,source,external_id) ")
                prefix_params = [scope,kind,"0",":","a","{"]
                join = " LEFT JOIN matched m ON m.scope=t.scope AND m.kind=t.kind AND m.source=t.source AND m.external_id=t.external_id "
                where.append("(m.match_key IS NOT NULL OR t.sort_key='')")
                sort = "COALESCE(m.match_key,t.sort_key),t.sort_key,t.source,t.external_id"
            else:
                low, high = ("0", ":") if initial == "0-9" else (initial.lower(), chr(ord(initial.lower())+1))
                # Stream the existing alias-name index in display order. A
                # lower matching alias with the same identity suppresses only
                # duplicates in this letter. No materialization of the entire
                # letter before the LIMIT; preserves old v2 caches unchanged.
                source = "aliases a INDEXED BY aliases_name"
                join = " JOIN titles t ON t.scope=a.scope AND t.kind=a.kind AND t.source=a.source AND t.external_id=a.external_id "
                where += ["a.scope=?", "a.kind=?", "a.name>=?", "a.name<?",
                          "NOT EXISTS (SELECT 1 FROM aliases b WHERE b.scope=a.scope AND b.kind=a.kind "
                          "AND b.source=a.source AND b.external_id=a.external_id AND b.name>=? AND b.name<a.name)"]
                params += [scope,kind,low,high,low]
                sort = "a.name,a.source,a.external_id"
        if year is not None:
            if type(year) is not int or not 1800 <= year <= 2200:
                raise CatalogIndexError("Neplatný rok.")
            where.append("t.year=?"); params.append(year)
        for field, value in (("genres", genre), ("languages", language), ("audio_languages", audio),
                             ("subtitle_languages", subtitle), ("qualities", quality)):
            if value is not None:
                where.append("EXISTS (SELECT 1 FROM facets f WHERE f.scope=t.scope AND f.kind=t.kind "
                             "AND f.source=t.source AND f.external_id=t.external_id AND f.field=? AND f.value=?)")
                params.extend((field, _text(value, True)))
        if query is not None:
            key = normalized(query)
            if not key:
                return [], False
            where.append("EXISTS (SELECT 1 FROM aliases a WHERE a.scope=t.scope AND a.kind=t.kind "
                         "AND a.source=t.source AND a.external_id=t.external_id AND instr(a.name,?)>0)")
            params.append(key)
        self.initialize()
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(cte + "SELECT t.source,t.external_id AS id,t.title,t.original_title,t.year,t.first_seen,t.new_item "
                                "FROM " + source + join + " WHERE " + " AND ".join(where) +
                                " ORDER BY " + sort + " LIMIT ? OFFSET ?",
                                prefix_params + params + [size+1,(page-1)*size]).fetchall()
            return [dict(r) for r in rows[:size]], len(rows)>size

    def options(self, scope, kind, field):
        self._scope(scope, kind)
        self.initialize()
        with self._connect() as conn:
            return [r[0] for r in conn.execute(
                "SELECT DISTINCT value FROM facets WHERE scope=? AND kind=? AND field=? ORDER BY value",
                (scope, kind, field))]
