# HK 0.6.1 – pilot interního katalogu A–Z

29. 12. 2026 · Wilson · vývojový základ `e3d24f236675d2ab1593e4b9269636161dfa843b`.

## Stav a rozsah
Samostatný experimentální modul `resources/lib/catalog_index.py`. Není připojen k menu ani k externím službám; nezměnil se manifest, nastavení, historie, Kodi databáze, automatická aktualizace ani veřejné ZIPy. Nelze vydávat jako funkční globální katalog pro TV. Vydání 0.6.1 musí mít nové číslo až po integraci a akceptaci. Modul je zákonitě omezen na úplné, výslovně autorizované snímky metadat, které předá budoucí adaptér (žádné poskytovatelovy privátní soubory, hesla, tokeny, URL streamů, obcházení přístupu ani automatické plošné stahování). Oprávnění a podmínky ukládání metadat se ověřují před integrací každého zdroje.

## Proč
Stávající `catalogs.py` načítá jednotlivé stránky TMDb/Cinemeta. Řadit jednu stránku v Kodi neznamená seřadit celý katalog. Potřebujeme stabilní lokální index a transparentní informaci o tom, zda je daný snímek skutečně úplný. Neúplný zdroj nikdy nepřejmenujeme na kompletní katalog.

## Co je implementováno
- Samostatný obnovitelný SQLite index s omezením na 100 000 položek/snímek, oddělením scope a film/seriál. Oprávněný dosah profilu a obsluhu změny profilu musí zajistit integrační vrstva.
- A–Z (diakritika spadá pod základní znak), # pro čísla a jiná písma, vyhledávání podle lokalizovaného/originálního/alternativního názvu a volitelný rok; stabilní řazení, teprve poté stránkování.
- Validace typů, Unicode, identifikátorů, parametrizované dotazy, ochrana před duplicitami.
- Transakční nahrazení snímku, odmítnutí neúplných nebo starších revizí, zrušení a průběh. Při selhání nebo tvrdém ukončení procesu se zachová poslední potvrzený snímek. Nově vzniklá prázdná cache není záměnou za dřívější data.
- Datum prvního pozorování není datum premiéry ani garantované datum dostupnosti u zdroje. První import se za novinku nepovažuje. Opětovný výskyt po odstranění může být označen jako nově pozorovaný.

## Pilotní měření (syntetická data, cloud Python 3.12.16 / SQLite 3.55.0)
| Metrika | Výsledek |
|---|---:|
| 37 500 položek, počáteční transakce | 1,518 s |
| Velikost SQLite | 26 656 768 B (~25,4 MiB) |
| A–Z, medián 20 dotazů | 0,29 ms |
| Hledání alternativního názvu, medián 20 dotazů | 52,26 ms |
| A–Z + rok, medián 20 dotazů | 0,31 ms |
| `PRAGMA integrity_check` | ok |

Výkon a velikost na skutečné Android TV nejsou ověřeny. Substring dotaz není plně indexovaný na obsah názvu; o FTS5 rozhodnout až po měření a ověření verze SQLite na Kodi (fall back musí zůstat dostupný). Během výměny snímku musí být prostor pro rollback journal a starou databázi; žádné indexování při přehrávání. Progrese po 250 položkách; aktuálně se při zrušení zahodí nedokončená transakce, opětovné zahájení je od začátku. Trvalá fronta a načítání po dávkách se stanem resetem kurzoru jsou další samostatný krok, ne hotová funkce.

## Akceptace dalšího kroku
1. Zjistit a dokumentovat povolené zdroje metadat a rozsah katalogu; volitelné indexování jen dat, k nimž má uživatel přístup a oprávnění k lokálnímu uložení.
2. Definovat identitu scope pomocí důvěryhodné konfigurace profilu; nedávat do indexu přístupové údaje ani osobní historii. Test změny profilu během importu a mazání cache bez zásahu do historie.
3. Napojit řízenou službu (bez běhu na UI vlákně), zobrazení stavu úplnosti a času aktualizace, limit disku/paměti, stop při přehrávání, resumovatelný kurzor a poslední ověřený snímek.
4. Zkušební menu A–Z pro filmy/seriály, které neslibuje neexistující úplnost; kombinace rok/žánr/jazyk, pilotní test celého katalogu na více stránkách, české řazení a stabilní focus dálkového ovladače. Ověřit význam ch/diakritiky s komunitou.
5. Test zátěže na slabší Android TV, restart, poškozená cache, nedostatek místa, odhlášení, upgrade/downgrade. Nepublikovat jako stabilní do splnění bran HLEMIST GOD MODE.

## Podklady (funkční inspirace, nikoli převzatý kód)
- [Sosáč+ – lokální SQLite a řazení celého katalogu](https://www.xbmc-kodi.cz/prispevek-released-mod-sosac-novy-vzhled-a-rozsirene-funkce-pro-kodi)
- [SQLite FTS5](https://sqlite.org/fts5.html)
- [Kodi Add-on rules](https://kodi.wiki/view/Add-on_rules)
- [Kodi – NFO](https://kodi.wiki/index.php?title=NFO_files)
- [Antik TV a optimalizace EPG](https://www.xbmc-kodi.cz/prispevek-antik-tv--13396?pid=145156) – pro 0.6.2: pouze povolené kanály; postupné aktualizace, správné ID a čas, poslední validní EPG při výpadku. Nezahrnuto v tomto pilotu.

## Lokální regresní ověření
Přesný připnutý zdrojový základ ověřen vůči Git blob SHA; všechny 4 nové soubory v samostatné větvi. Python 3.12: 563/563 aktuálních (včetně 19 nových testů), 83/83 historických. První lokální běh postrádal dva repozitářové testovací podklady; po jejich doplnění z připnutého commitu byla celá sada opakována úspěšně. CI 3.8/3.11/3.12 a Android TV: dosud neověřeno. Výstup laboratorního buildu není určen k distribuci.
