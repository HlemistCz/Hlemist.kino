# Hlemist.kino — reverzní audit 26. 12. 2026

**Referenční verze:** veřejný build 0.4.9.2, strom souborů SHA-256 `6daa1ee3157c14e0d213b83ab70de8ce308fd0fc398f31a95157afaf9e4c5251` (bez odvozených Python cache).
Navazuje na [audit verzí](AUDIT-2026-12-26.md). Postup je opačný: od menu, akcí, uložených dat, nastavení a přehrávací služby zpět k existujícím historickým implementacím; changelog není důkaz funkčnosti.

## Rozsah a výsledky
- 58 explicitních názvů akcí napříč hlavním a dětským dispatcherem; speciální `home` a prázdná akce otevírají domovskou nabídku. Statické odkazy `action=...` v Pythonu mají odpovídající obsluhu nebo domovský fallback; dynamické akce nelze pokládat za plně otestované.
- 27 kategorií/nastavení s ID v XML (24 hodnot a 3 akce). Všechna přímo čtená/zapisovaná ID settings mají deklaraci. Tlačítka mají vlastní akce; nepoužití getSetting u tlačítka není chyba. Dynamické přepínače zdrojů se předávají do providers.
- 14 nových offline scénářů: 8 ověřených testů cest, 6 potvrzených problematických stavů. Testy všech 14 prošly jako ověřovací charakterizace; šest z nich **neznamená funkční stav**, nýbrž reprodukovaný nedostatek. K předchozím 95 offline testům tedy přibylo 14 scénářů, celkem 109 (nikoli 109 ověřených výsledků v Kodi).
- Zpětné srovnání 38 dostupných/reprodukovaných artefaktů z předchozího auditu. Už první veřejná 0.4.4.40 obsahovala stejné menu `local_catalog`, v němž filmy byly sloučeny, a starý `show_mylist` bez TMDb ID. Nejde o nové problémy způsobené 0.4.9.2.
- Srovnání SHA-256 proti archivům: aktuální catalogs.py se shoduje v 27 artefaktech, providers.py ve 26, subtitles.py ve 24, lifecycle.py ve 27, ratings.py ve 12. Rozdílný default.py/service.py se nerovná opravě všech těchto modulů.

## 1. Nová zjištění potvrzená přímo na kódu nebo fixture

| ID | Priorita | Funkce a zjištění | Náprava |
|---|---|---|---|
| R01 | P2 | Filmy → České a slovenské → pouze časová období. Samostatné české a slovenské filmy a nejlepší CZ/SK filmy podle ČSFD mají implementaci, ale `featured_menu` není volána. Seriály rozdělení mají. | Zachovat společnou nabídku i roky, doplnit ČR, SR a ČSFD přístupné z menu. |
| R02 | P2 | Vánoční filmy → společný katalog po obdobích, nikoli dříve požadované rozlišení CZ/SK a zahraniční. `christmas_menu` má obsluhu, není však přístupná přes běžné menu. | Přidat oba výběry a zachovat volbu roků; potvrdit filtrování země. |
| R03 | P1 | Můj seznam neukládá rok/TMDb ID ani identitu seriálu a po otevření vede do obecného hledání, nikoli na řady. Stejnojmenné tituly ve stejné sekci se navíc přepisují (klíč sekce + název). | Zachovat ID, rok, original title; seriál → tv_seasons; film → přísné hledání; opatrná migrace bez ztráty starých záznamů. |
| R04 | P1 | Vypnutí zobrazení hodnocení (`show_ratings=false`) vypne také enrich pro explicitní ČSFD žebříček. Žebříček pak hlásí nedostupnost, i když jde o nastavení uživatele. | Oddělit preference zobrazení a samotné vyžádání ČSFD žebříčku. |
| R05 | P1 | První stránka ČSFD kandidátů bez dostupných hodnocení vrátí False před navigací, i když zdroj deklaruje další stránky. Uživatel se na další stránku nedostane. Žebříček je navíc řazen po jednotlivých stránkách TMDb kandidátů, nikoli globálně podle ČSFD. | Zachovat navigaci přes prázdné stránky; označit omezený výběr nebo sbírat a opravdově řadit širší ověřené kandidáty. |
| R06 | P1 (UX) | Přechod na další díl spustí výběr zdroje, ale při krátké epizodě a zastavení např. 250/300 s ji capture považuje za rozkoukanou (prahová hodnota je 92 %). Samotná cesta Ano/Ne je v izolaci funkční. Zda má potvrzení Ano vždy automaticky označit pořad zhlédnutý je rozhodnutí UX, nikoli již schválené zadání. | Po výslovném potvrzení navázat příznak dokončení na platnou vlastněnou relaci; otestovat krátká i dlouhá videa a odmítnutí. |

Důkazy: `default.py` funkce section_menu, local_catalog, era_menu, featured_menu, christmas_menu, mylist_add, show_mylist, show_catalog; `service.py` capture a tick_next_episode. Doprovodné fixture: [test_reverse_audit.py](../tests/test_reverse_audit.py).

## 2. Dříve identifikované závady a kandidáti na regresi — stále neopravené
| Priorita | Funkce | Stav |
|---|---|---|
| P1 | Pokračování | 0.4.5.7-test měl stabilní identitu titulu; v aktuálním vydání je pokračování především přes konkrétní src. Jiný zdroj téhož titulu může ztratit pozici (reprodukováno). |
| P1 | Titulky | 0.4.5.8/9-test měly změny proti blokování a zrušení; současný build opět synchronně připravuje externí titulky před vyřešením URL. Riziko zamrznutí; příčina skutečného pádu Kodi nepotvrzena. |
| P1 | ČSFD přiřazení | Stejný rok, jiný název → první kandidát může být nesprávný. QR může navést na nesprávný titul. Opravit ověření názvu, alternativního názvu, roku a typu filmu/seriálu. |
| P2 | ČSFD po zhlédnutí | 0.4.5.10-test obsahoval pokus o dialog; po přechodu na veřejnou 0.4.6 nepřešel. Dnes dostupný QR v kontextovém menu. Žádné tvrzení o funkčním automatickém zápisu do účtu. |
| P2 | SPORT | Procházení nabízí pevný maximální rozsah čísla turnaje (návod výslovně říká, že nejde o ověřený kalendář). Volný text funguje jako alternativní cesta. |
| P2 | KRA.SK | Experiment 0.4.6.2 není v oficiální 0.4.9.2; není ověřeno živé API. Nepovažovat za hotovou integraci. |
| P1 bezpečnost | Klíče | Ve veřejném settings.xml aktuálně nejsou předvyplněné osobní přihlašovací údaje. V kódu existuje výchozí TMDb klíč; ověřit, zda je určen pro distribuci, případně vyměnit. Staré lokální balíčky mohly mít předvyplněný klíč OpenSubtitles. Nezveřejňovat hodnoty ani logy. |
| P2 zálohy | Profily | Lifecycle snapshot pokrývá vybrané soubory v kořeni, nikoli všechny nové profilové podsložky ani nastavení/hesla (záměrně). Nelze jej vydávat za kompletní zálohu rodinných profilů. |

## 3. Ověřená cesta (offline, nikoli reálný hardware)
| Funkce | Stav |
|---|---|
| Film/seriál → novinky CZ audio/SK audio/CZ titulky | Odkazy a předání parametrů ověřeny; skutečné datum dostupnosti a soubory závisí na zdrojích. |
| Pohádky → časové období | 5 očekávaných odkazů ověřeno. |
| Seriály → české, slovenské, nejlepší ČSFD | Odkazy ověřeny; viz R04/R05. |
| Moje kino | Ověřeno šest odkazů, včetně samostatných dokončených filmů a seriálů; viz R03. |
| Další epizoda | Ano: plánuje přechod po zastavení vlastního přehrávání; Ne: nezastavuje. Ověřeno se simulovaným playerem, ne na telefonu/TV. |
| Rodinné profily | V menu, nativním nastavení, průvodci i nápovědě. Předchozí fixture ověřují izolaci uložených dat a explicitní dětské allowlist cesty. |
| Intro | Uložené ruční značky a malé volitelné dialogové tlačítko zahrnuty v předchozí sadě testů. Viditelnost značek na nativní časové ose závisí na skinu. |
| Aktualizace | Předchozí audit ověřil GitHub Actions a konzistenci katalogu a kontrolních součtů; instalace/upgrade na konkrétní TV vyžaduje reálný test. |

## 4. Návrh dalšího vydání, dosud NEPROVEDENO
Zastavit přidávání funkcí; prioritizovat stabilitu. Pracovní číslo 0.4.9.3 pouze návrh.
1. Opravit resume identitu + neblokující titulky + ověřování ČSFD.
2. Opravit Můj seznam a migraci osobních dat; vyřešit ČSFD řazení/stránkování a dohodnout dokončení epizody.
3. Vrátit skryté katalogy, aktualizovat návody, README, help a seznam změn.
4. Kontrola release ZIPu, žádná tajemství, shoda katalogu a checksum; otestovat instalaci i aktualizaci bez ztráty rodinných profilů.
5. Ověřit skutečnou Kodi relaci na Android telefonu a TV: změnu zdroje při resume, titulky, přechod Ano/Ne, intro tlačítko/skin, skutečné externí služby. Neoznačovat za ověřené funkce jen díky offline testům.

## Reprodukce
```sh
python tests/test_reverse_audit.py /cesta/k/plugin.video.hlemistkino
```
14 scénářů, 8 pozitivních a 6 potvrzujících současný stav nedostatků. Po implementaci oprav změnit charakterizační testy na testy žádoucího chování. Audit nemění produkční doplněk, ZIP ani číslo verze; nepřistupuje k osobním provider účtům.
