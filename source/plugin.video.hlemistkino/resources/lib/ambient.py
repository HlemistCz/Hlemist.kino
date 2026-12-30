"""Relaxation videos; obsolete radio shortcuts fail safely."""
import re
from . import menu_art

NPS = "https://www.nps.gov/nps-audiovideo/audiovideo/"
SCENES = {
    "fire": ("Praskající krb", NPS+"fef1b01c-3943-466e-b2c9-65708a91eb17720p.mp4",
             "Valley Forge Yule Log · NPS / Gregory Purifoy · 28:09"),
}

# Durations advertised by the publishers, in seconds.
EXTERNAL = {
    "river": ("Řeka", "0tw0JWDlMU8", 3600),
    "reef": ("Akvárium", "iZa6hvrfwnI", 43200),
    "sea": ("Moře při východu slunce", "JSy91xTvhw4", 3600),
    "storm": ("Bouřka · pozor na záblesky", "BBqwYN8SISM", 3600),
    "rain": ("Déšť na okně", "zAN82-R5U_4", 3600),
    "forest": ("Prales na Borneu", "W3nrqOPc5BE", 3600),
}

QUERIES = {
    "fire": ("hořící krb", "fireplace", "fireplace 4k"),
    "river": ("šumění řeky", "forest stream", "river sounds"),
    "reef": ("akvárium", "aquarium 4k", "coral reef"),
    "sea": ("mořské vlny", "ocean waves", "beach sounds"),
    "storm": ("bouřka", "thunderstorm", "thunder rain"),
    "rain": ("zvuk deště", "rain sounds", "rain window"),
    "forest": ("prales", "rainforest", "jungle sounds"),
}


def saved_scene(root, viewer, key):
    import os
    from . import profiles
    from .offline_queue import OfflineQueue
    from .offline_store import OfflineStore, OfflineError
    try:
        state = profiles.load(root)
        if state["active"] != viewer or profiles.is_child(state, viewer):
            return None
        directory = profiles.directory(root, viewer)
        store = OfflineStore(os.path.join(directory,"offline-index.json"),root)
        queue = OfflineQueue(os.path.join(directory,"offline-queue.json"),store)
        return queue.saved_movie(SCENES[key][1])
    except (OSError, ValueError, OfflineError):
        return None

YOUTUBE_ID = "plugin.video.youtube"
TIMES = ("15","30","60","0")

YOUTUBE_HELP = """1. Instalace
V Relaxu otevři libovolnou scénu označenou YouTube, potvrď instalaci a případné závislosti Kodi. Případně: Kodi > Doplňky > Instalovat z repozitáře > Kodi Add-on repository > Video doplňky > YouTube > Instalovat.
Po dokončení otevři YouTube jednou přímo v Kodi; potom se vrať do Relaxu.

2. Pokud YouTube žádá osobní API údaje
Na telefonu nebo PC otevři https://console.cloud.google.com/
Vytvoř projekt a povol YouTube Data API v3. V sekci Přihlašovací údaje vytvoř API klíč (omez jej na YouTube Data API v3).
V Google Auth Platform nastav souhlas OAuth pro vlastní aplikaci, typ publika External, a přidej svůj Google účet mezi testovací uživatele.
Vytvoř OAuth klienta typu TV and Limited Input devices (TV a zařízení s omezeným vstupem).
Ulož si API Key, Client ID a Client Secret.

3. Nastavení v Kodi
Relax > Nastavení YouTube > API: vlož vlastní API Key, API Id (Client ID) a API Secret (Client Secret).
Pokud doplněk vyžaduje přihlášení, otevři YouTube a postupuj podle zobrazených pokynů Google. Nikomu neposílej své přihlašovací údaje ani kódy.
Pokud je zapnutý režim testování Google, může být nutné přihlášení opakovat.

4. Zpět do HK
Otevři Relax, vyber scénu a Přehrát přes YouTube. Krb funguje nezávisle na YouTube.
Podrobný aktuální návod autora doplňku:
https://github.com/anxdpanic/plugin.video.youtube/issues/1095
"""


def youtube_ready(xbmc, xbmcgui):
    """Offer native Kodi installation/enablement only when a YouTube scene is opened."""
    enabled = "System.AddonIsEnabled(%s)" % YOUTUBE_ID
    if xbmc.getCondVisibility(enabled):
        return True

    installed = xbmc.getCondVisibility("System.HasAddon(%s)" % YOUTUBE_ID)
    dialog = xbmcgui.Dialog()
    if installed:
        message = "YouTube je nainstalovaný, ale vypnutý. Chceš ho zapnout?"
        command = "EnableAddon(%s)" % YOUTUBE_ID
    else:
        message = ("Pro tuto scénu je potřeba doplněk YouTube. "
                   "Chceš spustit jeho instalaci přes repozitáře Kodi?")
        command = "InstallAddon(%s)" % YOUTUBE_ID

    if not dialog.yesno("Relax – YouTube", message):
        return False

    try:
        # Kodi manages the download, dependencies and any native confirmation.
        # The command can return before the operation finishes.
        xbmc.executebuiltin(command)
    except RuntimeError:
        dialog.notification("Relax – YouTube", "Akci se nepodařilo spustit. Zkus to znovu.")
        return False

    if xbmc.getCondVisibility(enabled):
        return True

    dialog.notification("Relax – YouTube", "Po dokončení v Kodi obnov nabídku scény.")
    return False


def dispatch(params, handle, url, folder, viewer, root=None):
    import xbmc, xbmcgui, xbmcplugin
    action = params["action"]
    key = params.get("scene")
    def item(label, route, playable=False, **args):
        li = xbmcgui.ListItem(label=label)
        menu_art.apply(li,label,dict(action=action))
        li.setProperty("IsPlayable", "true" if playable else "false")
        xbmcplugin.addDirectoryItem(handle,url(action=route,**args),li,False)
    if action == "radio":
        xbmcgui.Dialog().notification("Hlemist.kino", "Rádio bylo z této verze odstraněno.")
        return False
    elif action == "radio_play" or (action == "ambient_play" and "station" in params):
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        xbmcgui.Dialog().notification("Hlemist.kino", "Rádio bylo z této verze odstraněno.")
        return None
    elif action == "relax":
        view = params.get("view")
        if view == "youtube_help":
            xbmcgui.Dialog().textviewer("Relax – instalace a nastavení YouTube", YOUTUBE_HELP)
            return None
        elif view == "youtube_settings":
            if xbmc.getCondVisibility("System.AddonIsEnabled(%s)" % YOUTUBE_ID):
                xbmc.executebuiltin("Addon.OpenSettings(%s)" % YOUTUBE_ID)
            else:
                xbmcgui.Dialog().textviewer("Relax – instalace a nastavení YouTube", YOUTUBE_HELP)
            return None
        elif view == "saved":
            found = False
            for code, (name, _, _) in SCENES.items():
                if root and saved_scene(root,viewer,code):
                    folder(name,action="relax",scene=code,view="disk")
                    found = True
            if not found:
                xbmcgui.Dialog().notification("Relax","Žádná stažená scéna")
        elif key in QUERIES and view == "sources":
            for query in QUERIES[key]:
                folder(query,action="search",section="movies",files="1",q=query,strict="0")
        elif key is None:
            for code, (name, _, credit) in SCENES.items():
                folder(name+" · "+credit.split(" · ")[-1],action="relax",scene=code)
            for code, (name, _, seconds) in EXTERNAL.items():
                if seconds > 900:
                    folder(f"{name} · {seconds // 60} min · YouTube",action="relax",scene=code)
            folder("Stažená videa",action="relax",view="saved")
            item("Návod – instalace YouTube", "relax", view="youtube_help")
            item("Nastavení YouTube", "relax", view="youtube_settings")
        elif key in EXTERNAL and not view:
            name, video_id, seconds = EXTERNAL[key]
            if seconds <= 900:
                return False
            if youtube_ready(xbmc, xbmcgui):
                li = xbmcgui.ListItem(label=f"Přehrát přes YouTube · {seconds // 60} min")
                li.setProperty("IsPlayable", "true")
                menu_art.apply(li,name,dict(action="relax"))
                xbmcplugin.addDirectoryItem(handle,"plugin://%s/play/?video_id=%s" % (YOUTUBE_ID,video_id),li,False)
                item("Nastavení YouTube", "relax", scene=key, view="youtube_settings")
            else:
                folder("Obnovit po instalaci / zkusit znovu",action="relax",scene=key)
            item("Návod – instalace YouTube", "relax", view="youtube_help")
            folder("Hledat video · Webshare / FastShare / HellSpy · délka neověřena",action="relax",scene=key,view="sources")
        elif key in SCENES:
            local = saved_scene(root,viewer,key) if root else None
            if local:
                item("Přehrát z disku","ambient_play",True,scene=key,local="1")
                item("Smyčka z disku · vybrat čas", "relax_loop",scene=key,minutes="local")
            if view == "disk":
                if not local:
                    xbmcgui.Dialog().notification("Relax","Video už není dostupné na disku")
                return True
            folder("Hledat video · Webshare / FastShare / HellSpy · délka neověřena",action="relax",scene=key,view="sources")
            item("Přehrát online jednou · "+SCENES[key][2],"ambient_play",True,scene=key)
            for minutes in TIMES:
                item("Online smyčka · "+(minutes+" minut" if minutes!="0" else "do zastavení"),
                     "relax_loop",scene=key,minutes=minutes)
            if not local:
                item("Stáhnout do Offline · "+(SCENES[key][2].split(" · ")[-2] if SCENES[key][1].endswith(".webm") else "720p"),"offline_download",source="relax",scene=key)
        else:
            return False
    elif action == "ambient_play":
        record = SCENES.get(key)
        if params.get("local") == "1":
            path = saved_scene(root,viewer,key) if root and key in SCENES else None
            record = (SCENES[key][0],path) if path else None
        li = xbmcgui.ListItem(path=record[1] if record else "")
        if record:
            li.setLabel(record[0])
            li.setMimeType("video/mp4")
            li.setContentLookup(False)
        xbmcplugin.setResolvedUrl(handle,bool(record),li)
        return None
    elif action == "relax_loop":
        minutes = params.get("minutes")
        local = minutes == "local"
        if local:
            choice = xbmcgui.Dialog().select("Smyčka z disku",["15 minut","30 minut","60 minut","Do zastavení"])
            if choice not in range(len(TIMES)):
                return None
            minutes = TIMES[choice]
        if key in SCENES and minutes in TIMES and re.fullmatch("main|[a-f0-9]{32}",viewer):
            xbmc.executebuiltin("RunScript(special://home/addons/plugin.video.hlemistkino/relax.py,%s,%s,%s)" %
                                (key,minutes,viewer+(",local" if local else "")))
        return None
    return True
