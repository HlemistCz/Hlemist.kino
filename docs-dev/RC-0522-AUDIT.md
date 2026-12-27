# RC 0.5.2.2 – reverzní audit a oprava nabídky další epizody

Dne 27. 12. 2026 uživatel oznámil, že se pravděpodobně neukázalo okno dalšího dílu. Přesná instalovaná verze a konkrétní epizoda při hlášení nebyly potvrzeny. Automatická aktualizace 0.5.1 → veřejná 0.5.2 byla uživatelem potvrzena dříve.

## Zopakované kontroly a zjištění

- Veřejný ZIP 0.5.2, živý katalog a SHA-256 ověřeny znovu. Rozbalená distribuce odpovídá zdrojům GitHubu, 200/200 testů.
- RC 0.5.2.1 znovu sestavena ze zdrojů, 261/261 testů; stávající testy nezkoušely všechny poruchové scénáře okna.
- Logika online další epizody v 0.5.1, 0.5.2 i původním RC byla shodná. Nejde tedy nutně o regresi offline fronty.
- Níže jsou deterministické reprodukce na syntetických Kodi mocech, nikoli důkaz, jak přesně chyba nastala u konkrétního televizoru.

| Nález | Reprodukce a oprava |
|---|---|
| P0 Zablokované zobrazení | Selhání konstrukce/show dialogu přepnulo `next_prompt_shown` na true navždy. Nově teprve po úspěšném show, do 3 pokusů s odstupem. |
| P0 Výpadek časového vzorku | Otevřený dialog při krátkém výpadku vzorku zanikl a nevaroval podruhé. Automaticky zrušené okno může po návratu stejného streamu znovu naběhnout. Explicitní Ne zůstává respektováno. |
| P0 Kontext dalšího dílu | Po zjištění následující epizody se metadata nezapsala do mezisložky „Dostupné soubory“ a filtrační cesty; výpadek katalogu ve druhém kroku je mohl zahodit. Zachování ověřeného kontextu a odlišení neznámého následníka od potvrzeného konce. |
| P1 Historie | „Hledat znovu“ ztrácelo identitu epizody; stejný src u různých ověřených identit mohl vybrat nesprávný progres. Vyhledávání a historie nyní zachovávají katalogovou identitu, zdrojový fallback jen pro staré neověřené záznamy. |
| P0 Stale Yes | Chyba/ruční stop/konec mohl ponechat akceptovaný starý dialog. Callback dialog uklidí; Yes vyžaduje stejnou ověřenou relaci a vlastní stream. Již potvrzený plán přechodu zůstává zachován. |
| P0 Životnost služby | Neplatný záznam průběhu nebo výjimka capture/retry/attach mohla ukončit celou službu. Validace tvaru uloženého seznamu a oddělené zachycení výjimek; žádné logování URL/hesel. |
| RC – výkon | Pomalu dodávaná HTTP data mohla blokovat čtení velkého bloku. Menší read1, omezené intervaly kontrol, záloha částečného přenosu a bezpečné navázání. |
| RC – lokální knihovna | Jednorázová chyba inicializace knihovny mohla zrušit sledování pozice do přepnutí profilu. Nově opakovaný omezený pokus po přechodné chybě. |

## Závěrečný stav testů

Nová regresní sada: 16 cílených testů dialogu/kontextu/historie/životnosti, 3 testy pomalého čtení fronty a 1 test obnovy inicializace knihovny. Původních 261 testů zůstává; callback fixtures byly rozšířeny o nově volaný úklid dialogu. Výsledný kandidát **281 testů**. Živý veřejný katalog se tímto RC nemění.

## Praktická kontrola na Android TV

1. Neodinstalovávej původní doplněk; před instalací RC měj soukromou plnou zálohu dat HK. Nainstaluj kandidátní ZIP 0.5.2.2 a ověř číslo v Kodi.
2. Otevři **oprávněný online seriál z nabídky řady → epizody**. Musí existovat další díl. Pusť díl delší než 4 minuty a nech dojít přehrávání do poslední minuty. Zaznamenej Ano/Ne popup, i když TMDb/katalog měl krátký výpadek.
3. Ne: nesmí zastavit ani opakovat nabídku během téže epizody. Ano při novém přehrávání: zastaví správný stávající díl, otevře výběr následující epizody, nikdy nepustí cizí soubor.
4. Zopakuj přechod ze samotné nabídky Ano a z kontextu „Hledat znovu“ / Rozkoukané. Při poslední známé epizodě se dialog nemá objevit. U krátkého dílu pod 90 s, známé finální epizody, dětského profilu či vypnutého nastavení není dialog očekáván.
5. Pokud se nezobrazí, nahlas verzi, zda šlo o online nebo stažený díl, zda existoval další díl, zda bylo spuštění běžné či z historie a případné bezpečné řádky Kodi logu s texty „AVStarted: playback ticket“, „series successor“, „next episode offered“ či „waiting for valid playback time/identity“. Neposílej celý log s hesly, URL ani tokeny.

## Neověřené a záměrné hranice

- Pokud Kodi skutečně změní resolved URL při přesměrování nebo obnově tokenu, přesný jednorázový hash přehrávacího ticketu nemusí souhlasit. Tuto ochranu neoslabujeme na odhad názvu či hostitele; bezpečná diagnostika má ukázat, zda ticket souhlasil.
- Stažená lokální epizoda nemá online provider dialog dalšího dílu; případný offline přechod musí být samostatná lokální funkce, bez hledání nepovolených zdrojů. Tato oprava se zaměřuje na existující online nabídku.
- Skutečné vykreslení Kodi GUI, USB Android oprávnění a chování při konkrétním přehrávání je třeba ověřit na TV. Automatické testy nenahrazují praktickou zkoušku.
- Offline fronta se při přehrávání záměrně odkládá; u pomalého spojení může kontrolu návratu oddálit timeout připojení/hlaviček. Výkon mimořádně velké knihovny metadat je další neověřená oblast.

Komplexní televizní testy jsou v [akceptačním protokolu](AKCEPTACE-0521.md), A01 již potvrzen. **0.5.2.2 zůstává RC.** Nezveřejňovat jako stabilní, dokud novou nabídku nepotvrdí skutečná TV.


## Následné potvrzení z Android TV a RC 0.5.2.3

Marek dne 27. 12. 2026 v 02:08 potvrdil: na veřejné 0.5.2 okno viděl, ale po stisku dalšího dílu se nic nestalo. Zda video pokračovalo, nebo se zastavilo bez navigace, dosud neupřesnil. Předchozí simulace samotné odpovědi Ano nepokrývala skutečné ovládání třídy dialogu.

- Reprodukce: výjimka kosmetického oznámení před voláním stop zabrání zastavení, přestože přechod byl naplánován. Nově se nejdřív žádá zastavení a oznámení je nezávislé.
- Cílové okno Videos je otevřeno explicitně pomocí ActivateWindow s přesnou percent-kódovanou cestou podle [Kodi Built-ins](https://kodi.wiki/view/List_of_Built_In_Functions); odpadá závislost na aktivním kontejneru během zavírání fullscreen. Parametr files=1 otevírá rovnou výběr zdrojů správné následující epizody, bez automatického přehrání.
- Přidány tři integrační testy skutečné třídy dialogu na mockované Kodi GUI a služby: dálkové Ano, Ne, kliknutí i při chybě oznámení. Diagnostické značky Yes accepted / requested next episode search / selection route entered neobsahují URL ani tokeny.
- Kandidát 0.5.2.3 má 284 automatizovaných testů. Přesná příčina na TV zatím není potvrzena. Ověřit Ano i Ne na TV, se skutečnou autorizovanou epizodou, po instalaci RC. Veřejný katalog zůstává 0.5.2.
