"""Non-authenticated ČSFD search handoff for a completed catalogue title."""
import re
import urllib.parse


def title_query(item):
    """Use a catalogue/show query instead of a provider filename or URL."""
    if not isinstance(item, dict):
        return ""
    section = item.get("section")
    if section == "series":
        value = item.get("search_name") or item.get("show_name") or item.get("q")
        if value and not (item.get("search_name") or item.get("show_name")):
            value = re.sub(r"(?i)\s+S\d{1,3}E\d{1,4}\b.*$", "", str(value))
    elif section == "movies":
        value = item.get("original_title") or item.get("q")
    else:
        return ""
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split())
    if not value or len(value) > 160 or "://" in value or any(not c.isprintable() for c in value):
        return ""
    year = str(item.get("show_year" if section == "series" else "year") or "")
    if re.fullmatch(r"(?:19|20)\d{2}", year) and not re.search(r"\b" + year + r"\b", value):
        value += " " + year
    return value


def plugin_url(query, viewer):
    return "plugin://plugin.video.hlemistkino/?" + urllib.parse.urlencode({
        "action": "csfd_qr", "_viewer": viewer, "name": query})

def search_url(title):
    """Fit the built-in version-10 QR capacity, without splitting UTF-8 bytes."""
    prefix = "https://www.csfd.cz/hledat/?q="
    text = " ".join(str(title or "").split())[:160]
    while text and len(prefix + urllib.parse.quote(text, safe="")) > 210:
        text = text[:-1]
    return prefix + urllib.parse.quote(text, safe="")
