# Hlemist.kino – plán vývoje

Etapa 1 · [Kritéria stabilizace a testování 0.5.2.21](docs-dev/STABILIZACE-05221.md). SQLite 0.6.0 čeká na dokončení etapy 1. Následují měření výkonu 0.6.1, volitelná synchronizace 0.7.0 a týdenní ověření před 1.0.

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
