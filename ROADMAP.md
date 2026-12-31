# Hlemist.kino – plán vývoje 2027

**Aktualizováno 31. 12. 2026.** Tento plán navazuje na veřejné vydání **0.6.2.50**. Cíl: stabilní **1.0 do konce roku 2027**, pouze pokud projde akceptací. Termíny a čísla verzí jsou **návrh, nikoli závazné datum vydání**. Priorita oprav má přednost před novými funkcemi.

## Výchozí stav k 31. 12. 2026 – 0.6.2.50

- **Vydáno veřejně:** [README a instalační odkaz](README.md), [katalog](https://hlemistcz.github.io/Hlemist.kino/addons.xml), [SHA-256](docs/SHA256-0.6.2.50.txt). Dokumentace README byla aktualizována.
- **Hudba 2.0:** metadata souborů (velikost, formát, kvalita, zdroj, jsou-li dostupná), relevance interpretů a koncertů; odhad kvality podle názvu se značí `~`.
- **Praktický test:** uživatel potvrdil funkčnost .50 na Android TV. Po opětovné instalaci se přestalo zobrazovat hlášení o selhání automatické zálohy. **Kořenová příčina této jednorázově pozorované chyby nebyla prokázána**; při opakování vyžádat log a RCA.
- **CI:** zelený stav GitHub Actions oznámil uživatel; tento zápis nepředstavuje nezávislé ověření konkrétního běhu.
- **Otevřeno:** skutečný test automatické aktualizace ze starší veřejné verze, důkaz úspěšné automatické zálohy a obnovy, úplná akceptace dalších zařízení. Žádné tvrzení o 100% stabilitě.

## Prioritní milníky 2027

| Období | Pracovní cíl | Priorita | Výstup / podmínka uzavření |
|---|---|---|---|
| **Q1 (leden–březen)** | **0.6.3 – stabilizace** | **P0** | Aktualizace a rollback, záloha/obnova, profily, přehrávání, titulky, hlavní menu, výpadky poskytovatelů; reprodukovatelné testy na Android TV. KRA pouze jako oddělený výzkum podporovaného API. |
| **Q2 (duben–červen)** | **0.7.x – chytré katalogy** | **P1** | Přesné A–Z a SQLite index, deduplikace a CZ/SK diakritika; Hudba 2.1, koncerty, TV program, sport, metadata a doporučení. Funkce zařazovat jen po akceptaci. |
| **Q3 (červenec–září)** | **0.8.x – komfort a výkon** | **P1/P2** | Offline/USB a obnova, volitelný NAS/WebDAV a synchronizace, rychlost a ovládání na slabší TV; nulová ztráta profilových dat. |
| **Q4 (říjen–prosinec)** | **0.9 → 1.0 – stabilní vydání** | **P0** | Zmrazení funkcí, komplexní regrese, aktualizace dokumentace, ověřený ZIP/repozitář/aktualizace a uživatelská akceptace. Vydání 1.0 pouze po splnění bran. |

### Měsíční orientační pořadí

- **Leden:** automatické zálohy, aktualizace, obnova a reprodukce hlášení z .50, pokud se vrátí.
- **Únor:** FastShare/Webshare/HellSpy – dostupnost a správné ošetření prázdných výsledků, HTTP chyb a přehrávání.
- **Březen:** dokončení stabilizační brány; izolace profilů, migrace a návrat na předchozí verzi.
- **Duben:** A–Z, SQLite, relevance, vyhledávání a stránkování.
- **Květen:** Hudba 2.1 a pilot tematických katalogů (Dokumenty, Vaření, Rybaření; následně DIY/Chovatelství).
- **Červen:** TV program, UFC/Oktagon a další sport, volitelná metadata a doporučení.
- **Červenec:** offline knihovna, USB, zálohování a obnova.
- **Srpen:** volitelná synchronizace NAS/WebDAV.
- **Září:** výkon, navigace dálkovým ovladačem a slabší Android TV.
- **Říjen:** zmrazení funkcí, vydání 0.9 pro závěrečné ověření.
- **Listopad:** opravy blokujících regresí a ověření instalací.
- **Prosinec:** rozhodnutí o 1.0, README, uživatelský návod, changelog a oznámení komunitě.

### Zachované schválené oblasti a omezení

Všechny dřívější požadavky, historické verze, testovací protokoly a odkazy **zůstávají níže beze změny** jako původní backlog a historie. Patří sem ČSFD (pouze po novém posouzení proveditelnosti a schválení), TV program/EPG, sport, dokumenty, Vaření, DIY, Chovatelství, MTV/Party/Chill, Relax, Škola, Live TV, TMDb Helper, synchronizace a další. **Rádio zůstává odložené/odstraněné; YouTube nesmí být povinnou závislostí.** Integrace KRA.sk, GigantHost/CZtor a dalších zdrojů jen s doloženým oprávněním a podporovaným API; žádné obcházení přístupu. Starší texty níže jsou historické a nemění aktuální stav .50 uvedený výše.

## Závazný proces RCA: Wilson ↔ ChatGPT

1. **Reprodukce a důkazy:** přesná verze, zařízení, kroky, anonymizovaný log, očekávaný/skutečný výsledek; odlišit pozorování, hypotézu a simulaci.
2. **Wilson – první analýza:** formulovat kořenovou příčinu metodou **5× proč** (nebo Ishikawa u složitějšího problému), důkazy pro/proti, dopad a nejmenší bezpečnou opravu.
3. **ChatGPT – nezávislá oponentura:** zpochybnit každý nedoložený skok v příčinném řetězci, navrhnout alternativní vysvětlení, rizika pro profily/data/zdroje a cílené ověřovací otázky.
4. **Wilson – reakce:** doložit nebo revidovat závěr, připravit minimální patch a cílený regresní test; vrátit výsledky i neověřené body.
5. **ChatGPT – druhá kontrola:** prověřit důkazy, testy a rozsah změn; označit **PASS / FAIL / NOT RUN** zvlášť pro lokální testy, CI a skutečné Kodi/Android TV.
6. **Uživatel – rozhodnutí:** instalace a praktické ověření na TV; **bez výslovného schválení neměnit veřejný katalog, ZIP ani vydání**.

**Pravidlo úspornosti:** u malé, jednoznačně reprodukované chyby stačí krátká RCA a jediná cílená oponentura; rozsáhlý audit jen při opakované či vysoce rizikové chybě. Neopakovat již úspěšné testy bez důvodu, šetřit volání a kredity. Žádné „hotovo“ bez důkazů.

### Brány pro vydání 1.0

- [ ] Žádná známá blokující chyba P0.
- [ ] Automatická aktualizace, rollback, záloha a obnova ověřeny na skutečné TV.
- [ ] Povinné regresní testy PASS; výjimky a NOT RUN výslovně zdokumentované.
- [ ] Přehrávání, titulky, profily a katalogy ověřeny na podporovaných zdrojích.
- [ ] Použitelné ovládání dálkovým ovladačem bez regresí.
- [ ] Ověřené veřejné ZIP, checksum, katalog a aktualizační cesta.
- [ ] Aktuální README, návod, changelog, licence a známá omezení.
- [ ] Výslovné schválení uživatele.

---

## Historický plán a schválený backlog (zachováno z 30. 12. 2026)

# Hlemist.kino – aktuální akční plán vývoje

**Aktualizace 30. 12. 2026 po konzultaci s Markem. Cíl: stabilní 1.0.**

## Stav k 30. 12. 2026

| Větev / verze | Doložený stav |
|---|---|
| 0.5.2.27 | Předchozí stabilní verze, zachována pro návrat. |
| 0.6.0.1 Beta 2 | Předchozí oddělená veřejná beta. Marek hlásí, že při dosavadním zkoušení funguje; kompletní praktická akceptace ještě neproběhla. |
| 0.6.1 – pilot | [a9f5cc0](https://github.com/HlemistCz/Hlemist.kino/commit/a9f5cc06537ab7814fc32923e26f85f2031ec05e): 563/563 aktuálních (19 nových) + 83/83 historických testů lokálně; CI Python 3.8, 3.11 a 3.12 zelené. |
| 0.6.1.15 – integrace | [330979c6b](https://github.com/HlemistCz/Hlemist.kino/commit/330979c6b): 633/633 + 83/83 historických, CI 3.8/3.11/3.12 zelené, ZIP ověřen. TV potvrzena Markem na .13; praktický test ostatních změn otevřený. |
| 0.6.1.16 – stabilní vydání | [Návod](docs-dev/NAVOD-061.md), [changelog](CHANGELOG.md), [testovací protokol](docs-dev/TEST-061.md), [Muse/Discord](docs-dev/DISCORD-061.md). Funkčně odpovídá .15; 635 + 83 testů lokálně, CI 3.8/3.11/3.12 zelené, veřejný ZIP ověřen. [Veřejný katalog](https://hlemistcz.github.io/Hlemist.kino/addons.xml). Marek schválil povýšení na stabilní aktualizaci; úplná praktická akceptace ještě neproběhla. |

| 0.6.2.6 – komunitní vydání | [GitHub Release](https://github.com/HlemistCz/Hlemist.kino/releases/tag/v0.6.2.6), 34/34 cílených lokálních testů, 33/33 přenositelných testů v CI, ZIP a zdroje ověřeny. Rádio odstraněno, Relax a návod YouTube zachovány. Platnost 60 dní (informativní); praktický test aktualizace na TV, PC a telefonu a dostupnost GitHub Pages ještě nepotvrzeny. |

## Realizační pořadí (priority mají přednost před čísly verzí)

| # | Priorita | Úkol | Stav / akceptační test |
|---|---|---|---|
| 1 | P0 | Stabilizace 0.6.0.x–0.6.2.6 | Probíhá: přesný ZIP, SHA-256, CI, restart, migrace a návrat na .27; na TV ověřit Novinky, hledání, tituly, profily, historii, oblíbené, přehrávání, titulky, intro/další díl, offline a USB. Marek 29.12. výslovně schválil stabilní .16; ponechat záložní .27 i .16 a sledovat praktickou zpětnou vazbu. Ověřit aktualizaci .6.2.6, Relax, průvodce YouTube a zachování profilů. |
| 2 | P1 | SQL index, A–Z, přesné hledání a navigace | Místní knihovna Kodi pilot ověřen; celý online katalog neimplementován. Novinky, přímé výsledky, pokročilé filtry a kompaktní výpis implementovány; praktická kontrola otevřená. Test napříč katalogem i stránkami, CZ/SK diakritika, rok, žánry, jazyk, duplicity, přerušení obnovy, profilem povolená data, slabší TV. |
| 3 | P1 | TMDb Helper – rozšíření metadat a objevování | Po stabilizaci vyhledávání: porovnat existující HK TMDb klient s [oficiálním rozhraním TMDb Helper](https://github.com/jurialmunkey/plugin.video.themoviedb.helper/wiki); filmografie herců/režisérů, podobné tituly, tematické kolekce, kalendář nových epizod a podrobnější metadata/doporučení. Přednost vlastní implementaci nad povinnou závislostí; GPL-3.0 kód nekopírovat, volitelné rozhraní až po auditu. Test: přesné TMDb ID, typ a rok, CZ/SK překlad, shodná jména, stránkování a deduplikace, časové pásmo a datum epizod, profilová izolace, cache a výpadek sítě, bez Helperu, při přehrávání a na slabší Android TV; žádný zásah do vyhledávání souborů ani povinné instalace. |
| 4 | P1 | ČSFD – kompletní ověření | Otevřeno: správný titul, rok a typ film/seriál, procentní hodnocení, odkaz/QR a nabídka po zhlédnutí; shodojmenné filmy, výpadek, neplatná a chybějící odpověď. Nepřihlašovat uživatele neověřeným způsobem. |
| 5 | P1 | Animované seriály pro dospělé | Nový bod: samostatná kategorie pro Simpsonovy, Futuramu, South Park, Ricka a Mortyho; před Sportem. Test správné klasifikace, bez smíchání s anime/pohádkami a respektování profilů. |
| 6 | P1 | Rozšíření Sportu | Zachovat UFC / Oktagon; přidat F1, hokej, fotbal, šipky, kulečník, tenis, cyklistiku a MotoGP. Kategorie a relevantní metadata/legální zdroje, ověřit správné události a ročníky, ošetřit chybějící přenos. |
| 7 | P2 | Relax | Vydáno v 0.6.2.6: krb bez YouTube a šest scén přes YouTube; průvodce instalací. Ověřit časovač, přehrávání a návrat do menu na skutečném zařízení. |
| 8 | Odloženo | Internetová rádia | Odstraněno v 0.6.2.6 na žádost Marka. Návrat jen po samostatném schválení a ověření instalace a funkčnosti. |
| 9 | P2 | Live TV | Nový schválený bod: samostatná sekce, volitelné napojení na [Kodi IPTV Simple Client](https://kodi.wiki/view/Add-on:IPTV_Simple_Client) / PVR. Vlastní oprávněné M3U zdroje, XMLTV EPG, skupiny, oblíbené a aktuálně vysílaný pořad. Test: instalovaný i chybějící PVR klient, prázdný seznam, časové pásmo EPG, výpadek/přepnutí stanice, ochrana přístupových údajů a zachování TV programu bez PVR. Žádné automatické přidávání neověřených streamů ani povinná závislost. |
| 10 | P2 | YouTube | V Relax již volitelný doplněk s průvodcem instalací. Ověřit kompatibilitu, přihlášení a podporované přehrávání; nepřidávat povinnou závislost. |
| 11 | P2 | Hudební sekce (MTV / PARTY / CHILL) | Schválený bod plánu, návrh podrobností níže; nejprve ověřit YouTube na reálném Kodi. |
| 12 | P2 | Škola | Výuková videa na YouTube, rozdělení podle oborů/předmětů; samostatný návrh, bez pevného čísla verze. |
| 13 | P1 | KRA.sk (cílově 0.6.3) | Prioritní izolovaný audit a tester po kontrole 0.6.2.6. Integrace jen při potvrzení podporovaného rozhraní a oprávnění; ověřit účet, oprávněné soubory, přehrávání a chování při výpadku služby. |

| 14 | P2 | Volný čas – zájmy a chovatelství | Nový schválený bod do budoucna; tematické video katalogy, primárně CZ/SK. Rozsah, zdroje, proveditelnost a akceptace níže. |
| 15 | P2 | Dokumenty | Tematický katalog dokumentárních pořadů, prioritně CZ/SK; ověřit dostupnost a kvalitu metadat. |

### Rozšíření hlavního menu HK

Schválené pořadí hlavních obsahových položek (30. 12. 2026):
1. Filmy
2. Seriály
3. Dokumenty
4. MTV
5. Party
6. Chill
7. Vaření
8. DIY – Udělej si sám

Nejdříve stabilizace HK, potom postupné rozšiřování o nové sekce. Jde o vývojové zadání, nikoli seznam již implementovaných funkcí. Ostatní existující položky menu ani dříve schválené plány (Škola, Relax, Volný čas a další) se tím neruší; jejich přesné umístění doladit samostatně. MTV je pracovní označení.

### Hudební sekce – MTV, PARTY a CHILL

Schváleno Markem 30. 12. 2026; číslo vydání zatím neurčeno. Návrh členění:
- **MTV** – hudební videoklipy.
- **PARTY** – taneční hudba, diskotéky, DJ sety, silvestrovské mixy.
- **CHILL** – lounge, lo-fi, jazz, ambient a pohodová hudba.
- **RETRO** – 70., 80., 90. léta a milénium.
- **CZ/SK** – české a slovenské hity.
- **KONCERTY** – živá vystoupení.
- **RELAX** – stávající krb a přírodní scenérie, zachovat dosavadní samostatnou funkčnost.

Cíl: spuštění jedním kliknutím, nepřetržité přehrávání podporovaných YouTube playlistů, bez stahování nebo hostování hudby. Funkce má být volitelná a nezávislá na přehrávání filmů a seriálů. Označení MTV je pracovní název; veřejná grafika a název nesmí zaměňovat HK za oficiální službu MTV.

Akceptace: Android TV / Google TV, Windows a Android telefon; instalovaný, chybějící i zakázaný YouTube doplněk; srozumitelný návod, odmítnutí instalace bez pádu; nefunkční playlist a výpadek sítě; navazující přehrávání, ukončení a návrat do menu; respektování profilů. Stav všech nových scénářů: NEPROVEDENO.

### Volný čas – zájmy a chovatelství

Rozšíření schválené Markem 30. 12. 2026; budoucí vývoj bez přiděleného čísla verze.

- **Vaření**
- **DIY a kutilství**
- **Rybaření**
- **Chovatelství – Zvířata a mazlíčci**
  - Psi – plemena, výcvik a výchova; speciální kolekce francouzských a anglických buldočků.
  - Kočky – péče a chování.
  - Akvaristika.
  - Teraristika.
  - Papoušci a exotické ptactvo.
  - Drobní domácí mazlíčci.
  - Koně a jezdectví.
  - Hospodářská zvířata.
  - Veterinární poradna (vzdělávací videa spolehlivých odborníků, nenahrazuje individuální veterinární péči).
  - Výživa a péče.
  - Chovatelské pořady.
  - Zábavná videa se zvířaty.
- **Zahradničení**
- **Houbaření**
- **Myslivost**
- **Outdoor a camping**

#### Zdrojová a technická strategie

Priorita dle požadavku Marka: FastShare, Webshare, další podporovaná úložiště HK (zejména HellSpy), YouTube doplňkově. Pro všechny zdroje pouze podporované operace a obsah, ke kterému má uživatel oprávnění; dostupnost konkrétních témat a CZ/SK jazyků zatím neověřena. Nikoli automatický import neověřených souborů. YouTube volitelně prostřednictvím podporovaného Kodi doplňku.

Návrh: společná hierarchie tematických katalogů, CZ/SK priorita, filtrování podle druhu obsahu a tématu, deduplikace a normalizace metadat. Posoudit využití interní SQLite pro odvozenou cache, výkon a oddělení profilů. U hudební sekce a Školy rovněž prověřit dostupnost oprávněného CZ/SK obsahu z uvedených zdrojů; dosavadní návrh YouTube zachovat jako doplněk, nikoli povinnou závislost. U houbaření, veterinárních a dalších odborných témat preferovat ověřené autory; obsah je informační.

#### Etapy (návrh)

1. Audit dostupnosti jednotlivých témat a jazyka na FastShare, Webshare a HellSpy (pouze v oprávněném rozsahu); verdikt proveditelnosti pro každou oblast, žádný zásah do produkce.
2. Pilot společného tematického katalogu na omezeném počtu kategorií; ověřit přesnost výsledků, odezvu a prázdné výsledky.
3. Postupné rozšiřování o zbývající sekce a chovatelské podkategorie podle ověřené dostupnosti.
4. Regresní testy a praktická akceptace: Android TV / Google TV, Windows, Android telefon; navigace ovladačem, jazyk, duplicity, profilem povolený obsah, výpadek zdroje, bezpečný návrat a zachování funkcí filmů/seriálů. Stav: NEPROVEDENO.

### Předběžná rešerše tematických katalogů (30. 12. 2026)

Podle výsledků předaných Markem, 31 hlášených skutečných vyhledávacích dotazů. Nejde o nezávislé opakování měření ani ověřený počet českých nebo oprávněně přehratelných videí.

| Téma | FastShare | Webshare | HellSpy |
|---|---:|---:|---:|
| Dokumenty | 32+ | 628 | 64+ |
| Vaření | 32+ | 429 | 64+ |
| DIY – kutilství | 1 | 3 | 5 |
| Rybaření | 32+ | 50 | 12 |
| Chovatelství | 0 | 0 | 1 |
| MTV | 32+ | 203 | 64+ |
| Party | 32+ | 1 000 | 64+ |
| Chill | 32+ | 391 | 64+ |

FastShare/HellSpy: první dávka výsledků. Webshare: celkový počet hlášený API, možný strop 1 000. Dílčí Webshare výsledky: chov psů 132, chov koček 84, výcvik psa, 3D tisk a dílna po 1 000. Čísla se nesčítají: mohou se překrývat, zahrnovat duplicity či nesouvisející obsah. České názvy nejsou důkazem české zvukové stopy. Žádné soubory podle předané zprávy nebyly staženy ani přehrány.

Doporučené realizační pořadí po stabilizaci HK:
1. Vaření, Dokumenty, Rybaření – pilot tematických katalogů.
2. DIY a Chovatelství – jemnější členění, audit přesnosti a dostupnosti oprávněného obsahu.
3. MTV, Party a Chill – samostatný pilot, pouze podporované odkazy na oprávněný obsah; nestahovat ani nehostovat hudbu.
4. Další volnočasové kategorie a Škola odložené do navazujících etap.

Podmínka před implementací: ověřit na reprezentativním vzorku tematickou relevanci, typ média, skutečný jazyk (pokud dostupný), duplicity, přístupová oprávnění a kompatibilitu. Pilot nesmí zpomalit hlavní menu, blokovat jiné zdroje ani měnit uživatelská data. Čísla budoucích verzí neurčena. Stav ověření: NEPROVEDENO; tento zápis je pouze dokumentace předané rešerše.

### Další dříve schválené oblasti (zůstávají v backlogu)

- Inspirace z BestOnKodi schválená Markem: principy TMDb Helper (tematické seznamy, herci, filmografie a doporučení) a Radio (vyhledávání a oblíbené stanice); používat vlastní implementaci nebo až po auditu kompatibilní licencované rozhraní.
- TV program: základ Dnes / Změnit den, tematické skupiny, HBO, 14 dní dopředu / 5 zpět, samostatné načítání a oprava chyby data hotovy; funkční na Markově TV v .13. Oblíbené stanice a širší ověření EPG/PVR zůstávají v backlogu.
- Katalogy a poskytovatelé: KRA, Sledování/Sleduj a případně CZ.TOR pouze po ověření konkrétní služby, licencí a oprávněného rozhraní; neobcházet přístupová omezení.
- Hudba: koncerty – s komunitou upřesnit funkčnost existující kategorie.
- Synchronizace mezi zařízeními / NAS / WebDAV, volitelné mobilní ovládání (plán 0.7.x). Personalizace, kolekce a kalendář (0.8.x); 0.9 RC audit; 1.0 stabilní vydání. Čísla dalších etap jsou pracovní, ne závazné termíny.
- Menu z aktuální integrační větve: ponechat Moje kino, odstranit Pro tebe, Anime pod Podle žánru ve Filmech i Seriálech; Cimrman funkční dle Marka, Ostatní divadlo označené „ve vývoji“. Ověřit na TV, nepokládat automaticky za součást stabilní .27.
- Novou samostatnou dětskou sekci Marek zamítl. Zachovat stávající pohádky a dětské profily beze změny.

## Brána kvality a odpovědnosti

- **ChatGPT:** vývoj, opravy, reverzní audit a regresní testy.
- **Wilson:** projektové řízení, nezávislá QA, GitHub, kritická oponentura a kontrola akceptace.
- **Muse:** Discord, propagace a sběr praktické zpětné vazby.
- **Marek + komunita:** praktické potvrzení na skutečném Kodi/Android TV, konkrétní verze, zařízení a postup.

Používat HLEMIST GOD MODE, Lean metodiku a kuchařku. Každý úkol musí mít reprodukovatelné akceptační kritérium, záznam PASS/FAIL/NEPROVEDENO a vazbu na konkrétní commit a verzi. Bez ověření aktualizace, rollbacku, integrity a praktického testu se vývojový balíček nepovažuje za stabilní. Nové funkce nepublikovat na úkor stability; oprávněné zdroje a licence jsou povinné.

---

## Historický plán a dosavadní checklisty (zachovány pro dohledatelnost)

Následující původní plán obsahuje historická čísla verzí a tehdejší akceptační stav. Aktuální pořadí a stav jsou uvedeny výše.

0.5.2.19 – Zbývá ověřit na Android TV výsledky poskytovatelů a délku hledání s rokem i bez něj, zámky po ukončení Kodi, stahování při přehrávání a připojení stejného i jiného USB disku po restartu.

0.5.2.18 – Na TV ověřit alternativní název, části filmů a jazykové novinky s účty poskytovatelů.

0.5.2.17 – Na TV ověřit části filmů HBO, uložený program, prázdné výsledky a indexaci po vyčištění.

0.5.2.16 – Na TV ověřit přímý výběr zdrojů z HBO, shodné názvy různých ročníků a ruční hledání.

0.5.2.15 – Na TV ověřit seznam stanic, časy HBO a přechod do vyhledávání filmů.

0.5.2.14 – Na TV ověřit české i slovenské skupiny, večerní přehled a archiv PVR.

0.5.2.13 – Na Android TV ověřit krajní dny TV programu, přehrání z PVR a hlášení při chybějícím archivu.

0.5.2.12 – Ověřit na TV hledání podle dvojice názvů. Stejnojmenný film bez názvu seriálu se nesmí objevit. Samostatné mapování průběžných čísel zůstává otevřené.

0.5.2.11 – Na TV přerušit sken a ověřit doplnění chybějící epizody bez nového stažení i po restartu.

0.5.2.10 – Na TV po zapnutí doplňování stáhnout vlastní film a epizodu. Ověřit přidání bez ručního exportu, žádné duplicity po restartu a zastavení po vypnutí. Synchronizace mezi zařízeními zůstává otevřená.

0.5.2.9 – Na TV ověřit načtení filmu a epizody z NFO, spuštění ve správném profilu, odmítnutí po přepnutí profilu a opakovaný export bez duplicit. Propojení zařízení zůstává otevřené.

0.5.2.8 – Na TV ověřit, že při výpadku jednoho zdroje Lajna S02E03 najde i 2x03 a vynechá 1x03. U Solo Leveling S01E02 ověřit dostupnou verzi i vedle souboru s heslem.

0.5.2.7 – Na TV ověřit náhradní název při prázdném hledání, odmítnutí dílu 02.5 pro 02 a upozornění na heslo. Párování skrytých názvů zůstává otevřené.

0.5.2.6 – Na TV ověřit Anime v obou sekcích a Solo Leveling S01E02 bez cizích titulů. Pro skryté názvy ověřit, zda poskytovatel nabízí oprávněný index s identifikátorem titulu a dílu.

Schválené pořadí k 26. 12. 2026. Termíny vydání nejsou zatím stanoveny. Každá verze nejprve projde automatickými testy, až poté aktualizací veřejného repozitáře Kodi. Reálné testy na zařízení jsou vedeny samostatně.

| Verze | Cíl |
|---|---|
| 0.4.7 | Jazykové novinky CZ/SK, stabilita titulků, rychlost a opravy |
| 0.4.8 | Rodinné profily a dětský režim |
| 0.4.9 | Přeskočení intra, další epizoda, pokračování |
| 0.5.0 | Rozšířené vyhledávání a úpravy přehrávání |
| 0.5.1 | Stabilizace, nativní kontrola aktualizací, katalogy |
| 0.5.2 | Offline knihovna pro vlastní / výslovně povolená videa |
| Budoucí, verze neurčena | Synchronizace se SIMKL (volitelná, neověřená integrace) |
| 0.6.0 | Ovládání a vyhledávání z mobilu |
| 0.7.0 | Kalendář, kolekce a trailery |
| 1.0.0 | Stabilní vydání, kompletní audit a dokumentace |

## 0.4.7 – veřejně vydáno
- [x] Rozlišit skutečně ověřené jazykové stopy a odhady.
- [x] Zamezit zablokování aktualizací jazykových novinek při výpadku jednoho zdroje.
- [ ] Ověřit přehrávání, titulky, časové limity a odezvu na Android TV i telefonu.
- [ ] Ověřit čistou instalaci a automatickou aktualizaci ze stávající veřejné verze.
- [ ] Audit citlivých údajů: do veřejného ZIP nesmí přijít uživatelská data, tokeny, hesla ani privátní API klíče.
- [ ] Experimentální integrace kra.sk zůstává oddělená do ověření dokumentovaného a povoleného přístupu.

## 0.4.8 – veřejně vydáno jako 0.4.8.4 (dětské kino beta)
- [x] Výběr a přepínání profilů (lokálně v Kodi).
- [x] Oddělit historii, rozkoukané tituly, zhlédnuté, oblíbené a doporučení.
- [ ] Oddělit budoucí vlastní osobní hodnocení; externí katalogová hodnocení jsou společná.
- [x] Ponechat existující data hlavního profilu na původním místě.
- [ ] Ověřit zálohu všech profilů při aktualizaci na skutečném zařízení.
- [x] Zapisovat průběh přehrávání do profilu, který přehrávání spustil (offline test).
- [x] Dětské kino s ručním schvalováním konkrétních souborů WebShare a HellSpy a omezením přímých cest (offline test).
- [ ] Automatické věkové hodnocení a bezpečně ověřený trvalý identifikátor FastShare.
- [x] Rodičovská správa a odchod z dětského profilu chráněny PINem, hash se solí a omezení chybných pokusů.
- [x] Přejmenování, vratná archivace, obnovení a změna PINu.
- [x] Nápověda, README, průvodce, návod a přehled změn aktualizovány.
- [ ] Účty poskytovatelů spravuje dospělý; přístupové údaje nepatří do profilů ani do veřejného repozitáře.
- [ ] Ověřit, že údaje z jiného profilu neprosakují do dětského profilu a že přímé otevření položky neobchází filtr. Ochrana platí uvnitř HK, nikoli pro celé Kodi.

## 0.4.9 – veřejně vydáno jako 0.4.9.2 (intro beta)
- [x] Ruční čas intra po řadách a profilech; od 0.4.9.2 malé volitelné tlačítko a explicitní rychlý skok, žádná automatická detekce.
- [x] Nabídka další epizody přibližně minutu před koncem s potvrzením výběru zdroje.
- [x] Volby Přehrávání v nastavení, blokování v dětském režimu.
- [x] Aktualizace README, nápovědy, přehledu změn a [návodu k přehrávání](docs-dev/NAVOD-prehravani-049.md).
- [x] Publikace 0.4.9.2 v katalogu Kodi; 77 offline testů a kontrolní součty ověřeny.
- [ ] Integrace značek pro konkrétní skin a reálný test časové osy, malého tlačítka, rychlého skoku a ovladače na Kodi.
- [ ] Automatické rozpoznání intra bez ručních časů (budoucí rozšíření; zatím není podporované).

## Stabilizační etapa před dalšími funkcemi (audit 26. 12. 2026)
- [ ] Obnovit pozici při změně zdroje, bez záměny titulu/epizody/profilu.
- [ ] Vyřešit synchronní dialogy a čekání externích titulků před spuštěním videa; příčina historického zamrznutí není prokázána.
- [ ] Zpřesnit ČSFD párování názvu, roku i typu; obnovit nabídku uživatelského hodnocení po dokončení bezpečným odkazem.
- [ ] Ověřit konkrétní TV/telefon a provést regresní scénáře podle [úplného auditu](docs-dev/AUDIT-2026-12-26.md).
- [x] 77 původních + 18 doplňkových offline testů současného veřejného sestavení prošlo; checklist živého Kodi zůstává otevřený.

## 0.5.1 a 0.5.2 – stabilizace a offline knihovna
- [x] 0.5.1: 156 regresních testů, veřejný katalog a balíček ověřeny; Marek potvrdil funkčnost na Android TV.
- [x] 0.5.2: místní video nebo přímý oprávněný HTTP(S) odkaz; progress, zrušení, kontrola disku a oddělené seznamy filmů / seriálů.
- [x] Samostatný audit externích doplňků, bez nových povinných závislostí či automatické instalace.
- [x] 200 offline regresních testů z rozbaleného instalačního ZIPu; skutečný lokální HTTP přenos vlastního zkušebního videa, kontrola formátu, změna úložiště, zrušení a simulace odpojení/připojení.
- [x] Návod, nápověda, changelog a [protokol testů](docs-dev/TEST-052.md).
- [x] 0.5.2.5 – sjednocení dokumentace a textů nastavení ČSFD.
- [ ] Ověřit na Android TV aktualizaci na 0.5.2.5 a volbu Ano u další epizody.
- [x] Potvrdit automatický přechod 0.5.1 → 0.5.2 na skutečné Android TV bez ruční instalace.
- [ ] Potvrdit zapisovatelné USB a přehrání staženého vlastního videa po vypnutí Wi-Fi.
- [ ] Při případných regresích dodržet opravu před dalším rozšiřováním.

## Povinná dokumentace každé verze
- [ ] Aktualizovat veřejné README: správné číslo a stav veřejné/testovací verze, instalace, nové funkce a omezení.
- [ ] Aktualizovat nápovědu v doplňku (resources/help_cs.txt), přiložené README.txt a postup v průvodci i nastavení, pokud se mění ovládání.
- [ ] Aktualizovat podrobný uživatelský návod, FAQ/řešení problémů a CHANGELOG.md; zkontrolovat odkazy a soulad s reálnou funkcí.
- [ ] Aktualizovat roadmapu; odlišit offline testy od reálných testů Kodi a zveřejnění.

## Pravidla vydávání
- Přípravné sestavení nesmí automaticky měnit veřejný katalog Kodi.
- Ověřit integritu ZIP, metadata, syntaxi Pythonu a XML, regresní testy a reálné chování ve dvou zařízeních.
- Vydání musí mít jednoznačné číslo verze a poznámky ke změnám.
- Externí služby a obsah používat výhradně v souladu s oprávněními a jejich podmínkami.
