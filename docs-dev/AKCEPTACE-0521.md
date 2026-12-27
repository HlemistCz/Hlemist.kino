# Akceptační protokol Hlemist.kino 0.5.2.1 RC – Android TV

Datum zahájení: 27. 12. 2026. **A01 již potvrzen uživatelem na Android TV.** Vývojový commit RC: 71343e6fa4f21331e440b30b6c9925b5b1b944b2. [GitHub Actions – 261/261 úspěšných testů](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52031448828). Veřejný katalog zůstává na 0.5.2.

## Pravidla

- Stav **PASS** = pozorovaný výsledek splňuje všechna kritéria v řádku; **FAIL** = kterýkoliv bod nesplněn; **NEOVĚŘENO** = test zatím neběžel nebo chybí vhodný zdroj/USB. Automatizovaný test nenahrazuje skutečnou TV.
- Pro video použij pouze vlastní nahrávku bez chráněné hudby nebo výslovně povolený přímý video soubor. Pro HTTP Range použij oprávněný přímý soubor se známou velikostí a podporou navázání, bez hesel, tokenů, parametrů, DRM či playlistu. Nevkládej citlivé URL, účty nebo logy s klíči do reportu.
- Neplň disk uměle; zkoušku nedostatku místa prováděj pouze s bezpečně malým samostatným zkušebním úložištěm. USB neodpojuj při zápisu důležitých souborů; odpojení během přenosu je pokryto také simulací.
- Před instalací RC měj soukromou plnou zálohu dat doplňku a uložených videí při ukončeném Kodi; běžná záloha profilů nezahrnuje offline knihovnu. Nepřeinstalovávej celé Kodi a nemaž jeho uživatelská data.

## 1. Aktualizace a instalace

| ID | Postup | Jednoznačné kritérium PASS | Stav TV |
|---|---|---|---|
| A01 | Kodi 0.5.1, automatické aktualizace povolené, restart bez ručního zásahu | Veřejná verze se sama aktualizuje na 0.5.2. | **PASS – uživatel potvrdil 27. 12. v 01:35 CET.** |
| A02 | Před RC zaznamenat aktivní profil, stav oblíbených, rozkoukané a nastavení (bez citlivých údajů), pak nainstalovat RC ZIP přímo | Informace o doplňku ukazují 0.5.2.1, stejný profil i existující data a nastavení zůstaly zachovány. | NEOVĚŘENO |
| A03 | Restartovat Kodi po instalaci RC | Hlavní nabídka se otevře; 0.5.2.1 se sama nesníží na 0.5.2; nové i původní menu jsou dostupné, bez chybového dialogu. | NEOVĚŘENO |

## 2. Stahování a fronta

| ID | Postup | Jednoznačné kritérium PASS | Stav TV |
|---|---|---|---|
| D01 | Přidat malé vlastní místní video jako film do interního úložiště | Úloha se zařadí, Kodi lze dál používat, stav dosáhne Hotovo a v knihovně vznikne právě jedna dostupná položka. | NEOVĚŘENO |
| D02 | Přidat větší oprávněné přímé video (HTTP(S), známá velikost) | Během přenosu je ve frontě vidět postup, přenesená/celková velikost; rychlost a zbývající čas tam, kde je lze zjistit. Po dokončení 100 % a video bez poškození. | NEOVĚŘENO |
| D03 | Během většího stahování procházet hlavní menu, katalogy a vrátit se do fronty | Menu zůstává ovladatelné a přenos běží mimo hlavní smyčku; žádné zamrznutí. | NEOVĚŘENO |
| D04 | Při přenesené části > 0 ručně Pozastavit, chvíli počkat a obnovit přehled | Stav Pozastaveno; po doběhnutí aktuálního čtení se další data nepřenášejí. Neúplný soubor není ve Stažených. | NEOVĚŘENO |
| D05 | Pokračovat v D04 u zdroje, který podporuje navázání s validátorem | Přenos se obnoví od bezpečné části, nesloží data různých verzí. Dokončí se 100 %, jediný soubor je přehratelný. | NEOVĚŘENO |
| D06 | Opakovat pokračování u zdroje bez podpory Range nebo po změně souboru | Přenos bezpečně začíná znovu nebo srozumitelně odmítne pokračování; nikdy nevznikne poškozený dokončený soubor. Pokud zdroj nelze připravit, nechat NEOVĚŘENO. | NEOVĚŘENO |
| D07 | Rozpracovaný přenos přerušit úplným ukončením Kodi a restartem | Úloha a bezpečně uložená část se obnoví z trvalé fronty. Podporovaný zdroj pokračuje; nepodporovaný začne bezpečně od nuly. Žádné duplicitní položky. | NEOVĚŘENO |
| D08 | V průběhu přenosu odpojit síť, znovu ji připojit; vyčkat na opakování nebo zvolit Opakovat | Aplikace nespadne, stav oznamuje přerušení/čekání. Po návratu sítě lze bezpečně přenos dokončit; žádné ztracené hotové video. | NEOVĚŘENO |
| D09 | Přenos zrušit po přenesení části souboru | Stav Zrušeno; položka se neobjeví ve Stažených. Původní zdroj a jiné stažené soubory se nezmění. | NEOVĚŘENO |
| D10 | Znovu stejný oprávněný odkaz a stejné zadání přidat do aktivní fronty nebo knihovny | Nevznikne dvojitá aktivní úloha ani se nepřepíše hotový soubor. | NEOVĚŘENO |
| D11 | Zahájit přenos a pustit oprávněné video v Kodi; následně přehrávání ukončit | Přenos se při přehrávání bezpečně odloží, samotné přehrávání není blokováno; po ukončení se fronta obnoví. | NEOVĚŘENO |
| D12 | Ve frontě zvolit detail živého průběhu a zavřít dialog | Zobrazuje se aktuální stav; zavření monitoru nezruší přenos, ruční Zrušit funguje samostatně. | NEOVĚŘENO |

## 3. Úložiště

| ID | Postup | Jednoznačné kritérium PASS | Stav TV |
|---|---|---|---|
| S01 | Otevřít Aktuální úložiště a volné místo | Jsou zobrazeny celkem, obsazeno a volno; hodnoty odpovídají dostupnému disku přibližně po zaokrouhlení. | NEOVĚŘENO |
| S02 | Vybrat dostupnou zapisovatelnou složku USB a dokončit malý oprávněný soubor | Volba projde kontrolou skutečného zápisu; soubor se uloží a přehraje z USB, dřívější interní soubory zůstávají nedotčeny. | NEOVĚŘENO |
| S03 | Ukončit přenos/přehrávání, bezpečně odpojit USB, otevřít knihovnu | USB záznam zůstane evidovaný jako nedostupný. Pokus o playback nedostupné položky přehledně selže; nic se automaticky nemaže ani nepřepisuje. | NEOVĚŘENO |
| S04 | Znovu připojit stejné USB na stejné dostupné místo | Pokud se identita úložiště nezměnila, položka je opět dostupná a přehratelná. Při jiné identitě je bezpečně nedostupná, neohrozí jiný disk. | NEOVĚŘENO |
| S05 | Vybrat známé nepřístupné/nezapisovatelné úložiště, pokud je k dispozici | Volba je odmítnuta s popisem chyby, původní výběr a soubory se nemění. | NEOVĚŘENO |
| S06 | Bezpečně otestovat zdroj větší než volné místo na samostatném zkušebním disku | Úloha nezačne nebezpečně zaplňovat disk; zobrazí se problém s přenosem/úložištěm, po uvolnění místa jde opakovat. Žádná hotová poškozená položka. | NEOVĚŘENO |

## 4. Offline knihovna, metadata a pozice

| ID | Postup | Jednoznačné kritérium PASS | Stav TV |
|---|---|---|---|
| L01 | Uložit vlastní video jako film a jiné jako sérii s řadou a epizodou | Film je ve Stažených filmech; epizoda ve Stažených seriálech → správný seriál → řada. Názvy odpovídají zadaným metadatům. | NEOVĚŘENO |
| L02 | Z kontextového menu upravit název, rok, popis a přidat vlastní platný místní JPG/PNG | Detail se zobrazí, plakát je lokální a přetrvá restart. Původní obrázek nebyl smazán ani změněn. | NEOVĚŘENO |
| L03 | Po restartu vypnout Wi-Fi/síť; otevřít a přehrát D01 i epizodu L01 | Oba soubory se přehrají bez přihlášení k externí službě; katalog ani síťová oprávnění neblokují offline playback. | NEOVĚŘENO |
| L04 | U videa delšího než 2 minuty zastavit po minimálně 30 s, restartovat Kodi a vybrat Pokračovat | Nabídka ukáže uloženou pozici; přehrávač začne přibližně na stejné pozici (tolerance několik sekund). Nenastane nekonečný seek. | NEOVĚŘENO |
| L05 | U stejného videa vybrat Od začátku a následně dokončit přehrávání | Přehrávání začne od začátku. Po přirozeném skončení se nezobrazuje stará rozkoukaná pozice. | NEOVĚŘENO |
| L06 | V kontextovém menu odstranit testovací kopii, nejprve potvrzení odmítnout, pak potvrdit | Odmítnutí nic nezmění. Potvrzení odstraní právě danou uloženou kopii i její evidenci; originální vlastní soubor a jiné položky se nezmění. | NEOVĚŘENO |
| L07 | Přepnout na jiný běžný profil / již existující dětský profil | Cizí offline knihovna se nezobrazí; dítě nemá přístup k offline frontě ani uloženým cizím videím. Vrácení do původního profilu obnoví vlastní seznam. | NEOVĚŘENO |

## 5. Regrese původních funkcí

| ID | Postup | Jednoznačné kritérium PASS | Stav TV |
|---|---|---|---|
| R01 | Vyhledat známý film a seriál podle názvu | Zobrazí se správný titul/karty a seriál vede na správné řady a díly, ne na nesouvisející tituly. | NEOVĚŘENO |
| R02 | Otevřít TOP 10 a TOP 30 filmů i seriálů | Nabídka se načte, zachová filtr a stránkování; nejsou neočekávané chybové dialogy. Pokud API neposkytne 30 platných titulů, zobrazení menšího počtu není samo o sobě chyba. | NEOVĚŘENO |
| R03 | Projít katalog a několik stran vpřed/zpět | Nenaruší se navigace ani aktivní filtry, položky se nesplétají mezi stránkami. | NEOVĚŘENO |
| R04 | Oprávněný testovací díl s označeným intrem; stisknout Ano/OK | Nabídka se zobrazí v příslušném úseku, skok jen po povelu, jednorázově; odmítnutí nepřeskočí video. | NEOVĚŘENO |
| R05 | Zastavit oprávněný online testovací film v polovině a znovu otevřít | Původní pokračování ve sledování zachová správný titul/pozici, volba Od začátku ji respektuje. | NEOVĚŘENO |
| R06 | Oprávněný seriál poblíž konce, Ano i Ne na nabídku další epizody | Ano otevře správný další díl/výběr, Ne pokračování nespustí. Okno se neduplikuje ani nezablokuje Kodi. | NEOVĚŘENO |
| R07 | Přidat a odebrat položku z oblíbených; restart Kodi | Oblíbené jsou správné v daném profilu a restart je neztratí. | NEOVĚŘENO |
| R08 | Oprávněné testovací video s CZ/SK a další zvukovou stopou | Volba jazyka funguje podle preference, ruční volba zůstává dostupná. | NEOVĚŘENO |
| R09 | Vlastní/povolené SRT titulky a video bez titulkové stopy | Titulky lze vybrat a zobrazit; nenastane zamrznutí ani nucené přihlášení při offline playbacku. | NEOVĚŘENO |
| R10 | U oprávněného titulu s více dostupnými zdroji/kvalitami zvolit správnou variantu | Nabídka kvality se otevírá a zvolená oprávněná varianta se přehraje; žádné rušení novou frontou. | NEOVĚŘENO |
| R11 | Oprávněný film dokončit s povoleným hodnocením ČSFD | Okno hodnocení se objeví dle dosavadního chování, nezasáhne do Ano/Ne další epizody. | NEOVĚŘENO |

## Vyhodnocení a podmínka vydání

Zaznamenej výsledky ID jako například `D01 PASS, D04 FAIL (stav zůstal Running po 30 s)`. U FAIL doplň verzi Kodi, typ TV, způsob úložiště a bezpečný popis toho, co přesně nastalo, bez přístupových údajů. U NEOVĚŘENO nevymýšlíme výsledek. Každý FAIL se vyšetří a po opravě zopakuje. Všechny kritické funkce musí mít reálný PASS nebo výslovně dokumentované omezení, které uživatel akceptuje. RC se do živého katalogu nevydává jako stabilní, dokud není tato podmínka splněna.

[Podrobný protokol RC, limity a návrat](RC-0521.md) · [Audit externích závislostí](AUDIT-externich-doplnku-0521.md) · [ZIP RC v GitHub Actions](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52031448828)
