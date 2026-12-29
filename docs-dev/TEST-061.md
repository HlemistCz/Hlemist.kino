# Testovací protokol HK 0.6.1 – 29. 12. 2026

Výchozí veřejná .27 je oddělená od 0.6.0 SQLite bety / 0.6.0.1 Beta 2 a pilotu 0.6.1. Pilot 0.6.1: 563+83 testů dle [záznamu](https://github.com/HlemistCz/Hlemist.kino/commit/a9f5cc065).

Stabilní .16 schválil Marek 29.12.2026 v 18:34 CET. Uživatelská akceptace všech dílčích scénářů není doložena; následující checklist zůstává otevřený.

Následující výsledky jsou lokální automatizované regrese v cloudovém prostředí (včetně samostatných historických testů), nikoli testy na fyzické TV. Uvedené počty se týkají konkrétních verzí, nejsou sčítány napříč vydáními.

| Sestavení | Aktuální + historické | Commit | Výsledek |
|---|---:|---|---|
| 0.6.1.6 | samostatný počet nedoložen | 0f71d2373 | Moje kino zpět, Pro tebe odebráno z nabídek |
| 0.6.1.7 | 586 + 83 | 96380bd39 | Zámky, Anime v žánrech, CI zelené |
| 0.6.1.8 | 597 + 83 | 7cdce7443 | A–Z, CI zelené |
| 0.6.1.9 | 604 + 83 | f5d0dc319 | Novinky, CI zelené |
| 0.6.1.10 | 614 + 83 | fdddf8331 | TV a diagnostika A–Z, CI zelené |
| 0.6.1.11 | 616 + 83 | 62041208c | Přímý výpis, CI zelené |
| 0.6.1.12 | 620 + 83 | 2a02259fd | Izolované načítání TV, CI zelené |
| 0.6.1.13 | 622 + 83 | 7c325cf63 | Oprava převodu data, CI zelené, Marek potvrdil funkční TV program |
| 0.6.1.14 | 629 + 83 | 44b93b339 | Pokročilé filtry, CI zelené |
| 0.6.1.15 | 633 + 83 | 330979c6b | Kompaktní názvy a barvy, CI zelené |
| 0.6.1.16 | 635 + 83 | 3cda993f2 | 718/718 PASS lokálně; CI 3.8, 3.11 a 3.12 zelené; veřejný beta ZIP ověřen a bitově totožný ZIP povýšen na stabilní podle rozhodnutí Marka |

Předchozí potvrzená CI matice .15: Python 3.8, 3.11 a 3.12, [run 52573103373](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52573103373). ZIP .15 stažen a porovnán s lokálním; SHA-256 `89263ef5834333829748e47e76bcdd6fc51456df904496629b3be87e7c97593a`. Nula selhání v konečných lokálních regresích. [CI .16](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52574822630) zelené. Pro .16 veřejný a lokální ZIP SHA-256 `40517e734ddd1270ec8176d022517566831625df305033029cdacc7dfef5c468`. Při stažení porovnat s kontrolním součtem u testovacího ZIPu.

## Praktická kontrola před vydáním
- [x] TV program na skutečné televizi po opravě převodu data (.13, Marek, 29.12. 17:53).
- [ ] Instalace/aktualizace .16 bez ztráty dat; restart Kodi; historie, rozkoukané, Můj seznam; návrat na předchozí ověřenou verzi po záloze.
- [ ] Novinky: přímo katalog a filtr; týden, měsíc, jazyk, žánr; zachování při stránkování a návratu.
- [ ] A–Z: vlastní neprázdná knihovna; spuštění/pozastavení/obnova; dva rozdílné iniciály, 0–9, diakritika, duplicity, prázdné písmeno; výpadek a restart. Globální online katalog není implementován.
- [ ] Vyhledání filmu a jedné epizody: přímý seznam variant; ověřit správný titul, rok a díl, bez automatického přehrání.
- [ ] Pokročilý filtr katalogu a souborů: kombinovat podmínky, Použít, Reset, Zrušit, Uložit a Načíst; předvolba v jiném profilu nesmí prosakovat; prázdné výsledky, návrat, stránkování.
- [ ] Barevné označení 4K/1080p/720p/SD a zkrácené názvy v běžném skinu s ovladačem; úplný název v informacích, správná varianta při přehrání. Marek v 18:23 napsal „Funguje“ po testování .15; rozsah všech dílčích scénářů není doložen.
- [ ] TV program .16: dnes, krajní dny, HBO, české a slovenské stanice, výpadek/diagnostika; PVR archiv jen s oprávněnou TV službou.
- [ ] Stávající přehrávání, titulky a intro/další epizoda, offline místní videa a USB. Žádné známé závažné chyby a ověřené veřejné metadata, pokud se vydání schválí.

## Kořenová příčina TV chyby
Na TV se .12 zobrazilo TypeError v tv_stations.py na řádku 31. Příčina odpovídá známému problému `datetime.strptime` v embedovaném Pythonu Kodi; simulace na .12 reprodukovala stejnou chybu a ztrátu PVR dat. .13 používá přímý převod číselných složek data a času se zachováním kontroly kalendáře. Dva nové testy prošly, aktuální živý program dnes, -5 a +14 dní v cloudu fungoval i při simulované chybě; následně praktický výsledek potvrdil Marek. [Kodi Wiki](https://kodi.wiki/view/Python_Problems#datetime.strptime)

## Známá omezení
Úplný online A–Z, objektivní ověření hodnocení ČSFD, technické parametry neoznačených souborů, PVR/USB a výkon na všech zařízeních nejsou uzavřeny. Nezaměňovat syntetické metadatové testy za ověřenou dostupnost licencovaného videa či přístup ke službě.
