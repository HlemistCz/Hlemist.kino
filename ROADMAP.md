# Hlemist.kino – plán vývoje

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
- [x] Automatický přechod 0.5.1 → 0.5.2 na Android TV potvrzen uživatelem 27. 12. 2026 v 01:35 CET.
- [ ] Potvrdit zapisovatelné USB a přehrání staženého vlastního videa po vypnutí Wi-Fi.
- [ ] Při případných regresích dodržet opravu před dalším rozšiřováním.

## Rozšířené zadání 0.5.2.1 RC (27. 12. 2026)
- [x] Trvalá offline fronta, neblokující Kodi služba, pause/resume/cancel/retry, deduplikace a obnovení fronty po restartu; HTTP navázání bezpečně ověřeným rozsahem; data o rychlosti, zbývajícím čase, volném a obsazeném disku.
- [x] Offline knihovna: místní plakát, metadata, řady/epizody, uložení pozice a volba pokračování s jednorázovou vstupenkou.
- [x] Audit Up Next, OpenSubtitles.com/v3, SC Helper, Requests a tranzitivních knihoven: [audit](docs-dev/AUDIT-externich-doplnku-0521.md). Žádná nová povinná závislost.
- [ ] Praktický test kandidáta na Android TV (pozice, přerušení, skutečné USB, restart, vypnutá Wi-Fi). [Akceptační protokol](docs-dev/AKCEPTACE-0521.md) obsahuje potvrzený automatický přechod veřejné 0.5.2.
- [ ] Teprve po potvrzení akceptačních kritérií rozhodnout o stabilním zveřejnění vyššího čísla. Kandidát nesmí nahradit veřejnou 0.5.2 bez praktické kontroly.

## RC 0.5.2.2 – P0 reklamace nabídky další epizody
- [x] Opakováno 200 testů veřejné 0.5.2 a 261 testů RC 0.5.2.1.
- [x] Reprodukovány nedostatky v logice dialogu, kontextu epizod, historii a odolnosti služby; opraveny v kandidátovi 0.5.2.2.
- [x] Doplněny nové testy popupu, historie, callbacků, zotavení služby a pomalého přenosu.
- [ ] Ověřit konkrétní online díl na Android TV: nabídka přibližně minutu před koncem (ne poslední epizoda), Ano/Ne, návrat z historie, pokračování, další epizoda, intro a ČSFD.
- [ ] Teprve poté potvrdit stabilní vydání. Offline video zůstává bez online nabídky další epizody.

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


## RC 0.5.2.3 – potvrzené hlášení z Android TV
- [x] Marek na veřejné 0.5.2 potvrdil zobrazení okna, ale bez přechodu po Ano.
- [x] Zpevněno zastavení a cílová navigace; doplněny integrované simulace ovladače a kliknutí.
- [ ] Prakticky potvrdit přímo výběr zdrojů správného dalšího dílu na Android TV.
