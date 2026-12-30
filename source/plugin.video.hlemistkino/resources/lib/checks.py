# -*- coding: utf-8 -*-
"""'Ověřit zdroje': quick health check of every source and key the addon uses."""
import urllib.error
from concurrent.futures import ThreadPoolExecutor

from resources.lib import providers
from resources.lib.catalogs import _get, _tmdb


class _FastShareCheckError(RuntimeError):
    """Internal sanitized phase report; never stores remote payloads."""


def _fastshare(user, password):
    if not user or not password:
        return None  # bez přihlašovacích údajů nejde ověřit
    try:
        account = providers.fastshare_account(user, password)
    except Exception as exc:
        raise _FastShareCheckError("Přihlášení: " + _failure(exc)) from None
    if account["unlimited"]:
        credit = "neomezený účet"
    elif account["credit_mb"] is None:
        credit = "kredit nezjištěn"
    else:
        credit = "kredit %.2f GiB (%d MiB)" % (account["credit_mb"] / 1024, account["credit_mb"])
    # Reuse the authenticated session for the search; no second login.
    prefix = "přihlášení OK, %s; katalog: " % credit
    try:
        res = providers._fastshare_classic("matrix", user, password, auth_hash=account["hash"])
    except Exception as exc:
        raise _FastShareCheckError(prefix + _failure(exc)) from None
    if isinstance(res, providers._FastSharePartial):
        raise _FastShareCheckError(prefix + res.status.detail())
    return prefix + "%d výsledků (přehrání neověřeno)" % len(res)


def _webshare(user, password):
    if not user or not password:
        return None
    try:
        token = providers.webshare_login(user, password)
    except RuntimeError as exc:
        raise PermissionError() from exc
    res = providers.webshare_search("matrix", token)
    if not res:
        raise RuntimeError("hledání nic nevrátilo")
    return "přihlášení OK, %d výsledků" % len(res)



def _hellspy():
    res = providers.hellspy_search("matrix", limit=1, offset=0)
    return "%d výsledků" % len(res)


def _tmdb_key(key):
    _tmdb("configuration", key, {})
    return "klíč je platný"


def _omdb(key):
    import urllib.parse
    data = _get("https://www.omdbapi.com/?i=tt0133093&apikey=" + urllib.parse.quote(key))
    if data.get("Response") != "True":
        if "invalid api key" in str(data.get("Error", "")).lower():
            raise PermissionError()
        raise RuntimeError()
    return "klíč je platný, IMDb %s" % data.get("imdbRating")


def _cinemeta():
    meta = _get("https://v3-cinemeta.strem.io/meta/movie/tt0133093.json").get("meta") or {}
    if not meta.get("imdbRating"):
        raise RuntimeError("odpověď bez hodnocení")
    return "IMDb %s" % meta["imdbRating"]


def _deezer():
    data = _get("https://api.deezer.com/chart/0/albums?limit=1")
    if not data.get("data"):
        raise RuntimeError("prázdná odpověď")
    return "v pořádku"


def _opensubtitles():
    from resources.lib import subtitles
    return subtitles.check_access()


def _failure(exc):
    # Never include remote messages, URLs or credentials in the report.
    if isinstance(exc, _FastShareCheckError):
        return str(exc)
    if isinstance(exc, providers.FastSharePageError):
        return exc.detail()
    if isinstance(exc, providers.FastShareLoginError):
        return providers.FastShareLoginError.messages.get(exc.code, "Chyba přihlášení.")
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (401, 403):
            return "Přístup odmítnut. Ověř účet nebo klíč."
        if exc.code == 429:
            return "Limit požadavků. Zkus to později."
        return "Služba vrátila HTTP %d." % exc.code
    if isinstance(exc, PermissionError):
        return "Přihlášení nebo ověření klíče selhalo."
    if isinstance(exc, (urllib.error.URLError, ConnectionError, TimeoutError)):
        return "Síťová chyba nebo vypršel čas spojení."
    return "Kontrola služby nebo katalogu selhala."


def run_checks(settings):
    jobs = []
    if settings.get("fastshare_enabled") != "false":
        jobs.append(("FastShare", lambda: _fastshare(settings.get("fastshare_user", ""), settings.get("fastshare_pass", ""))))
    if settings.get("webshare_enabled") != "false":
        jobs.append(("WebShare", lambda: _webshare(settings.get("webshare_user", ""), settings.get("webshare_pass", ""))))
    if settings.get("hellspy_enabled") != "false":
        jobs.append(("HellSpy", _hellspy))
    jobs.append(("Cinemeta (IMDb)", _cinemeta))
    jobs.append(("Deezer (hudba)", _deezer))
    jobs.append(("OpenSubtitles.com", _opensubtitles if settings.get("opensubtitles_api_key", "").strip()
                 else (lambda: None)))
    if settings.get("tmdb_api_key", "").strip():
        key = settings["tmdb_api_key"].strip()
        jobs.append(("TMDB klíč", lambda key=key: _tmdb_key(key)))
    else:
        jobs.append(("TMDB klíč", lambda: None))
    if settings.get("omdb_api_key", "").strip():
        key = settings["omdb_api_key"].strip()
        jobs.append(("OMDb klíč", lambda key=key: _omdb(key)))

    def run(job):
        name, fn = job
        try:
            detail = fn()
            return name, (None if detail is None else True), detail or "není zadáno (nepovinné nebo chybí přihlášení v Nastavení)"
        except Exception as exc:
            return name, False, _failure(exc)

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(run, jobs))


def format_report(results):
    lines = []
    for name, ok, detail in results:
        mark = {True: "[COLOR FF3CB371]OK[/COLOR]", False: "[COLOR FFD9232D]CHYBA[/COLOR]", None: "[COLOR FF9E9E9E]-[/COLOR]"}[ok]
        lines.append("%s  %s: %s" % (mark, name, detail))
    return "\n".join(lines)
