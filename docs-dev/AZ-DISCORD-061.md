# HK 0.6.1 – A–Z podle námětu p93584 (Discord)

Aktualizovaný uživatelský postup a stav: [Návod 0.6.1](NAVOD-061.md), [testovací protokol](TEST-061.md). Následující technický audit zachovává výsledky pilotu .8; kompletní online katalog není implementován.

29. 12. 2026 · Wilson. Zadání: český/slovenský i originální název, číslice, diakritika, kombinované filtry a samostatná položka A–Z. Základ `96380bd3902b4c420ec9ca75252ca7c58b3943dc`, již s opravenými zámky.

## Realizace
- Položka A–Z v hlavním menu dospělého profilu; uvnitř Filmy a Seriály (moje knihovna Kodi). Stávající vstupy v menu filmů a seriálů zůstaly.
- Jeden titul se objeví pod písmenem každého dostupného ověřeného názvu z lokálního snímku. Přeložený a originální či uživatelem uvedený alias se neslučují podle textu, nýbrž podle identifikátoru titulu. Více aliasů pod stejným písmenem vytvoří jen jednu položku.
- A–Z bez ohledu na velikost a diakritiku: Č pod C, Š pod S, Ž pod Z atd. Skutečné číslice 0–9 mají vlastní skupinu; # jiné písmo nebo názvy bez alfanumerického znaku. Prázdné písmeno zůstává viditelné a má informaci „Nic nenalezeno“.
- Při importu odlišného originálního názvu přidat variantu bez úvodního anglického členu The, A, An. Zachovat i doslovnou variantu, aby byl titul nalezitelný pod oběma písmeny. Uvnitř písmene řadit podle odpovídajícího normalizovaného názvu, při shodě podle stabilního ID. Český zobrazovaný název nezačínat automaticky bez spojky A.
- Kombinace počátečního písmene, části názvu, žánru, roku, jazyka metadat, zvukové/titulkové stopy a rozlišení. Filtrovat před stránkováním. „Vše“ a prázdný dotaz skutečně resetují předchozí filtr a stránku. Údaj o zvuku není sám o sobě důkaz dabingu. Rozlišení je třída ze známé šířky/výšky, nikoli odhad bitrate nebo HDR. U seriálů bez agregovaných informací se používají pouze výslovná metadata/tagy (`audio:cs`, `sub:sk`, `quality:1080p`); neověřené údaje nedoplňovat.
- Výběr výsledku předává rok filmu do standardního katalogového hledání, u seriálu používá `first_air_date_year` a zachová rok při stránkování. Při chybě není automatická záměna za stejnojmenný seriál jiného roku.
- Před uveřejněním obnovy jsou znovu ověřeny otisky všech stránek Kodi. Stejný počet položek neznamená nezměněný katalog. Změna během importu vede k odmítnutí snímku a zachování předchozí ověřené revize; JSON-RPC nenabízí atomický snímek, takže nejde o absolutní garanci proti změně po poslední kontrole.
- Beze změny verze SQLite schématu. Stávající v2 index umí obě počáteční písmena a skupinu číslic ihned; výslovná obnova přidá nové zvukové/titulkové/kvalitní facety a alternativy s odstraněným členem. Uživatelská data a veřejná .27 zůstávají nedotčena.

## Výsledky a rozsah
- Osm nově definovaných scénářů bylo na původním základu neúspěšných (4 FAIL, 4 ERROR); po změně všech osm PASS. Dva další scénáře: seriály s explicitními tagy a kompatibilita v2, oba PASS. Dále skutečný průchod hlavním menu ve fixture Kodi.
- Syntetický index 37 500 titulů v cloud Python 3.12/SQLite 3.55: 3,41 s vytvoření, 62 992 384 B; medián z 20 dotazů: A–Z strana 4 1,63 ms, originální název 0,53 ms, žánr 25,06 ms, kombinovaný filtr 3,52 ms. Integrita SQLite OK. První nezaoptimalizovaný dotaz A–Z 56,98 ms; následná úprava čte přímo seřazený index aliasů a vylučuje jen dřívější alias stejného ID.
- Android TV: NEPROVEDENO; čas benchmarku není garance pro slabší zařízení. Obnova používá dva průchody lokální JSON-RPC, běží v existující službě mimo UI; ověřit trvání a dopad při reálném velkém katalogu.
- Nynější zdroj: výslovně povolená lokální knihovna Kodi, ne globální online katalog. Nové otevření písmene nevolá žádný externí zdroj. Úplný online seznam v budoucnu jedině z dokumentovaného oprávněného rozhraní s povolením ukládání, nikoli plošným prohledáváním externích úložišť. Nedostupná metadata nejsou vydávána za kompletní.
- Discord ověření e-mailu a telefonu není součást HK; neřešeno v kódu.

## Technické zdroje
- [Kodi JSON-RPC Video.Streams](https://kodi.wiki/view/JSON-RPC_API/v12): jazyk audio/subtitle a rozměry video.
- [TMDb TV search](https://developer.themoviedb.org/reference/search-tv): parametr first_air_date_year.

## Akceptace před stabilním vydáním
CI: Python 3.8, 3.11, 3.12. Skutečná Android TV: obnovit index, zkusit A–Z, 0–9, český i originální název stejného filmu, kombinace zvuk/titulky/rozlišení/rok, návrat, změna profilu, přerušení a restart. Prověřit, že historie/oblíbené a stabilní aktualizace zůstaly zachovány. Neoznačovat za hotový globální katalog, dokud není ověřen samostatný oprávněný zdroj.

Lokální přesná kódová sada po optimalizaci: 597/597 aktuálních (10 nových samostatných scénářů + 1 nový průchod menu), 83/83 historických. Regresní test původní 0–9 skupiny byl záměrně aktualizován podle schváleného zadání; ostatní zkoušky zachovány. Doložit CI před začleněním. Neprovádět veřejnou aktualizaci ani nevydávat různý ZIP pod stejným číslem.

CI pro tento pilot povoluje samostatnou větev a načítá pouze zdroje, testy, nástroje a dva historické podklady nezbytné pro úspěšný regresní běh. Zbytek historických ZIPů se netahá; celý regresní postup zůstává stejný. Změna CI sama není důkaz rychlejšího checkoutu, dokud není ověřen běh.
