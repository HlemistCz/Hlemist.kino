# HK 0.6.1.7 – příčina občasných chyb CI

29. 12. 2026, Wilson. Základ `b0fec203fa71b86427a4cee085be4cfce8a800ba`.

## Důkazy z původních chybných výstupů
Read-only diagnostika přes GitHub Actions přečetla pouze testovací artefakty a vystavila identifikátory testů a omezenou bezpečnou klasifikaci chyb (ne surové logy). [Výsledek](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52537548668/job/162546596586).

| Původní běh / artefakt | Test | Zjištění |
|---|---|---|
| 52533732182, pokus 1, Python 3.8, 18150785255 | CrashBoundaries.test_real_cache_concurrent_processes | `News cache busy` |
| 52530233248, pokus 1, Python 3.11, 18148672340 | Rows.test_two_processes | `Seznam je zaneprázdněný` |
| 52526149332, Python 3.8/3.11/3.12 | test_reverse_audit a test_stability_0493: test_direct_menu_routes_dispatch | Deterministické selhání starších testů navigace; pozdější sada průchozí. Jiná příčina. |

První dva běhy později prošly po opakování. Přímá příčina: vypršení krátkého čekání na zámek při souběhu procesů (cache 1 s, profil 4 s). Nedoloženo, že došlo k poškození nebo ztrátě dat. Nelze rozhodnout, jaký podíl měla latence disku / plánovače hostitele oproti nedostatečnému předávání zámku. Lokální čistý základ 583/583 aktuálních + 83/83 historických; 8/8 opakovaných cílených běhů dvou dotčených scénářů bylo úspěšných i před úpravou. Náhodné selhání tedy lokálně nereprodukováno.

## Náprava s omezeným rozsahem
- Cache Novinek: před primárním OS zámkem rezervovat další tah; již čekající držitel rezervace nemůže být přeskočen novým rychlým zapisovatelem. Stejný primární zámek zajišťuje ochranu před souběhem se starším Kodi procesem; stále max. 1 s čekání, žádné zvyšování limitu.
- Profilová data: stávající ochrana rezervací je zachována, stejně jako 4s časový limit. Přesné vypršení čekání je odlišeno typem `LockBusy`, dědícím z `OSError`; výjimka nastává před spuštěním operace, nikoli po rozpracovaném zápisu.
- Zátěžové testy při takovém explicitním přechodném stavu provedou nejvýše tři opakování stejné operace. Jiná I/O nebo SQLite chyba se neopakuje ani nepotlačuje. Zůstávají všechny původní kontroly: 160 cache záznamů, 80 unikátních profilových záznamů a integrita. Trvalé přetížení stále způsobí selhání testu; nejde o nekonečné opakování.
- Tři nové deterministické testy: vypršení cache zámku neprovede zápis a lze bezpečně opakovat; profilová mutace se před získáním zámku vůbec nespustí; rezervovaný čekající u cache dostane přednost před novým zápisem.
- Propagace `LockBusy` je kompatibilní se stávajícím zachycením `OSError`. Žádný zásah do databázových schémat, verzí, katalogu, beta či main. Tato změna negarantuje, že uživatel nikdy neuvidí legitimní hlášku o zaneprázdnění při extrémním souběhu. Další krok je měření na skutečné TV, ne automatické prodlužování UI čekání.

## Brána
Ověřit aktuální/historické regrese, nové deterministické scénáře, opakované zátěžové běhy a CI na Pythonu 3.8, 3.11, 3.12. Větev zůstává samostatná do revize a integrace. Nejde o nové instalační vydání.

Lokální opravená větev Python 3.12: 586/586 aktuálních (včetně tří nových), 83/83 historických, pět opakování každého ze tří cílených testovacích příkazů (15/15 běhů). Android TV: neprovedeno. CI: ověřit na přesném commitu po publikaci vývojové větve.
