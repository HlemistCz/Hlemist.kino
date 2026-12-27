# Audit externích doplňků a závislostí – Hlemist.kino 0.5.2.1 RC

Stav k 27. 12. 2026. Posouzeny veřejné manifesty, zdrojový kód, oficiální repozitáře a bezpečnostní oznámení; nic nebylo instalováno ani zkoušeno na skutečné Android TV. Uváděné verze jsou verze z dohledaných oficiálních manifestů, ne stav instalace u uživatele.

## Rozhodnutí

| Komponenta | Verze, údržba, licence / kompatibilita | Rozhodnutí a přínos |
|---|---|---|
| Up Next / `service.upnext` | 1.5.1, upstream 20.12.2026, oficiální Kodi repo 21.12.; GPL-2.0-only, all, xbmc.python 3.0.0, dostupné pro Omega | **Odložit.** HK má vlastní dialog další epizody. Souběžné dialogy/playlisty představují riziko regrese. Jen případný budoucí opt-in adaptér po testech. |
| OpenSubtitles.com / `service.subtitles.opensubtitles-com` | Oficiální 1.0.90, 15.9.2026, upstream 1.0.91; GPL-2.0-only, all, xbmc.python 3.0.0 + Requests | **Odložit.** Vlastní přímý REST klient HK již existuje. Cizí OSD titulky mohou fungovat samostatně, kompatibilita s HK nepotvrzena. Offline nesmí na API čekat. |
| OpenSubtitles.org / `service.subtitles.opensubtitles` | 5.1.5, 19.10.2024, GPL-2.0-only; staré .org API, jiný účet | **Zamítnout.** Není .com ani v3, zbytečná duplicita. |
| OpenSubtitles v3 / `org.stremio.opensubtitlesv3` | Oficiální Stremio manifest 1.0.0; protokol Stremia, nejde o Kodi Python addon; licence servisního kódu ani Android Kodi kompatibilita neověřeny | **Zamítnout jako Kodi závislost.** Nezavádět proxy k cizímu Stremio API ani kopírovat klíče. |
| SC Helper (pravděpodobně `service.sc.helper`) | Přesný oficiální zdrojový repozitář, verze, licence, podpis a Android kompatibilita neověřeny; komunitní zmínky nestačí | **Zamítnout.** Nejasný původ a přínos; nelze bezpečnostně auditovat. Neoznačujeme jej bez důkazů za malware. |
| Requests / `script.module.requests` | Kodi 2.31.0, 6.7.2023, Apache-2.0; upstream dohledán 2.34.2, 14.5.2026; Kodi verze je před opravou CVE-2024-47081 (2.32.4+) | **Odložit/nezavádět nyní.** Čtyři tranzitivní knihovny, nativní urllib je pro binární přenos dostačující. Nepřepisovat globální Kodi knihovny. |
| InputStream Adaptive / `inputstream.adaptive` | Omega 21.5.25, 26.9.2026, GPLv2, nativní addon vázaný na Kodi a architekturu | **Zamítnout pro offline frontu.** Adaptivní DASH/HLS a DRM jsou mimo rozsah; žádné Widevine ani obcházení přístupu. |
| Standardní Python + Kodi API | Oficiální Omega 21.3 build používá CPython 3.11.7, manifest HK vyžaduje jen xbmc.python 3.0.0; konkrétní TV nebyla měřena | **Zachovat/integrovat.** Přenosy, fronta, JSON, souběh, lokální playback, kontrola disku a ukončení bez nových povinných cizích doplňků. |

### Tranzitivní závislosti Requests v Kodi

| Modul | Dohledaná verze a licence | Rozhodnutí |
|---|---|---|
| urllib3 | 2.2.3, 25.1.2025, MIT | Nepřidávat; verze před známými později opravenými streaming DoS chybami (2.6.0+, 2.8.0+) |
| certifi | 2026.11.20, 21.12.2026, MPL-2.0 | Nepřidávat; nativní TLS validace postačí |
| chardet | 5.1.0, 5.7.2023, LGPL-2.1 | Nepřidávat; pro binární video není potřeba |
| idna | 3.10.0, 30.1.2025, BSD-3-Clause | Nepřidávat; pro jednoduché video URL není potřeba |

CVE údaje nejsou důkazem exploatace HK (HK Requests nepoužívá) a nepokrývají případné backporty, které nebyly nezávisle analyzovány.

## Ověřené primární zdroje

- [Oficiální Kodi manifesty](https://kodi.wiki/view/Addon.xml), [pravidla distribuce](https://kodi.wiki/view/Add-on_rules), [Python knihovny](https://kodi.wiki/view/Python_libraries), [Kodi Omega 21.3 Python build](https://github.com/xbmc/xbmc/blob/21.3-Omega/tools/depends/target/python3/PYTHON3-VERSION), [Android Scoped Storage](https://developer.android.com/training/data-storage/use-cases).
- Up Next: [Omega katalog](https://kodi.tv/addons/omega/service.upnext/), [manifest](https://github.com/xbmc/repo-scripts/blob/f530b6565140266cb5fdeb1005809e0fbf5c3f68/service.upnext/addon.xml), [upstream](https://github.com/im85288/service.upnext).
- OpenSubtitles.com: [Omega katalog](https://kodi.tv/addons/omega/service.subtitles.opensubtitles-com/), [manifest 1.0.90](https://github.com/xbmc/repo-scripts/blob/0deeb5cc40f65ac64e06c3f9a99c9bbe9c535248/service.subtitles.opensubtitles-com/addon.xml), [upstream 1.0.91](https://github.com/opensubtitles-dev/service.subtitles.opensubtitles-com/commit/7acfa8f2932a0155ba921212882baa0fade05890), [Android hlášení kolize názvů](https://github.com/opensubtitles-dev/service.subtitles.opensubtitles-com/issues/39), [doporučení k API klíčům](https://blog.opensubtitles.com/opensubtitles/how-to-build-a-movie-subtitle-finder-cli-with-python-and-the-opensubtitles-api).
- OpenSubtitles.org: [Omega](https://kodi.tv/addons/omega/service.subtitles.opensubtitles/), [manifest 5.1.5](https://github.com/xbmc/repo-scripts/blob/77ccda4991e4e90937c3590178a44956985f95c7/service.subtitles.opensubtitles/addon.xml).
- Stremio v3: [oficiální manifesty](https://github.com/Stremio/stremio-official-addons/blob/master/index.json), [blog výrobce](https://blog.stremio.com/opensubtitles-addon-fixed/).
- Requests: [Kodi Omega](https://kodi.tv/addons/omega/script.module.requests/), [Kodi manifest](https://github.com/xbmc/repo-scripts/blob/800b9dae203fe2690363604b442a129e52fdf45e/script.module.requests/addon.xml), [upstream](https://github.com/psf/requests/releases/tag/v2.34.2), [CVE-2024-47081](https://github.com/psf/requests/security/advisories/GHSA-9hjg-9r4m-mvj7), [urllib3 CVE-2025-66471](https://github.com/urllib3/urllib3/security/advisories/GHSA-2xpw-w6gg-jr37), [urllib3 CVE-2026-97689](https://github.com/urllib3/urllib3/security/advisories/GHSA-vxq7-64xx-v4gw).
- InputStream: [Omega](https://kodi.tv/addons/omega/inputstream.adaptive/), [upstream](https://github.com/xbmc/inputstream.adaptive).

## Licence a hranice integrace

HK je MIT. Nekopírovat GPL kód do MIT projektu bez posouzení způsobu distribuce a kompatibility, nikam neinstalovat ani nepřepínat externí doplňky automaticky. V `addon.xml` zůstává jediná deklarovaná povinná závislost xbmc.python 3.0.0.

Přímé webové integrace HK (`providers.py`, `catalogs.py`, `ratings.py`, `serialzone.py`, `subtitles.py`, `titulky.py`) nejsou další Kodi addony. Výchozí pole uživatelských tajemství jsou prázdná, historický zabudovaný TMDb fallback klíč však vyžaduje doložení oprávnění ke sdílení; jeho hodnota není uváděna. [TMDb FAQ](https://developer.themoviedb.org/docs/faq). Podmínky [Webshare](https://webshare.cz/conditions) a [FastShare](https://www.fastshare.cz/podminky); HellSpy oprávnění nebyla ověřena. Předplatné či přístup k úložišti není licence k jakémukoliv videosouboru.

Fronta jen pro výslovně povolené přímé video URL bez údajů, podpisu, query nebo fragmentu a vlastní místní soubory. Nepoužívá provider účty, DRM, playlisty, adaptivní streamy ani credentials. Soukromý index/metadata nemají být veřejně sdíleny; zdroj fronty může být nutný pro restart a nesmí obsahovat tajemství. Offline playback nemá čekat na externí metadata, API nebo doplňky. Dítěti a jinému profilu neposkytovat offline routy.

## Ověření

- [x] Rozhodnutí a zdroje ke každému požadovanému doplňku/knihovně.
- [x] Zachovat standardní Python a jedno SDK Kodi, bez nové cizí závislosti.
- [ ] Prakticky ověřit na skutečné Android TV včetně případně nainstalovaných Up Next/OpenSubtitles. Automatizované testy nejsou skutečný device test.
- [ ] Po vydání kandidáta posoudit nativní Android přístup k internímu disku a USB na cílovém zařízení, nedělat změnu přístupů mimo uživatelem zvolenou dostupnou složku.
