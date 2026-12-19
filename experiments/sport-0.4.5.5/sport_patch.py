#!/usr/bin/env python3
"""Build an isolated SPORT test ZIP from HK 0.4.5.1. Not a public release."""
import ast
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

src, dst = sys.argv[1:3]
p = "plugin.video.hlemistkino/"
with zipfile.ZipFile(src) as z:
    files = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
key = p + "default.py"
s = files[key].decode("utf-8")
assert "def show_search(params):" in s
assert "def main():" in s
assert 'add_folder("Seriály", action="section", section="series")' in s
assert "def sport_menu():" not in s, "Already patched"

matcher = '''
def _sport_name_matches(name, kind, number):
    """Match event brand and standalone event number, not unrelated film titles."""
    text = (name or "").casefold()
    if kind == "oktagon":
        brand = r"(?:oktagon|octagon)"
    elif kind == "ufc":
        brand = r"ufc"
    else:
        return False
    return bool(re.search(r"(?<![a-z0-9])" + brand + r"[\\s._-]*0*" +
                          re.escape(str(number)) + r"(?![0-9])", text, re.I))


'''
s = s.replace("def show_search(params):", matcher + "def show_search(params):", 1)
needle = '    refreshed_token = provider_settings.get("webshare_token", "")'
assert needle in s
s = s.replace(needle, '''    if params.get("sport_kind") in ("ufc", "oktagon") and params.get("sport_number", "").isdigit():
        items = [item for item in items if _sport_name_matches(
            item.get("name", ""), params["sport_kind"], params["sport_number"])]
''' + needle, 1)
needle = '    if note:\n'
assert needle in s
s = s.replace(needle, '''    if params.get("sport_kind") and not items:
        add_info("Žádný odpovídající záznam", "Pro tento turnaj nebyl nalezen odpovídající soubor.")
''' + needle, 1)

functions = '''
def sport_menu():
    add_folder("UFC – vybrat turnaj", action="sport_numbers", kind="ufc", page="0")
    add_folder("OKTAGON – vybrat turnaj", action="sport_numbers", kind="oktagon", page="0")
    add_folder("Box – hledat záznam", action="sport_prompt", kind="box")
    add_info("Jak funguje SPORT", "Vyberte číslo turnaje. Dostupnost záznamu není zaručena.")


def sport_numbers(params):
    kind = params.get("kind", "ufc")
    if kind not in ("ufc", "oktagon"):
        kind = "ufc"
    prefix, maximum, minimum = ("UFC", 320, 1) if kind == "ufc" else ("OKTAGON", 80, 1)
    try:
        page = max(0, int(params.get("page", "0")))
    except (ValueError, TypeError):
        page = 0
    size = 30
    first = maximum - page * size
    if first < minimum:
        add_info("Konec seznamu", "Další čísla nejsou v nabídce.")
        return
    last = max(minimum, first - size + 1)
    for number in range(first, last - 1, -1):
        query = "%s %s" % (prefix, number)
        add_folder(query, action="search", q=query, section="movies",
                   sport_kind=kind, sport_number=str(number))
    if last > minimum:
        add_folder("Dalších 30 turnajů", action="sport_numbers", kind=kind, page=str(page + 1))
    add_folder("Vyhledat jiný název nebo číslo", action="sport_prompt", kind=kind)


def sport_prompt(kind):
    names = {"ufc": ("UFC", "UFC"), "oktagon": ("OKTAGON", "OKTAGON"), "box": ("Box", "Box")}
    label, prefix = names.get(kind, names["ufc"])
    keyboard = xbmc.Keyboard("", "Hledat " + label)
    keyboard.doModal()
    if keyboard.isConfirmed():
        query = keyboard.getText().strip()
        if query:
            if not query.lower().startswith(prefix.lower()):
                query = prefix + " " + query
            xbmc.executebuiltin("Container.Update(%s)" %
                                url_for(action="search", q=query, section="movies"))


'''
s = s.replace("def main():", functions + "def main():", 1)
needle = '    elif action == "section":'
assert needle in s
s = s.replace(needle, '''    elif action == "sport_numbers":
        sport_numbers(params)
    elif action == "sport":
        sport_menu()
    elif action == "sport_prompt":
        xbmcplugin.endOfDirectory(HANDLE)
        sport_prompt(params.get("kind", "ufc"))
        return
''' + needle, 1)
needle = '        add_folder("Seriály", action="section", section="series")'
s = s.replace(needle, needle + '\n        add_folder("SPORT – UFC, Oktagon, Box", action="sport")', 1)
ast.parse(s)
files[key] = s.encode("utf-8")
# Kodi update confirmation: yellow, prominent text on the action button.
dialog_key = p + "resources/lib/update_dialog.py"
dialog = files[dialog_key].decode("utf-8")
old_button = 'self.done = xbmcgui.ControlButton(158, 511, 350, 64, "Pokračovat do kina")'
new_button = ('self.done = xbmcgui.ControlButton(158, 511, 350, 64, '
              '"[B]Pokračovat do kina[/B]", '
              'focusTexture=os.path.join(resources, "media", "transparent_button.png"), '
              'noFocusTexture=os.path.join(resources, "media", "transparent_button.png"), '
              'font="font16", textColor="FFFFD700", focusedColor="FFFFD700")')
assert old_button in dialog, "Update dialog button not found"
dialog = dialog.replace(old_button, new_button, 1)
ast.parse(dialog)
files[dialog_key] = dialog.encode("utf-8")
# A 1x1 fully transparent PNG is stretched by Kodi over the control area.
import base64
files[p + "resources/media/transparent_button.png"] = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVQIHWP4////fwAJ+wP9fAKlGQAAAABJRU5ErkJggg=="
)

xmlkey = p + "addon.xml"
xml = files[xmlkey].decode("utf-8")
xml = re.sub(r'version="0\\.4\\.5\\.1"', 'version="0.4.5.6"', xml, count=1)
assert 'version="0.4.5.5"' in xml
xml = re.sub(r"<news>.*?</news>", "<news>SPORT – UFC, OKTAGON, filtrování záznamů (test).</news>", xml, flags=re.S)
ET.fromstring(xml)
files[xmlkey] = xml.encode("utf-8")
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        z.writestr(name, data)
with zipfile.ZipFile(dst) as z:
    assert z.testzip() is None
print("Built", dst)
