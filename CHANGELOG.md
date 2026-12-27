# Hlemist.kino – přehled změn

Aktuální vydání ověřte v [katalogu Kodi](https://hlemistcz.github.io/Hlemist.kino/addons.xml). [Úplný audit verzí 0.4.4.40–0.4.9.2 a výsledky testů](docs-dev/AUDIT-2026-12-26.md). Předchozí sestavení 0.4.8 až 0.4.8.3 byla testovací.

## 0.5.2.3 RC – potvrzené hlášení Ano na Android TV (27. 12. 2026)

- Informační oznámení již nemůže zabránit zastavení přehrávání.
- Po stisku Ano se otevírá přímo výběr zdroje dalšího dílu v okně Videos, nikoli dočasný kontejner nebo mezisložka.
- Bezpečné diagnostické značky: přijetí Ano, požadavek na výběr a vstup do cílové trasy.
- Tři nové simulace skutečné třídy dialogu: dálkové Ano, Ne a kliknutí při selhání oznámení. Celkem 284 automatizovaných testů; praktický test ještě čeká.

## 0.5.2.2 RC – cílený reverzní audit (27. 12. 2026)
- Oprava jednorázově zablokovaného dialogu další epizody: omezené opakování po chybě a přechodném výpadku vzorku času. Explicitní odmítnutí se neopakuje, zastaralé Ano již nezpůsobí navigaci po chybě či stopu.
- Zachování kontextu epizody a ověřeného následníka přes mezisložku/filter/historii; potvrzený konec seriálu oddělen od neznámého následníka. Historie prioritizuje ověřenou identitu dílu.
- Izolace chyb přehrávací služby, bezpečné logy bez URL/hesel a odmítnutí poškozených záznamů.
- Odolnější přerušení pomalého offline přenosu; opakování inicializace offline knihovny po přechodné chybě.
- 281 testů; před vydáním vyžaduje praktické ověření na Android TV. Veřejná 0.5.2 nebyla změněna.

## 0.5.2.1 RC – rozšířená offline knihovna (27. 12. 2026)
- Soukromá trvalá fronta na pozadí, pozastavení/pokračování/zrušení/opakování, obnova po restartu, ochrana proti duplicitní úloze.
- Průběh, přenesená/celková velikost, rychlost, odhad zbývajícího času, kapacita disku. Fronta se při přehrávání odkládá.
- Navázání HTTP Range pouze s kontrolou validátoru a Content-Range; při nepodporovaném rozsahu bezpečný přenos od nuly. Místní zdroj se ověřuje před navázáním.
- Vlastní místní plakáty a metadata, pozice přehrávání a explicitní volba pokračování, oddělené běžné profily.
- Podrobný [audit externích doplňků](docs-dev/AUDIT-externich-doplnku-0521.md); žádná nová povinná cizí závislost. Bez DRM, bez provider stahování.
- Kandidát RC pouze ve vývojové větvi; veřejný katalog se nemění. Skutečný test Android TV a USB je podmínkou potvrzení stabilní verze.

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
