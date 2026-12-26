# Hlemist.kino – přehled změn

Veřejný katalog: **0.4.9.2**. [Úplný audit verzí 0.4.4.40–0.4.9.2 a výsledky testů](docs-dev/AUDIT-2026-12-26.md). Předchozí sestavení 0.4.8 až 0.4.8.3 byla testovací.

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
