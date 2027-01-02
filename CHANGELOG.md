# Hlemist.kino – přehled změn


- Stabilizace vyhledávání a zpracování neúplných výsledků.
- Rychlejší menu, aktualizace identifikace verze a tolerantnější filmový filtr.
- Opravy automatického zálohování profilů a porovnávání verzí.
- Odstranění sezónní PF obrazovky a hudby, návrat původní ikony.
- Zachování samostatného oznámení aktualizace s Discordem a Ko-fi.

Ověření kandidáta TEST 5: 61 lokálních testů PASS, živý test úvodního okna PASS.
Předchozí TEST 2: 8/8 živých kontrol PASS. Vznik automatické zálohy na TV nebyl ověřen; ruční záloha fungovala. Majitel vydání s tímto omezením schválil.
Veřejný ZIP se od TEST 5 liší pouze číslem verze a jeho označením v addon.xml.
Uživatelé .51.5 mohou ponechat testovací sestavení do další aktualizace.

## 0.6.2.44 – 31. 12. 2026

- Nová grafika položky Hudba v modro-oranžovém stylu.
- Přepracovaná Nápověda: osm krátkých tematických oken namísto nepřehledné historie verzí.
- Zachován katalog Hudby, rozšířený Sport a PF 2027 s hudbou.
- Odlehčené obrázky, instalační ZIP 13,7 MB. Kód doplňku a zvukové soubory v odlehčení beze změn.
- Uživatelsky potvrzené fungování na Android TV; automatická aktualizace a živé zdroje vyžadují další ověření.


Aktuální vydání ověřte v [katalogu Kodi](https://hlemistcz.github.io/Hlemist.kino/addons.xml). [Úplný audit verzí 0.4.4.40–0.4.9.2 a výsledky testů](docs-dev/AUDIT-2026-12-26.md). Předchozí sestavení 0.4.8 až 0.4.8.3 byla testovací.

## 0.6.2.7 – komunitní vydání

- Relax bez YouTube: odstraněny odkazy, průvodce instalací, nastavení i automatická nabídka instalace. Krb, časovač a offline zůstávají. Šest témat je pouze pod vyhledáváním zapnutých zdrojů.
- Sjednocená nápověda; licence a oznámení dle již schválené politiky vlastního kódu. Bez změny uživatelských dat nebo platnosti verze.
- 19/19 nových testů, širší srovnání: 708/718 oproti 706/718 u 0.6.2.6, bez nových neúspěchů. Nejde o potvrzení reálné funkčnosti na zařízení.
- [Podrobnosti](docs-dev/RELEASE-0627.md).

## 0.6.2.6 – komunitní vydání

- Rádio odstraněno, včetně závislosti.
- Relax: krb a šest YouTube scén; návod a instalace YouTube prostřednictvím Kodi podle potřeby.
- Platnost verze 60 dní (do 28. 2. 2027); upozornění je informativní.
- Okno po aktualizaci odkazuje na https://hlemist.cz (Discord a další informace).
- Původní ZIP ověřen SHA-256; 34 lokálních testů (statická kontrola a simulace Kodi), z toho 33 přenositelných do repozitáře. Reálné přehrávání a aktualizace na TV, PC a telefonu zatím nepotvrzeny.
- Předchozí balíčky ponechány pro návrat.

## 0.6.1.16 – 29. 12. 2026 (stabilní vydání)

Sjednocený aktuální návod v doplňku (README.txt a resources/help_cs.txt), na GitHubu, přehled změn, roadmapa, testovací protokol a návrh pro Muse/Discord. Obsahuje změny od veřejné stabilní 0.5.2.27, včetně 0.6.0 a všech meziverzí 0.6.1. Žádné nové funkční zásahy do přehrávání; nový ZIP má vlastní číslo. 635 aktuálních + 83 historických testů lokálně, celkem 718 PASS. Povýšeno rozhodnutím Marka z ruční bety na stabilní aktualizaci. Použit stejný bitově ověřený ZIP bez přepakování pod existujícím číslem; původní označení komunitní test může v nápovědě zůstat. Návrat na .27 je zachován; praktická kontrola všech funkcí zatím není dokončena. CI 3.8/3.11/3.12 zelené, ZIP po zveřejnění ověřen.

## 0.6.1.15 (komunitní test)
- Paleta podle připomínky Otik69: 4K žlutá/zlatá, 1080p zelená, 720p modrá, SD šedobílá.
- Přehledné krátké řádky s kvalitou, jazykem, velikostí a zkratkou zdroje, úplné názvy a technické údaje v Informacích. Identita souboru a přehrávání nezměněny.
- 633 aktuálních + 83 historických testů; CI 3.8/3.11/3.12 zelené, ZIP ověřen. [330979c6b](https://github.com/HlemistCz/Hlemist.kino/commit/330979c6b).

## 0.6.1.14 (komunitní test)
- Pokročilý filtr katalogu (žánr, rok, pořadí) a souborů (kvalita, jazyk, rok, označení HDR/DV, Atmos, kodek, velikost, odhad datového toku, pořadí).
- Kombinace voleb, Použít, Reset, Zrušit, Uložit/Načíst předvolbu odděleně podle profilu a typu výpisu. V záloze profilu bez citlivých zdrojových odkazů. Technické značky jsou pouze odhady.
- 629 + 83 testů, CI zelené. [44b93b339](https://github.com/HlemistCz/Hlemist.kino/commit/44b93b339).

## 0.6.1.13 (komunitní test)
- Oprava konkrétního pádu `datetime.strptime` v Kodi (TypeError na řádku 31 tv_stations.py); ošetřeny i časy PVR. Dvě regresní reprodukce před opravou selhaly, po opravě prošly.
- 622 + 83 testů, CI zelené; Marek potvrdil funkčnost TV programu na skutečné televizi. [7c325cf63](https://github.com/HlemistCz/Hlemist.kino/commit/7c325cf63).

## 0.6.1.12 (komunitní test)
- Menu TV skupin bez sítě, samostatné načítání vybrané skupiny, volitelné všechny stanice, bezpečný typ chyby a modul/řádek, opakování a návrat.
- 620 + 83 testů, CI zelené. [2a02259fd](https://github.com/HlemistCz/Hlemist.kino/commit/2a02259fd).

## 0.6.1.11 (komunitní test)
- Výběr filmu/epizody rovnou do dostupných souborů s filtrem nahoře; bez mezisložky Dostupné soubory. Při změně filtru zůstává epizoda a identifikace dalšího dílu. Žádné automatické přehrání.
- 616 + 83 testů, CI zelené. [62041208c](https://github.com/HlemistCz/Hlemist.kino/commit/62041208c).

## 0.6.1.10 (komunitní test)
- Odolnější TV výpis: izolace výpadků skupin, omezení vlivu PVR a vláken. A–Z rozlišuje prázdnou/nečitelnou místní knihovnu a spouští import z reálné instalační cesty; zachovává platný snímek při neúplných datech.
- 614 + 83 testů, CI zelené. [fdddf8331](https://github.com/HlemistCz/Hlemist.kino/commit/fdddf8331).

## 0.6.1.9 (komunitní test)
- Novinky rovnou otevřou měsíční katalog, horní filtr zachová sedm původních voleb a stav při navigaci.
- 604 + 83 testů, CI zelené. [f5d0dc319](https://github.com/HlemistCz/Hlemist.kino/commit/f5d0dc319).

## 0.6.1.8 (komunitní test)
- Lokální A–Z na SQLite: hlavní menu, CZ/SK i originální aliasy, 0–9, diakritika, bez duplicit pod jedním písmenem, filtry včetně zvuku/titulků/rozlišení ze známých metadat, ověření snímku. Celý online katalog není podporován.
- 597 + 83 testů, CI zelené. [7cdce7443](https://github.com/HlemistCz/Hlemist.kino/commit/7cdce7443).

## 0.6.1.7 (vývoj)
- Anime přesunuto do Podle žánru v obou sekcích. Ošetřen omezený souběh zámků i při alternativních cestách cache; regresní stres testy zápisu.
- Po stabilizaci 586 + 83 testů, CI zelené. [96380bd39](https://github.com/HlemistCz/Hlemist.kino/commit/96380bd39).

## 0.6.1.6 (vývoj)
- Moje kino vráceno do hlavního menu, samostatná položka Pro tebe odstraněna z nabídek. [0f71d2373](https://github.com/HlemistCz/Hlemist.kino/commit/0f71d2373).

Praktické potvrzení pro každou změnu viz [testovací protokol](docs-dev/TEST-061.md). Konečné vydání je podmíněno praktickou akceptací.

## 0.6.1.5 (vývoj)
- Ostatní divadlo (ve vývoji), místní katalog a párování inscenací. [710a71fcd](https://github.com/HlemistCz/Hlemist.kino/commit/710a71fcd).

## 0.6.1.4 (vývoj)
- Vyřazení epizod a duplicit v předvolbách divadelních her. [8802a217c](https://github.com/HlemistCz/Hlemist.kino/commit/8802a217c).

## 0.6.1.3 (vývoj)
- Osobní seznamy ve Filmech a Seriálech; Česká divadla rozdělena na Cimrmana a Ostatní divadlo. [5125dce66](https://github.com/HlemistCz/Hlemist.kino/commit/5125dce66).

## 0.6.1.2 (vývoj)
- Domácí vánoční filmy filtrované před stránkováním. [2045749e5](https://github.com/HlemistCz/Hlemist.kino/commit/2045749e5).

## 0.6.1.1 (vývoj)
- Český a slovenský výběr bez blokujícího dialogu ČSFD. [04f5d4e80](https://github.com/HlemistCz/Hlemist.kino/commit/04f5d4e80).

## 0.6.1 (pilot)
- Interní místní A–Z index, řízená obnova, filtry; Fantasy ve Filmech, Sci-fi a fantasy u Seriálů. 563 aktuálních + 83 historických testů v pilotu. [a9f5cc065](https://github.com/HlemistCz/Hlemist.kino/commit/a9f5cc065).

## 0.6.0.1 (Beta 2)
- Ošetření neplatných znaků v jazykových Novinkách, poškozeného stavu skenování a bezpečné údržby lokálních databází. [d15e317d3](https://github.com/HlemistCz/Hlemist.kino/commit/d15e317d3).

## 0.6.0 (SQLite beta)
- Interní SQLite pro odvozenou mezipaměť jazykových Novinek; zachování samostatného stáří zdrojů, bezpečné oddělení účtu/profilu, validace, migrace a obnova dat. Nejde o přepis Kodi databází nebo všech osobních dat.
- Sjednocené zámky, ochrana souběžných zápisů, úklid dočasných kopií po přerušení operace. [d5203e979](https://github.com/HlemistCz/Hlemist.kino/commit/d5203e979), [46392b85b](https://github.com/HlemistCz/Hlemist.kino/commit/46392b85b).

## 0.5.2.27 – 28. 12. 2026

- Odložená kontrola jazykových Novinek se po přehrávání znovu zkusí do 30 sekund. Při výpadku TMDb se stejná dávka zkontroluje znovu, aby nedošlo k přeskakování položek.
- Zachováno rozlišení CZ/SK dabingu a titulků; dostupnost oprávněných souborů závisí na externích službách a účtu.
- Ověření 29. 12.: 437/437 aktuálních a 83/83 historických automatických testů na Pythonu 3.12; skutečný veřejný ZIP .27, manifest, katalog, MD5 a SHA-256 souhlasí. Komunitní ověření konkrétních jazykových Novinek na Kodi/Android TV nadále potřebné.
- GitHub Release má odpovídat již vydanému instalačnímu balíčku .27, nikoli vývojové 0.6.0.

## 0.5.2.26 – 28. 12. 2026

- Odolnější výpis řad, dílů a žánrů při vadných odpovědích TMDb; doplněn regresní test.

## 0.5.2.25 – 28. 12. 2026

- Záložní katalog žánrů, přesnější diagnostika chyb FastShare a možnost zopakovat hledání epizody bez filtrů.
- Alternativní cesta z oblíbených při nedostupných řadách a epizodách, oddělení filtrů jednotlivých dotazů a zobrazení začátku i konce intra.

## 0.5.2.24 – 28. 12. 2026

- Běžná aktualizace z původního repozitáře. Uživatelé .23 mohou vybrat .24 z původního repozitáře HK.
- Ochrana rozkoukanosti a zhlédnutých položek při přerušení zápisu, kontrola obnovy profilu a souběžných změn.
- Záloha offline indexu, knihovny a fronty bez zdrojových odkazů. Videa zálohujte zvlášť. Nedokončené úlohy po obnově přidejte znovu.
- Opravy diagnostiky služeb, omezení cache hodnocení a ukončování Kodi.

## 0.5.2.19 – 27. 12. 2026

Prošlo 369 automatizovaných testů. Android TV, přihlášené účty poskytovatelů a fyzické USB disky FAT/exFAT zatím nebyly prakticky ověřeny.

HK lépe rozlišuje pokračování filmů bez roku, ukázky a rozporná čísla epizod. Při výpadku další stránky Webshare ponechá načtené výsledky a neuloží neúplné počty dílů na 12 hodin. Poškozené počty načte znovu. Když server opakovaně ignoruje požadavek na pokračování přenosu, stažení stejných dat od začátku už nevynuluje počet neúspěšných pokusů.

Filmy se hledají s rokem i bez něj. HK rozpozná více zápisů názvů a epizod. Systém uvolní zámky po ukončení procesu. Při obnovitelném stahování se počítají výpadky bez pokroku. U filmu z katalogu může HK projít až dvě stránky Webshare na dotaz. Výsledky označené „Možná shoda“ najdeš na konci. Při prázdném výběru zkus „Hledat bez filtru názvu a roku“. U seriálů HK odvodí průběžné číslo z dostupných počtů epizod předchozích řad. Ve sportu otevřeš další blok přes „Vyšší čísla“. Jde o hledání podle čísla, nikoli potvrzení konání turnaje. Fronta upozorní, pokud server neposkytne údaje potřebné k bezpečné obnově. Po přerušení pak HK začne od začátku. Po pěti pokusech bez obnovitelného pokroku se úloha zastaví. Kontrola pozastavení doplňku má krátkou mezipaměť. Obecné označení dabingu už neznamená CZ/SK.

## 0.5.2.18 – 27. 12. 2026

Při neúspěšném hledání filmu HK zkusí ještě jeden alternativní název, pokud ho zná. U souborů sjednotí zápisy (1) a 1. část. Jazykové novinky rozliší chybějící soubory od chybějící jazykové varianty. Pokud HK zná jen titulky, odhadne dabing podle názvu souboru.

## 0.5.2.17 – 27. 12. 2026

TV program rozlišuje zápisy (1) a 1. část jako tentýž díl. Při výpadku nabídne označený uložený program pro daný den. Poškozená data načte znovu. U filmů HK vysvětlí prázdný výsledek. Zapnutá automatická indexace po šesti hodinách znovu ověří položky v Kodi.

## 0.5.2.16 – 27. 12. 2026

TV program zobrazuje rok výroby, pokud je uveden u filmu. Při jediné přesné shodě názvu a roku se otevře rovnou výběr zdrojů. Bez roku nebo při více shodách vyber správný titul. Podobné názvy zobrazí až volba Hledat ručně v katalogu.

## 0.5.2.15 – 27. 12. 2026

TV program otevře dnešní seznam stanic s počtem filmů. Filmové stanice včetně HBO jsou nahoře. Vyber stanici a pak film podle začátku od 00:00 do 23:00 včetně. Výběr filmu otevře hledání v HK. Program nezahrnuje předplatné ani přímý přenos. Přes Změnit den lze vybrat 5 dní zpět až 14 dní dopředu. Seriály a všechny časy najdeš pod Kompletní program, seriály a archiv PVR.

## 0.5.2.14 – 27. 12. 2026

TV program bez PVR nabízí české, slovenské a tematické stanice. Zvol skupinu, den a stanici nebo přehled Právě běží či Večer od 20:00. Časy a názvy pořadů se načítají z TV programu iDNES.cz na hodinu do zařízení. Dostupnost se liší podle dne a stanice. Pro zpětné přehrání vyber stanici označenou TV služba Kodi.

## 0.5.2.13 – 27. 12. 2026

TV program v hlavním menu nabízí 5 dní zpět, dnešek a 14 dní dopředu. Vyber stanici a den. U TV služby Kodi (PVR) lze zkusit přehrát skončený pořad, pokud to podporuje poskytovatel a předplatné. Rozsah dat závisí na zdroji. V nastavení PVR a živého vysílání v Kodi nastav ukládání programu alespoň na 5 dní zpět a 14 dní dopředu. Samostatné stanice ČT nabízejí popis a odkazy, nikoli přehrávání. ČT povoluje jeden nový dotaz za minutu a od 1. 1. 2027 budou minulé dny dostupné jen z dříve načtených dat nebo přes PVR. Značka +1 znamená vysílání po půlnoci dalšího dne.

## 0.5.2.12 – 27. 12. 2026

Při výběru dílu z katalogu může HK po neúspěšném hledání podle čísla zkusit název seriálu spolu s názvem epizody. Uzná i průběžné číslo mezi názvy. Samotné průběžné číslo k přiřazení nestačí.

## 0.5.2.11 – 27. 12. 2026

HK po skenu ověří přítomnost všech očekávaných odkazů v knihovně Kodi. Pokud některý chybí, sken zopakuje i bez dalšího stažení. Interval mezi pokusy roste od 30 sekund do 30 minut.

## 0.5.2.10 – 27. 12. 2026

Po ručním exportu a přidání zdrojů můžeš v nabídce Offline zapnout automatické doplňování knihovny Kodi. Výchozí stav je vypnuto pro každý profil HK. Po dokončení fronty a mimo přehrávání HK doplní odkazy a požádá Kodi o načtení změněné složky. Použij přesné cesty z exportu jako samostatné zdroje, nikoli jejich nadřazenou složku. Vypnutí ponechá dosavadní položky. Nejde o synchronizaci mezi zařízeními. Pro změnu popisu použij ruční export a obnov informace v Kodi.

## 0.5.2.9 – 27. 12. 2026

V nabídce Stažené filmy a seriály / Offline zvol Exportovat do knihovny Kodi. HK vytvoří odkazy STRM a popisy NFO dostupných videí bez kopírování videí. Export je ruční a ponechává starší odkazy.

## 0.5.2.8 – 27. 12. 2026

Když některá služba neodpoví nebo najde jen soubor chráněný heslem, HK pokračuje v hledání epizody u dostupných zdrojů. Od druhé řady zkusí také zápis 2x03 místo S02E03.

## 0.5.2.7 – 27. 12. 2026

Pokud hledání epizody nic nenajde, HK může zkusit další název seriálu z TMDb. Při výběru dílu vyřadí rozporná čísla řad a epizod. Webshare soubory označené jako chráněné heslem HK přeskočí a oznámí jejich počet.

## 0.5.2.6 – 27. 12. 2026

Ve Filmech i Seriálech otevři Anime pro japonsky mluvené animované tituly z TMDb. Pro konkrétní díl zvol Seriály → Hledat seriál → název → řada → díl. HK kontroluje název a číslo dílu. U první řady zkusí při prázdném výsledku také samotné číslo za názvem. Bez čitelného názvu nebo dostupných údajů o titulu nelze soubor spolehlivě přiřadit.

## 0.5.2.5 – 27. 12. 2026

Sjednoceny návody na GitHubu, README v ZIPu a česká nápověda. Doplněna správa fronty, postup při chybějících zdrojích a vysvětlení QR hodnocení pouze u filmů. Přehrávač se oproti 0.5.2.4 nezměnil.

## 0.5.2.4 – 27. 12. 2026
Po volbě Ano se otevře výběr zdroje dalšího dílu. Při prázdném výsledku lze hledání zopakovat nebo se vrátit na seznam dílů. QR hodnocení ČSFD zůstává pouze u filmů. Rozšířena offline knihovna a obnova fronty. Ověření přechodu na Android TV čeká.

## 0.5.2 – offline sledování (27. 12. 2026)
- Samostatná offline knihovna běžného profilu: Stažené filmy, Stažené seriály → řady → epizody.
- Uložení pouze vlastní nebo výslovně povolené kopie přímého video souboru z HTTP(S) nebo místního souboru, po výslovném potvrzení; žádné automatické stahování poskytovatelských výsledků ani obcházení DRM.
- Ukazatel přenesených dat a procent, zrušení, neúplný soubor se nepublikuje do knihovny.
- Volba existující zapisovatelné místní složky nebo USB, kontrola volného místa a bezpečná práce s odpojeným médiem.
- Přehrávání uloženého souboru přímo z jeho místní cesty, bez dotazů na katalog nebo poskytovatele.
- Oddělení od rodičovských profilů, bez ukládání zdrojového odkazu či přihlašovacích údajů. Předchozí stabilizační opravy a nativní aktualizace z 0.5.1 zachovány.
- [Návod na offline režim](docs-dev/NAVOD-offline-052.md) a [audit externích doplňků](docs-dev/AUDIT-externich-doplnku-052.md). Skutečná instalace 0.5.2, USB a přehrávání offline na Android TV vyžadují ověření na zařízení.

## 0.5.1 – stabilizační vydání (27. 12. 2026)
- Kodi požádá o standardní kontrolu repozitářů po 20 s od startu služby; při přehrávání odloží kontrolu, při vypnutých aktualizacích ji neprovádí. Žádné přímé stahování ani změna nastavení Kodi.
- Diagnostika porovnává skutečný veřejný katalog Kodi s jeho SHA-256, nikoliv seznam pracovních balíčků.
- Ruční hledání filmu otevře katalog titulů; výběr zachovává identitu, název a rok. Rok filtru lze zadat v závorce.
- TOP 10 / TOP 30 nezdržují externí hodnocení po jednotlivých položkách. Zachováno pořadí podle TMDb, filtrování seriálů a částečný výsledek při chybě další stránky.
- Opravené stránkování, bezpečné ukončení pokusů o zobrazení intra a zachování priorit dialogů.
- Offline regresní testy jsou součástí sestavování. Android TV, reálné přehrávání a přechod mezi skutečně vydanými verzemi zbývá ověřit na zařízení.
- První přechod z 0.5.0 může vyžadovat ruční kontrolu aktualizace; nový spouštěcí mechanismus se aktivuje až po instalaci 0.5.1.

## 0.5.0 – veřejné vydání (26. 12. 2026)
- Úpravy vyhledávání, širokoúhlého rozlišení, jazykových stop, titulků a QR hodnocení.

## 0.4.9.2 – veřejné vydání (intro beta, 26. 12. 2026)
- Malé tlačítko Přeskočit intro vpravo dole, jednorázově během označeného úseku; potvrzení OK/dotykem, Zpět zavře bez skoku.
- Samostatný přepínač malého tlačítka. Experimentální značky a zkratka zachovány.
- 77 offline testů prošlo; vizuál a ovládání v živém Kodi neověřeny.
- Nový veřejný ZIP neobsahuje předvyplněný klíč OpenSubtitles; podle potřeby vložte vlastní v nastavení. Katalog Kodi a kontrolní součty byly ověřeny.

## 0.4.9.1 – testovací
- Odstraněn dotaz při intru. Značky pro kompatibilní skin, rychlý skok pouze na výslovný povel.
- Experimentální fragment a volitelná klávesová zkratka; bez automatické úpravy skinu.
- 66 offline testů prošlo; zobrazení a ovladač v živém Kodi neověřeny.

## 0.4.9 – testovací
- Ruční nastavení časů intra po řadách a profilech; přeskočení jen po potvrzení.
- Další epizoda přibližně minutu před koncem, s volbou Ano/Ne a výběrem zdroje.
- V nastavení Přehrávání lze obě nabídky vypnout; dětský režim je nenabízí.
- Aktualizovány nápověda, README a [návod](docs-dev/NAVOD-prehravani-049.md). 64 offline testů prošlo, reálné Kodi ještě neověřeno.

## 0.4.8.4 – veřejně vydáno (26. 12. 2026)
- Rodinné profily, přejmenování, archivace/obnovení, správa rodičovského PINu a oddělené osobní seznamy.
- Dětské kino je beta funkce; ruční schvalování souborů WebShare a HellSpy, bez automatického věkového hodnocení a FastShare.
- Úspěšné automatické sestavení a zveřejnění katalogu Kodi.
- Sjednocený instalační návod, nápověda v doplňku a README; podrobné postupy a řešení obtíží.
- Dokumentační kontrola před každým budoucím vydáním.
- Beze změny přehrávacího kódu. 50/50 offline regresních testů prošlo, reálné Kodi zatím neověřeno.

## 0.4.8.3 – testovací
- Přejmenování, vratná archivace a obnovení profilů beze ztráty dat.
- Změna rodičovského PINu. Správa profilů vyžaduje PIN, pokud existuje.

## 0.4.8.2 – testovací
- Dětské kino s šestimístným PINem, časovým omezením chybných pokusů a ručním schvalováním souborů WebShare a HellSpy.
- Volné hledání a přímé cesty k neschváleným souborům jsou v HK blokovány.
- Omezení: bez automatického věkového hodnocení a bez schvalování FastShare; nechrání celé Kodi.

## 0.4.8.1 – testovací
- Správa profilů v nastavení, průvodci a nápovědě.

## 0.4.8 – testovací
- Až osm místních profilů; oddělená historie, rozkoukané pořady, zhlédnuté, oblíbené a doporučení.
- Hlavní profil zachová původní data.

## 0.4.7 – veřejně vydáno
- Odolnější aktualizace jazykových novinek při výpadku zdroje, přesnější jazykový filtr a oprava nastavení WebShare.
- Automatické sestavení a publikace katalogu Kodi prošly.

## 0.4.6.2 – experiment (nevydáno veřejně)
- Experimentální kra.sk pro vlastní soubory; živé API neověřeno. Nepřeneseno do 0.4.7.

## 0.4.6.1 – předchozí veřejné vydání
- Navigace předchozí/další/hlavní menu, procházení kandidátů jazykových novinek bez falešného potvrzení dabingu.
- Zachován parser ČSFD z 0.4.6.

## 0.4.6 – veřejné vydání
- Rozšířené rozpoznávání odkazů ČSFD a kratší cache neúspěšných výsledků.
- Základ byl 0.4.5.6; testovací změny 0.4.5.7–0.4.5.10 nebyly přeneseny. Viz úplný audit.

[Instalace](README.md) · [Návod k profilům](docs-dev/NAVOD-rodinne-profily.md) · [Plán vývoje](ROADMAP.md)
