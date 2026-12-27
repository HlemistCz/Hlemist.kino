# Audit externích doplňků a integrací – 0.5.2

**Rozsah:** porovnání zdrojové výchozí větve s veřejnou, na Android TV uživatelem potvrzenou verzí 0.5.1; kontrola manifestu, rout, klientů API, profilů a testů. Neproběhlo přihlášení k jednotlivým službám ani instalace externích doplňků na skutečné TV.

| Oblast | Stav ve výchozí 0.5.1 | Rozhodnutí pro 0.5.2 |
|---|---|---|
| Kodi `xbmc.python` | Jediná povinná deklarovaná závislost 3.0.0 v `addon.xml` | Zachovat; offline pouze standardní Python/Kodi API |
| OpenSubtitles.com | Vlastní klient `resources/lib/subtitles.py`; nastavení účtu a vlastního API klíče | Neinstalovat ani nepřepínat cizí doplněk, nedoplňovat soukromá data |
| Titulky.com / SRT | `resources/lib/titulky.py`, vyhledávání odkazů, ruční import | Nezměněno |
| Up Next | HK má vlastní dialog další epizody; `service.upnext` není integrován | Neinstalovat automaticky a nevytvářet druhý dialog |
| InputStream Adaptive, SC Helper | Nejsou deklarované ani ověřeně používané | Žádná nová závislost, žádné obcházení DRM |
| TMDb, Cinemeta, OMDb, ČSFD, SerialZone | Přímé webové katalogové či metadata klienty (`catalogs.py`, `ratings.py`, `serialzone.py`) | Zachovat stabilní chování, offline seznam a přehrávání je nepoužívají |
| FastShare, Webshare, HellSpy | Přímé integrace v `providers.py`, nikoliv nainstalované cizí Kodi doplňky | Bez automatických download route, předávání tokenů a extrakce streamů |

## Závěry a bezpečnostní omezení

- Výchozí pole uživatele/hesla/tokenu/API klíče v nastavení jsou prázdná. Zdroj 0.5.1 má ale historický záložní TMDb klíč; oprávnění k jeho veřejné distribuci vyžaduje doložení. Neukládat nové klíče do kódu ani neměnit fungující nastavení bez samostatného řešení.
- Předplatné poskytovatele není automaticky licencí ke kopírování každého souboru. Podmínky relevantních služeb: [Webshare](https://webshare.cz/conditions), [FastShare](https://www.fastshare.cz/podminky). U HellSpy oprávnění k API a konkrétním souborům nebylo ověřeno.
- Kodi [pravidla pro doplňky](https://kodi.wiki/view/Add-on_rules); HK je samostatný doplněk, není doloženo jeho zařazení do oficiálního katalogu. Oficiální volitelné doplňky: [OpenSubtitles.com](https://kodi.tv/addons/omega/service.subtitles.opensubtitles-com/), [Up Next](https://kodi.tv/addons/omega/service.upnext/), [InputStream Adaptive](https://kodi.tv/addons/omega/inputstream.adaptive/). Neinstalovat ani nepřepisovat jejich nastavení.
- [Podmínky TMDb a atribuce](https://developer.themoviedb.org/docs/faq).
- Offline logika je oddělená od klientů providerů, Kodi přístup omezuje na běžný aktivní profil. Dítě, starý viewer token či ručně sestavená cesta se nesmí dostat k souborům jiného profilu.
- Standardní profilové zálohy zůstávají beze změny. Nové indexy a soubory offline nejsou součástí záloh, nesmí se sdílet bez kontroly soukromých údajů.
- Ověřit aktuální regresní sadu v CI, UI routy a offline stahování na syntetických datech. Reálné přehrávání, oprávnění USB a automatické povýšení 0.5.1 → 0.5.2 potvrdit na TV.
