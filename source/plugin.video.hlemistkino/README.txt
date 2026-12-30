HLEMIST.KINO 0.6.2.21 (testovací verze) – UŽIVATELSKÝ NÁVOD
NOVÉ V 0.6.2.21: České divadlo → Ostatní divadlo obsahuje také Dejvické divadlo, vedle původních divadel. Záložka funguje jako stávající vyhledávací položky pro oprávněný obsah; dostupnost záznamů není předem potvrzena.
NOVÉ V 0.6.2.20: ČSFD bylo odstraněno z automatických katalogů, hodnocení a kontroly zdrojů. Nejlépe hodnocené používá TMDb; při dostupné záloze je zdroj označen jako IMDb (Cinemeta). České/slovenské katalogy zůstávají na TMDb. Volitelný QR odkaz na web ČSFD lze samostatně vypnout. Neprobíhají žádné automatické dotazy na ČSFD. Staré údaje o ČSFD v historii změn níže již neplatí.
Žluté ✓ Zhlédnuto označuje dokončené video. Rozkoukáno ukazuje procenta podle uložené pozice. U souborů bez katalogového ID platí stav jen pro stejný zdroj. U seriálu se uvádí počet dokončených dílů.
SPORT – UFC a OKTAGON otevřou přímo výsledky zapnutých zdrojů. Další stránky Webshare a HellSpy otevřeš pod výsledky. FastShare vrací jedinou dávku. Neověřená shoda znamená, že organizace chybí v názvu. Položka bez odkazu nejde přehrát. Obnovit výsledky obejde šestihodinovou mezipaměť.
V nastavení doplňku zapni Zobrazit diagnostiku sportu pro počty výsledků. Znak ~ označuje odhad jazyka. F = FastShare, W = Webshare, H = HellSpy. Původní název je v detailu souboru.

Rádio CZ/SK zůstává odstraněno. Relax nabízí samostatný krb (28:09), online a offline smyčky a stažené scény. Ostatní témata jsou dostupná pouze jako vyhledávací dotazy přes zapnuté zdroje, bez vestavěných externích přehrávačů. Samostatně nainstalované doplňky a uživatelská data se nemění.

PŘECHOD Z VEŘEJNÉ 0.5.2.27 – PŘEHLED
0.6.0 zavedla interní SQLite pro odvozenou mezipaměť jazykových Novinek a pilotní data, oddělené podle účtu/profilu, bezpečnou migraci, obnovu po vadných datech, zámky a zachování stáří jednotlivých zdrojů. Nemění se databáze Kodi; část osobních dat zůstává uložena bezpečně v JSON. 0.6.0.1 opravila zpracování chybných znaků a poškozeného stavu skenování. Veřejná Beta 2 byla určena k praktickému ověření.
0.6.1 pilot rozšířil místní index A–Z, žánry, katalogové hledání a stránkování. Fantasy je ve Filmech samostatně, u Seriálů pod Sci-fi a fantasy. .1 upravila český/slovenský výběr bez blokujícího dialogu ČSFD; .2 domácí vánoční filmy filtruje před stránkováním. .3 přidala osobní seznamy ve Filmech a Seriálech a dvě větve Českého divadla; .4 opravila vyřazování epizod/duplicit divadelních předvoleb; .5 přidala Ostatní divadlo (ve vývoji) a přesnější párování inscenací. Stav funkcí se může lišit podle katalogu a zdrojů. Ostatní divadlo je stále označené „ve vývoji“.

CO JE NOVÉ OD 0.6.1.6 – NÁVOD PRO KOMUNITNÍ TEST

1. Moje kino a Anime
Hlavní menu → Moje kino: pokračování, Můj seznam, nedávno spuštěné, historie hledání a zhlédnuté tituly aktivního profilu. Zkratky zůstávají i ve Filmech a Seriálech. Samostatná nabídka Pro tebe je odstraněna. Anime najdete v obou sekcích pod Podle žánru → Anime; katalog Anime potřebuje TMDb.

2. A–Z (místní knihovna Kodi)
Hlavní menu → A–Z → Filmy nebo Seriály → Načíst / obnovit knihovnu Kodi na pozadí. Potvrďte import a po dokončení otevřete A–Z znovu. Volba Pozastavit načítání zastaví import; opětovné načtení obnoví práci na novém ověřeném snímku. Nejde o index celého online katalogu HK. Je-li knihovna prázdná, HK to výslovně oznámí. Po aktualizaci obnovte index pro nové filtry.
Tituly jsou pod počátečním písmenem českého/slovenského i originálního názvu, pokud jsou dostupné, bez duplicit pod jedním písmenem. Diakritika patří pod základní písmeno (Č → C), číslice do 0–9, jiné písmo do #. Anglické členy The, A, An mají i variantu bez členu. Kombinovat filtry umožňuje název, písmeno, žánr, rok, jazyk metadat, zvuk, titulky a rozlišení. Neznámé údaje nejsou vydávány za ověřené. U seriálů bez agregovaných metadat lze použít explicitní štítky lang:cs, audio:cs, sub:sk, quality:1080p. Při neúplné obnově je zachován předchozí platný snímek.

3. Novinky
Filmy / Seriály → Novinky zobrazí přímo katalog za poslední měsíc. Horní položka Filtr nabídne zdroje za posledních 24 hodin, CZ dabing, SK dabing, CZ titulky, týden, měsíc a žánr. Při jazycích rozlišujeme odhad z názvu od ověřené stopy. Katalogová premiéra neznamená automaticky dostupný video soubor. Při návratu či stránkování zůstává zvolený filtr.

4. Hledání a pokročilé filtrování
Filmy → Hledat film → Nové vyhledávání (nebo Seriály → Hledat seriál → název → řada → díl). Po výběru filmu či epizody se rovnou zobrazí dostupné varianty s filtrem nahoře; odpadla mezisložka Dostupné soubory. Přehrávání se samo nespustí.
Filmy/Seriály → Pokročilý filtr katalogu (také v nabídce hledání): žánr, rok a pořadí (popularita, hodnocení, nejnovější). Při výpadku TMDb může být omezený náhradní katalog; nejde o úplný globální index.
Ve výběru souboru → Filtr výsledků: kvalita, jazyk, rok v názvu souboru, označení HDR/Dolby Vision, Atmos, video kodek, velikost, odhad celkového datového toku a řazení lze nastavit společně. Každou volbu potvrďte, poté Použít filtr. Reset vyčistí pracovní volby, Zrušit nezmění výpis. Předvolbu Uložit filtr / Načíst uložený filtr lze použít v daném profilu a typu výpisu (katalog/soubory, film/seriál); nepřenáší se mezi zařízeními. Uložená volba sama nic nepřehraje.
HDR, DV, Atmos a kodek jsou odhady z názvu, „bez označení“ neznamená zaručenou absenci. Neznámá velikost nebo délka neprojde odpovídajícím číselným filtrem. Při prázdných výsledcích otevřete filtr, Reset a Použít filtr nebo Hledat znovu bez filtrů u epizody.

5. Kompaktní výsledky
Barva označení kvality: 4K UHD žlutá/zlatá, 1080p Full HD zelená, 720p HD modrá, SD šedobílá. V řádku je zkratka jazyka (~ odhad, ✓ ověřeno, ? neznámý), velikost, F = FastShare, W = WebShare, H = HellSpy, a zkrácený název. Označení Možná shoda a Dříve nalezeno neznamená jistou aktuální shodu. Pro úplný název, zdroj, HDR, kodek, odhad datového toku a stopy otevřete Informace. Nemění se skutečný název, identita souboru, URL ani volba přehrávání. Barvy závisí na podpoře skinu.

6. TV program
Hlavní menu → TV program · 5 dní zpět / 14 dní dopředu → Filmové stanice → HBO (nebo jiná skupina/stanice). Menu skupin se otevírá okamžitě bez internetu; teprve výběr skupiny načte veřejný program z iDNES.cz. Změnit den umožňuje 5 dní zpět až 14 dní dopředu, všechny stanice lze načíst ručně. Výpis u stanice zobrazuje označené filmy s časem; výběr filmu otevře katalogové hledání a při jediné přesné shodě názvu/roku výběr zdroje.
Kompletní program, seriály a archiv PVR nabízí i ostatní pořady. Veřejný přehled nevyžaduje PVR a nezajišťuje živý přenos ani předplatné. Zpětné přehrávání vyžaduje podporovanou TV službu Kodi/PVR a oprávnění. Při výpadku lze použít dostupný uložený program, označený jako starší. Jsou-li data nedostupná, zvolte jinou skupinu, opakujte načtení nebo zkontrolujte internet a datum/čas zařízení. Vyfotografujte případný diagnostický údaj (typ chyby a modul, nikoli citlivý log).

7. Stabilita a soukromí
0.6.1.7: sjednocená práce se zámky a bezpečné opakování při souběhu. A–Z udržuje oddělené ověřené snímky; uživatelská data nemaže. 0.6.1.13 opravila nekompatibilní převod data na Kodi. Marek potvrdil funkčnost TV programu na své televizi. Další praktické testy katalogu, A–Z, filtrů, vzhledu, přehrávání a migrace jsou stále potřebné. Testovací balíky jsou oddělené od veřejné stabilní verze; nemažte data ani neměňte nastavení repozitáře bez potřeby.

DALŠÍ FUNKCE A PODROBNOSTI

V nabídce Stažené filmy a seriály / Offline zvol Exportovat do knihovny Kodi. HK vytvoří odkazy STRM a popisy NFO dostupných videí bez kopírování videí.

Ve Videa → Soubory → Přidat videa vlož postupně obě cesty z dialogu. Hlavní profil HK používá special://profile/HK-main/Filmy/ a special://profile/HK-main/Serialy/. Nastav obsah Filmy, respektive Seriály, a použij pouze místní informace. Filmy nejsou v samostatných složkách. Po dalším exportu aktualizuj knihovnu Kodi. Již načtené popisy může být potřeba obnovit ručně.

Po ručním exportu a přidání zdrojů můžeš v nabídce Offline zapnout automatické doplňování knihovny Kodi. Výchozí stav je vypnuto pro každý profil HK. HK po skenu ověří přítomnost všech očekávaných odkazů v knihovně Kodi. Pokud některý chybí, sken zopakuje i bez dalšího stažení. Interval mezi pokusy roste od 30 sekund do 30 minut. Po dokončení fronty a mimo přehrávání HK doplní odkazy a požádá Kodi o načtení změněné složky. Použij přesné cesty z exportu jako samostatné zdroje, nikoli jejich nadřazenou složku. Vypnutí ponechá dosavadní položky. Nejde o synchronizaci mezi zařízeními. Pro změnu popisu použij ruční export a obnov informace v Kodi.

Názvy a popisy uvidí všichni uživatelé stejného profilu Kodi. Pro soukromé tituly použij oddělený profil Kodi. Přehrání vyžaduje původní aktivní profil HK a dostupné úložiště. Export je jednosměrný, nemaže staré odkazy ani nepropojuje zařízení. Neexportuje oblíbené položky ani výsledky online hledání.

Když některá služba neodpoví nebo najde jen soubor chráněný heslem, HK pokračuje v hledání epizody u dostupných zdrojů. Od druhé řady zkusí také zápis 2x03 místo S02E03. Pokud hledání epizody nic nenajde, HK může zkusit další název seriálu z TMDb. Při výběru dílu vyřadí rozporná čísla řad a epizod. Webshare soubory označené jako chráněné heslem HK přeskočí a oznámí jejich počet.

Při výběru dílu z katalogu může HK po neúspěšném hledání podle čísla zkusit název seriálu spolu s názvem epizody. Uzná i průběžné číslo mezi názvy. Samotné průběžné číslo k přiřazení nestačí.

TV program ihned otevře skupiny stanic. Vyber Filmové stanice včetně HBO nebo Všechny stanice (načíst). Poté se zobrazí stanice s počtem filmů. Vyber stanici a pak film podle začátku od 00:00 do 23:00 včetně. Výběr filmu otevře hledání v HK. Program nezahrnuje předplatné ani přímý přenos. Přes Změnit den lze vybrat 5 dní zpět až 14 dní dopředu. Seriály a všechny časy najdeš pod Kompletní program, seriály a archiv PVR.

TV program zobrazuje rok výroby, pokud je uveden u filmu. Při jediné přesné shodě názvu a roku se otevře rovnou výběr zdrojů. Bez roku nebo při více shodách vyber správný titul. Podobné názvy zobrazí až volba Hledat ručně v katalogu.

TV program rozlišuje zápisy (1) a 1. část jako tentýž díl. Při výpadku nabídne označený uložený program pro daný den. Poškozená data načte znovu. U filmů HK vysvětlí prázdný výsledek. Zapnutá automatická indexace po šesti hodinách znovu ověří položky v Kodi.

Při neúspěšném hledání filmu HK zkusí ještě jeden alternativní název, pokud ho zná. U souborů sjednotí zápisy (1) a 1. část. Jazykové novinky rozliší chybějící soubory od chybějící jazykové varianty. Pokud HK zná jen titulky, odhadne dabing podle názvu souboru. Pokud zná jazyk zvukové stopy, dá mu přednost před označením v názvu.

U filmu z katalogu může HK projít až dvě stránky Webshare na dotaz. Výsledky označené „Možná shoda“ najdeš na konci. Při prázdném výběru zkus „Hledat bez filtru názvu a roku“. U seriálů HK odvodí průběžné číslo z dostupných počtů epizod předchozích řad. Ve sportu otevřeš další blok přes „Vyšší čísla“. Jde o hledání podle čísla, nikoli potvrzení konání turnaje.

Fronta upozorní, pokud server neposkytne údaje potřebné k bezpečné obnově. Po přerušení pak HK začne od začátku. Po pěti pokusech bez obnovitelného pokroku se úloha zastaví.

Jazykové novinky používají stejné hledání dílů jako katalog. HK odlišuje odhad dabingu od ověřené stopy a při vypnutých zdrojích nabízí nastavení. Při výpadku zápisu TV programu zobrazí načtená data.

Souběžné zápisy do seznamů profilů se řadí za sebe. Při poškození JSON pomůže místní kopie pořízená při úspěšném zápisu. Chybějící rok u filmů s uvedeným rokem v katalogu znamená možnou shodu.

TV program bez PVR nabízí české, slovenské a tematické stanice. Zvol skupinu, den a stanici nebo přehled Právě běží či Večer od 20:00. Časy a názvy pořadů se načítají z TV programu iDNES.cz do zařízení s hodinovou platností. Dostupnost se liší podle dne a stanice. Pro zpětné přehrání vyber stanici označenou TV služba Kodi.

TV program v hlavním menu nabízí 5 dní zpět, dnešek a 14 dní dopředu. Vyber stanici a den. U TV služby Kodi (PVR) lze zkusit přehrát skončený pořad, pokud to podporuje poskytovatel a předplatné. Rozsah dat závisí na zdroji. V nastavení PVR a živého vysílání v Kodi nastav ukládání programu alespoň na 5 dní zpět a 14 dní dopředu. Samostatné stanice ČT nabízejí popis a odkazy, nikoli přehrávání. ČT povoluje jeden nový dotaz za minutu a od 1. 1. 2027 budou minulé dny dostupné jen z dříve načtených dat nebo přes PVR. Značka +1 znamená vysílání po půlnoci dalšího dne.

Ve Filmech i Seriálech otevři Podle žánru → Anime pro japonsky mluvené animované tituly z TMDb. Pro konkrétní díl zvol Seriály → Hledat seriál → název → řada → díl. HK kontroluje název a číslo dílu. U první řady zkusí při prázdném výsledku také samotné číslo za názvem. Bez čitelného názvu nebo dostupných údajů o titulu nelze soubor spolehlivě přiřadit.

0. Instalace a aktualizace
Veřejná verze se instaluje z repozitáře https://hlemistcz.github.io/Hlemist.kino/ . Samostatný ZIP nainstalujte přes Nastavení → Doplňky → Instalovat ze souboru ZIP. ZIP nerozbalujte. Při aktualizaci nemažte doplněk ani jeho data. Před aktualizací zazálohujte celý adresář userdata/addon_data/plugin.video.hlemistkino při ukončeném Kodi; zálohu nesdílejte. Po instalaci znovu spusťte Kodi a zkontrolujte verzi v Moje doplňky → Video doplňky → Hlemist.kino.

1. První spuštění
Nastavení a diagnostika → Průvodce nastavením. Zapněte požadované zdroje, vyplňte vlastní účty, nastavte jazyk, ověřte dostupnost služeb a vyberte nebo vytvořte rodinný profil. Používejte pouze obsah, ke kterému máte oprávnění.

2. Filmy a seriály
Vyberte Filmy → Hledat film nebo Seriály → Hledat seriál. V Tematických seznamech najdete animované filmy a samostatný výběr animovaných seriálů z TMDb. Vyberte titul, u seriálu řadu a epizodu, poté dostupný zdroj. Katalog není zárukou dostupnosti souboru. Ve Filmech → České a slovenské filmy jsou společný katalog, české a slovenské filmy a TMDb výběr domácích filmů. V Seriálech → České a slovenské seriály je obdobný TMDb výběr domácích seriálů. Oba výběry fungují bez načítání ČSFD, včetně starších odkazů. Výběr TMDb řadí tituly podle hodnocení TMDb a vyžaduje alespoň 20 hlasů. Vánoční filmy mají společnou, CZ/SK a zahraniční nabídku, všechny podle období.

České divadlo → Cimrman otevře katalog TMDb. V části Ostatní divadlo (ve vývoji) vyberte představení nebo scénu. Doplněk vyhledá záznamy v nastavených zdrojích až po výběru. Dostupnost se může lišit.

3. Kvalita a jazyk
V nastavení výsledků lze upřednostnit CZ/SK zvuk a automatický výběr zvuku a titulků. Údaje z názvu souboru nejsou ověřené stopy. Bitrate vypočtený z velikosti a délky je odhad celkového datového toku.

4. Osobní seznamy a historie
V hlavní nabídce otevřete Moje kino. Najdete tam společné seznamy aktivního profilu. Ve Filmech a Seriálech jsou také zkratky pro danou sekci.
Pokračovat ve sledování obnovuje uloženou pozici. V kontextovém menu rozkoukané položky zvolte Vyhledat jiný zdroj; pozice se přenese při shodě ID filmu nebo přesného čísla řady a epizody. Jiný střih může mít odlišnou časovou osu; použijte Přehrát od začátku, pokud pozice nesedí. Bez katalogového ID se pozice přenáší jen u stejného souboru. Můj seznam uchovává vybrané tituly včetně ID a roku u nově přidaných katalogových položek. Seriál otevře své řady, film přesnější výběr zdroje. Staré položky zůstávají dostupné přes hledání; nepřiřazují se automaticky k neověřenému titulu. Nedávno spuštěné a Nedávno hledané zobrazují historii. Zhlédnuté filmy a epizody mají vlastní sekce.

5. Rodinné profily
V hlavní nabídce otevřete Profil: Hlavní (nebo jméno aktivního profilu), případně Nastavení a diagnostika → Rodinné profily. Stejná možnost je v Nastavení doplňku → Rodinné profily → Vybrat nebo přidat profil a v Průvodci nastavením.
Pro vytvoření zvolte Přidat profil, zadejte jedinečné jméno do 24 znaků a potvrďte. Nový profil se aktivuje. Pro přepnutí zvolte jméno jiného profilu. Nejdříve ukončete přehrávání. Hlavní profil zachová dosavadní historii a data. Každý profil má vlastní historii, rozkoukané, zhlédnuté, Můj seznam a místní předvolby filtrů. Účty poskytovatelů a technické nastavení jsou společné. K dispozici je až osm profilů včetně Hlavního. Běžné profily nejsou chráněny PINem. V Rodinných profilech → Správa profilů a PINu lze přejmenovat profil, archivovat neaktivní profil bez smazání dat a obnovit archivovaný profil. Hlavní a aktivní profil nelze archivovat. Při nastaveném rodičovském PINu je správa profilů chráněná tímto PINem. Zde lze také změnit PIN po zadání původního. Archiv pojme až 32 profilů. Obnovení je možné, pokud je volné místo mezi osmi aktivními profily. Název musí být jedinečný i v archivu.

Dětské kino (beta)
V Rodinných profilech zvolte Přidat dětský profil a vytvořte šestimístný rodičovský PIN. Zůstanete v dospělém profilu, abyste mohli připravit nabídku. Ve výsledcích vyhledávání otevřete kontextové menu (např. dlouhý stisk OK) konkrétního souboru WebShare nebo HellSpy, který jste osobně zkontrolovali, a zvolte Schválit soubor pro dětské kino. Vyberte dítě a zadejte PIN. V nabídce Rodinné profily → Správa schválených souborů lze schválení odebrat. Poté přepněte na dětský profil. Dítě uvidí pouze schválené položky a může pokračovat ve sledování. K návratu do běžného profilu je potřeba PIN; po pěti chybných pokusech je přístup na pět minut uzamčen. PIN nelze obnovit uvnitř této beta funkce. Nejsou dostupné volné vyhledávání, jiné zdroje, externí titulky ani automatická další epizoda. FastShare zatím nelze schvalovat. Rodič musí zkontrolovat skutečný obsah; automatické věkové hodnocení není součástí této beta funkce. Režim chrání pouze nabídku HK, nikoli celý Kodi, jeho historii, jiná rozšíření nebo zařízení.

Záloha profilů (lokální, soukromá)
V Rodinných profilech → Správa profilů a PINu → Vytvořit soukromou zálohu profilů. Stejnou cestu otevřete z nastavení doplňku nebo průvodce přes výběr rodinných profilů. Ukončete přehrávání a případně zadejte rodičovský PIN. ZIP je v userdata/addon_data/plugin.video.hlemistkino/profile-backups. Před změnou verze se vytvoří automatická záloha (poslední tři automatické se uchovávají). Ruční zálohy doplněk nemaže. ZIP obsahuje aktivní i archivované profily, jejich historii, rozkoukané, zhlédnuté, Můj seznam, uložené předvolby filtrů, intro a schválené dětské soubory. V běžných profilech obsahuje také offline index, metadata, ověřené plakáty a frontu bez zdrojových odkazů. Nehotové úlohy jsou v záloze zrušené; po obnovení je znovu přidejte ručně. ZIP neobsahuje videa ani rozpracované soubory. Před zálohováním ukončete nebo pozastavte přenos. Neobsahuje settings.xml ani uložená hesla poskytovatelů jako samostatné nastavení; záznamy historie a ověřovací údaje rodičovského PINu jsou soukromé, ZIP není šifrovaný. Nesdílejte jej.
Obnova je ruční, při zcela ukončeném Kodi. Nejdříve zkopírujte celý současný addon_data/plugin.video.hlemistkino na bezpečné místo. ZIP rozbalte do samostatné složky a zkontrolujte snapshot-manifest.json: obsahuje seznam souborů a SHA-256, také chybějící spravované soubory. V každém obnovovaném profilu nejprve odložte .hk-completion.json a *.json.good i *.json.anchor k history, watched, progress, completed a mylist. Soubory *.damaged-* uchovejte zvlášť. Obnovte do původního addon_data pouze vyjmenované soubory se stejnou relativní cestou; soubory uvedené v absent nejprve přesuňte mimo pracovní adresář (nevracejte staré schválené dětské položky). Manifest do addon_data nekopírujte. Nevstupujte do zálohy cizí osoby; převzetí starší zálohy vrací i tehdejší rodičovský PIN a schválení. Po spuštění zkontrolujte všechny profily a dětská schválení. Offline evidenci obnovujte jen ve stejné cestě profilu a s původním úložištěm; jinak videa nemusí být dostupná. Automatická obnova záměrně není k dispozici. Pro úplnou zálohu účtů a nastavení zálohujte celý addon_data zvlášť, bezpečně.

6. Značky intra a další epizoda
V nastavení doplňku otevřete Přehrávání a podle potřeby povolte Přeskočení intra a značky, Zobrazit malé tlačítko Přeskočit intro nebo Nabídnout další epizodu.
V běžném profilu otevřete seriál, seznam řad a kontextové menu konkrétní řady (např. dlouhý stisk OK). Zvolte Nastavit přeskočení intra. Zadejte ručně začátek i konec ve formátu MM:SS nebo v sekundách (např. 00:25 a 01:15). Časy se ukládají do aktuálního profilu pro jednu řadu; mohou se lišit mezi epizodami či verzemi souborů. Doplněk sám intro nerozpoznává. Během označeného intra se při zapnuté volbě zobrazí malé tlačítko Přeskočit intro vpravo dole. Přehrávání pokračuje, dokud nestisknete OK nebo tlačítko na dotykové obrazovce. Zpět nabídku zavře bez skoku. Pokud nic nestisknete, tlačítko samo zmizí na konci intra. Podruhé se při stejném přehrávání neotevře. Pro kompatibilní skin zůstává dostupný žlutě označitelný úsek časové osy.
Důležité: malé tlačítko nevyžaduje úpravu skinu. Běžný skin Kodi bez úprav značky HK nezobrazí. V resources/skin-integration/ je experimentální fragment pro vlastní skin odvozený z Estuary a volitelná klávesová zkratka F8; podrobný postup je v README-CS.txt. Doplněk sám skin ani klávesy nemění. Zkratku na TV je nutno přiřadit podle ovladače.
Další epizoda: přibližně minutu před koncem (u kratších epizod později) se při dostupných metadatech zobrazí Ano/Ne. Ano ukončí aktuální video, označí je jako zhlédnuté (pouze při potvrzeném vlastním přehrávání) a otevře výběr zdroje dalšího dílu; doplněk nepouští zdroj automaticky. Ne ponechá aktuální video. Značky, tlačítko intra i nabídka další epizody jsou v dětském kině vypnuté. Vzhled malého tlačítka a funkčnost ovladače i vizuální integrace značek vyžadují reálné ověření na Kodi.

Pokud pro další díl chybí zdroj, zvolte Hledat znovu bez filtrů nebo Zpět na seznam epizod, pokud je tato volba dostupná. Bez uloženého času intra může doplněk nabídnout ruční posun o 60 sekund.

QR odkaz na ČSFD je dostupný jen u filmů, je-li povolen v nastavení. Po naskenování hodnotíte sami na webu. Automatická nabídka po zhlédnutí je na nových instalacích vypnuta; stávající volba zůstává zachována.

7. Titulky
V nastavení povolte externí titulky. U filmu s rozpoznaným cizím zvukem otevřete kontextové menu souboru (dlouhý stisk OK) → Přehrát s externími titulky. Běžné přehrání nevyhledává externí titulky a nečeká na dialog. Zrušení přípravy titulků nic nespouští; soubor lze spustit běžným způsobem. OpenSubtitles může vyžadovat účet a API klíč. Titulky.com nabízí vyhledávací odkaz, nikoli automatické stažení. Lze načíst vlastní SRT. Tato změna neprokazuje, že Kodi nemůže zamrznout z jiného důvodu.

8. Když přehrávání nefunguje
Ověřte zdroje a kredit v diagnostice. Zkontrolujte připojení, platnost účtu a zkuste jiný oprávněně dostupný zdroj. Pokud nefunguje pokračování, zkuste znovu vyhledat stejný titul. Neodstraňujte data doplňku bez zálohy.
Nevidíte profily? Ověřte nainstalovanou verzi doplňku a znovu otevřete hlavní menu.
Prázdné dětské kino? Zkontrolujte v dospělém profilu, zda má dítě schválené soubory.
PIN nefunguje? Po uzamčení vyčkejte pět minut; PIN nelze obnovit v této beta funkci. Nemažte data ani nepřecházejte na starší verzi bez zálohy.
Při hlášení chyby uveďte zařízení, verzi Kodi, verzi HK, popis postupu a anonymizovaný log. Nesdílejte PIN, hesla ani přehrávací odkazy.

9. Aktualizace
Po přechodu na novější verzi se při otevření Hlemist.kino jednou zobrazí potvrzení s QR kódem pro dobrovolnou podporu. Okno zavřete tlačítkem Pokračovat do kina nebo Zpět. Více informací na Discordu přes https://hlemist.cz. Platnost 60 dní se počítá od vydání verze. Po uplynutí je odpočet informativní, přehrávání se zatím automaticky neblokuje. Přeinstalace stejné verze ji neprodlouží.
Nastavení a diagnostika → Zkontrolovat aktualizace. Kontrola porovnává veřejný katalog Kodi s jeho kontrolním součtem; samostatný testovací ZIP není automatická aktualizace. Sama nic neinstaluje.

10. Soukromí
Historie a nastavení se ukládají do profilu Kodi. Hesla nejsou tímto doplňkem dodatečně šifrována. Při vyhledávání a přehrávání komunikujete s vybranými externími službami. Před sdílením logu odstraňte osobní údaje, tokeny a odkazy.

Dobrovolná podpora autora: https://ko-fi.com/hlemist
V Nastavení a diagnostika lze zobrazit QR kód. Všechny funkce jsou zdarma.

Úplná dokumentace a přehled verzí: https://github.com/HlemistCz/Hlemist.kino

11. Stažené filmy a seriály / Offline – správa fronty
V běžném profilu otevřete Vybrat úložiště (interní / USB). Zvolte zapisovatelnou složku a ověřte volné místo. Změna úložiště nepřesune uložená videa.
Přidejte vlastní místní video nebo oprávněný přímý odkaz HTTP(S) se známou velikostí, bez parametrů, podpisu a přihlašovacích údajů. Playlisty a DRM nejsou podporovány. Potvrďte oprávnění a zadejte údaje filmu nebo epizody.
Přenos běží na pozadí při spuštěném Kodi. Během přehrávání se odloží. Ve volbě Fronta stahování vyberte položku a podle stavu zvolte Pozastavit, Pokračovat, Opakovat nebo Zrušit přenos. Po restartu zkontrolujte frontu. Obnova od poslední pozice závisí na zdroji.
Dokončená videa přehrajete bez internetu v nabídce Stažené filmy nebo Stažené seriály. USB musí zůstat připojené. Dětský profil nemá přístup. Záloha profilů zahrnuje offline index, metadata a frontu bez zdrojových odkazů, nikoli samotná videa. Videa zálohujte zvlášť.

Relax → scéna → Hledat video prohledá zapnuté zdroje podle vybraného dotazu. Časovač a Stažená videa v Relaxu platí jen pro vestavěné scény.

Ve Filmech a Seriálech najdete Podle sledování a Tematické seznamy. V katalogu u titulu s ID TMDb podržte OK a vyberte Prozkoumat titul. Vyberte herce pro jeho filmografii v aktuální sekci. Kolekce jsou pouze u filmů. Vyžaduje dostupné TMDb.

KONTEXTOVÁ NABÍDKA (0.6.2.17)
Dlouhý stisk OK na filmu, seriálu nebo epizodě: ruční zhlédnutí, nezhlédnutí, pokračování, historie a Můj seznam. Nezhlédnutí odstraní také uloženou pozici pro vybraný titul. Odebrání z historie pozici ani stav zhlédnutí nemění. Hromadné označení seriálu zahrnuje pouze běžné odvysílané díly s datem; vyžaduje dvě potvrzení. Pokračování vybere poslední rozkoukaný díl.

--- HISTORIE VÝVOJE – starší verze ---


0.4.9.7 – Stabilizační test: soukromé zálohy aktivních i archivovaných profilů, nabídka QR hodnocení po zhlédnutí; bez automatického přihlášení či zápisu na ČSFD.

0.4.9.3 – Stabilizační test: opravy rozkoukaných napříč zdroji, Mého seznamu, katalogů, ČSFD, přípravy titulků a dokončení další epizody.

0.4.9.2 – Malé tlačítko Přeskočit intro, samostatné nastavení, zachováno značení.
0.4.9.1 – Intro bez dialogu, značky pro kompatibilní skin, rychlý skok na výslovný povel.
0.4.9 – Ručně nastavené intro po řadách a profilech; další epizoda přibližně minutu před koncem.


0.4.8.4 – Sjednocený návod, nápověda, README a přehled změn. Beze změny přehrávání.
0.4.8.3 – Správa profilů: přejmenování, vratná archivace, obnovení, změna rodičovského PINu.
0.4.8.2 – Dětské kino s rodičovským PINem a ručně schválenými soubory WebShare/HellSpy.
0.4.8.1 – Rodinné profily v nastavení, průvodci a nápovědě.
0.4.8 – Místní rodinné profily s oddělenou historií a pokračováním.
0.4.7 – Odolnější jazykové novinky, přesný výchozí jazykový filtr a oprava nastavení WebShare.



0.4.4.1 – regresní audit nabídek; aktualizované testy obsahu a akcí, beze změny přehrávání.

0.4.1.1 – interní diagnostická oprava ČSFD; bez změn přehrávání.

Hlemist.kino 0.4.0 – kandidát stabilního vydání
- Základ 0.3.99; bez změn přehrávacího kódu.
- Provozní ověření Kodi a distribuce GitHub dosud nepotvrzeny.
- KRA.SK a automatický zápis hodnocení ČSFD nejsou součástí vydání.
- Titulky.com: vyhledání odkazu, nikoli automatické stažení.

Hlemist.kino 0.3.95
- Paralelní vyhledávání tří nezávislých poskytovatelů, stabilní pořadí výsledků.
- KRA.SK odloženo do ověření podporovaného rozhraní.

Hlemist.kino 0.3.78 – sjednocení
- Základ: Wilson 0.3.76; doplněny české názvy epizod SerialZone z 0.3.77.
- Živé testy Kodi dosud neprovedeny.

Hlemist.kino 0.3.76 – opravy po auditu
- Pokračování i spuštění od začátku zachová údaje o epizodě a obnoví odkaz FastShare.
- Při spuštění od začátku se pozice znovu ukládá. Hlavní nabídka zůstala beze změny.
- Český/slovenský zvuk a titulky se vybírají jen pro prokazatelně spuštěné video z doplňku.
- Počty souborů respektují přepínače zdrojů; kontrola OpenSubtitles nečerpá stahování.
- Skutečné datum premiéry se předá Kodi, pokud je známé. Přesná shoda filmu snese označení skupiny za kodekem.
- KRA.SK nepřidáno. Živé přehrávání na Android TV/tabletu ještě vyžaduje ověření.

Hlemist.kino 0.3.74 – strukturované hlavní menu
- Hlavní nabídka zkrácena na 11 schválených položek.
- Vánoční katalogy, týdenní Top 10 filmů a nejlepší CZ/SK filmy přesunuty do podnabídky Filmy.
- Týdenní Top 10 seriálů a nejlepší CZ/SK seriály přesunuty do podnabídky Seriály.
- Zachovány běžné funkce vyhledávání, historie, pokračování, seznamu, žánrů a filtrů.
- Standardní menu Kodi a přehrávací logika beze změny.

Hlemist.kino 0.3.73 – regresní oprava historie FastShare

- Opravena normalizace přípony souboru při obnově expirovaného odkazu FastShare z historie.
- Porovnání názvů nyní správně odstraňuje koncovky .mkv, .mp4, .avi apod.
- Nejednoznačné shody se stále bezpečně odmítají, aby se nespustil jiný soubor.
- Zachováno ukládání a obnovování pozice přehrávání.

Hlemist.kino 0.3.72 – katalogy Vánoc, pohádek a Cimrmana

- Vánoční CZ/SK a zahraniční katalogy rozlišují zemi původu; jazyk je jen záložní vodítko.
- Pohádky vyžadují rodinný nebo fantasy žánr a český/slovenský původ.
- Cimrman katalog zahrnuje filmové i televizní záznamy divadelních představení.
- Výsledky Cimrmana se deduplikují podle typu média a TMDb ID a filtrují podle relevance.

Hlemist.kino 0.3.71 – samostatné české a slovenské katalogy
- Přidány samostatné katalogy českých a slovenských filmů a seriálů.
- Katalogy používají TMDb údaj o zemi původu (CZ/SK), nikoli pouze jazyk dabingu.
- Ponechány původní společné žebříčky a ostatní funkce.

Hlemist.kino 0.3.70 – oddělení zdrojů hodnocení a přesný žebříček ČSFD
- ČSFD žebříčky zobrazují pouze tituly se skutečně načteným hodnocením ČSFD.
- Pokud ČSFD neposkytne data, doplněk zobrazí vysvětlení místo falešného pořadí TMDb/IMDb.
- Názvy českých a slovenských žebříčků výslovně uvádějí zdroj ČSFD.
- IMDb, ČSFD a TMDb zůstávají samostatně označené v informacích o titulu.

Hlemist.kino 0.3.69 – přesné katalogy novinek
- Novinky týdne a měsíce jsou řazeny podle data vydání.
- Výsledky novinek se znovu kontrolují podle skutečného data; chybějící, budoucí a starší tituly se vyřadí.

Hlemist.kino 0.3.65 – oprava záložních katalogů a přesnější označení hodnocení
- Cinemeta záložní katalog novinek týdne a měsíce již neselhává okamžitým upozorněním; načte dostupný katalog a ponechá pouze tituly s přesným datem vydání v požadovaném období. Záznamy obsahující pouze rok se nevydávají za týdenní/měsíční novinky.
- Záložní katalog používá jasné chybové hlášení pro funkce, které Cinemeta skutečně neposkytuje.
- Položky nejlépe hodnocených titulů již nejsou v názvu menu označeny jako ČSFD, pokud jde o katalog TMDb/Cinemeta; v sekci je zdroj IMDb výslovně uveden.
- Zachováno standardní menu Kodi a stávající přehrávací moduly.

Hlemist.kino 0.3.61 – dokončení úprav katalogu, vyhledávání a CZ/SK stop
- WebShare znovu používá uložený WST token; nové přihlášení proběhne až po odmítnutí tokenu. Platí i pro počítání souborů epizod.
- Katalog TMDb doplňuje anglický záložní popis, pokud český popis chybí; lokální název zůstává přednostní.
- Výsledková složka vyhledávání nese název hledaného titulu, počet souborů, plakát a popis, pokud jsou z katalogu dostupné.
- U seriálů se externí titulky hledají podle názvu seriálu a přesného čísla řady/epizody; IMDb identifikátor se použije, je-li dostupný.
- Zachovány filtry kvality, CZ/SK jazyka a roku z názvu souboru i řazení variant.
- Automatický výběr českého/slovenského zvuku má vlastní přepínač, nezávislý na řazení souborů.
- Automatický výběr CZ/SK vložených titulků má samostatný přepínač; ruční volba stop v Kodi zůstává zachována.

Hlemist.kino 0.3.60 – katalogová metadata, adresářové hledání a CZ/SK stopy
- Katalog TMDb/Cinemeta doplňuje originální název, žánry a fanart, pokud je zdroj poskytuje.
- Vyhledávání nyní nejprve zobrazí složku dostupných souborů; jednotlivé varianty se otevřou až v další úrovni.
- Filtr výsledků přidává rok nalezený v názvu souboru vedle kvality, jazyka a řazení.
- Výběr CZ/SK zvuku a titulků je nezávislý; čeština má přednost před slovenštinou a ignorují se zjevné komentářové stopy.
- Externí titulky lze vypnout v nastavení; vyhledávání používá IMDb ID z TMDb, pokud je dostupné.
- Stažené titulky mají jedinečné názvy, aby se navzájem nepřepisovaly.

Hlemist.kino 0.3.59 – oprava přepínače HellSpy a diagnostiky zdrojů
- Opraveno: nastavení HellSpy se nyní skutečně respektuje při společném vyhledávání.
- Kontrola zdrojů nově ověřuje dostupnost vyhledávacího API HellSpy.
- FastShare, WebShare a chování přehrávání z historie zůstávají beze změny.

0.3.40: Stabilizace první etapy auditu – kontrola zdrojů nyní ověřuje skutečně používaný TMDb klíč (včetně záložního), nefunkční přepínač kra.sk byl odstraněn a položky historie byly přesněji pojmenovány jako Nedávno hledané a Nedávno spuštěné; akce v kontextové nabídce byla opravena z nepravdivého „Označit jako zhlédnuté“ na „Odebrat z rozkoukaných“.

Hlemist.kino 0.3.29
- Epizody seriálů: doplněno datum premiéry do řádku a Kodi VideoInfoTag, jasné označení hodnocení TMDb, zachován počet dostupných souborů a popis epizody.

Hlemist.kino 0.3.27
- Oprava cache počtu souborů: částečné výsledky při chybě některého zdroje se neukládají.
- Prázdné výsledky se neukládají; po opravě přihlášení proběhne nové hledání.
- Nová verze klíče cache ignoruje starší potenciálně neúplné záznamy.
- Průběhový dialog informuje o připojení, přihlášení, hledání a vyhodnocení.

Hlemist.kino 0.3.23 – vývojová verze
Cíl: Kodi 21 Omega / Python 3 / Android TV 11

Nové v 0.3.0:
- Hlavní nabídka Filmy, Seriály a Hudba.
- V každé sekci položky Novinky za týden a měsíc, Vyhledávání a žánry.
- U Filmy a Seriály položka Nejlépe hodnocené na ČSFD.
- Nastavení převedeno na formát Kodi settings version=1.
- Zachováno dosavadní experimentální vyhledávání FastShare a WebShare.

Důležitá omezení:
- Katalogy, novinky, žánrové katalogy a žebříčky ČSFD zatím nejsou napojeny na datový zdroj; nabídka je připravena, ale tyto položky oznámí, že funkce ještě není dostupná.
- WebShare výsledky zatím nemají přehrávací URL; autentizace a file_link nejsou implementovány.
- FastShare přehrávání nebylo ověřeno na reálném účtu ani v Kodi. Může vyžadovat autorizaci a může spotřebovávat kredit.
- Uživatelská jména a hesla jsou pouze připravená pole nastavení; tato verze je zatím nepoužívá.
- Kra.sk není připojeno do veřejného vyhledávání.
- Žádná data ČSFD ani hodnocení nejsou simulována nebo vymyšlena.

Toto je vývojová verze, nikoliv hotové vydání.

Oprava 0.3.2:
- Opraveno směrování nabídky sekcí: při otevření Filmy/Seriály/Hudba se již znovu nevkládá hlavní nabídka do seznamu sekce.

Oprava 0.3.3:
- Nastavení přepsáno do formátu Kodi 21 (číselné popisky + strings.po, <default> jako element). Dříve nešlo nastavení otevřít.

Oprava 0.3.4:
- Textová pole (jméno, heslo) mají allowempty, jinak je Kodi nezobrazí.
- Opravena podmínka zašednutí polí při vypnutém zdroji.

Nové v 0.3.5:
- Katalogy Filmy/Seriály zapojeny: bez klíče veřejný Cinemeta (žánry, nejlépe hodnocené, anglicky),
  s TMDB klíčem (vestavěný v doplňku) české popisy a Novinky za týden/měsíc.
- Žebříček ČSFD stále není připojen; položka nově ukazuje hodnocení TMDB/IMDb.
- Hudba zatím katalog nemá.
- Kliknutí na titul spustí vyhledávání ve FastShare/WebShare.

Nové v 0.3.6 (Filmy a Seriály):
- Naposledy otevřené (titul otevřený z katalogu; není to sledování přehrávače).
- Novinky dle žánru (poslední měsíc, potřebuje TMDB klíč).
- Kids (rodinné a animované).
- Filtr: žánr, rok a řazení. Bez TMDB klíče jen rok NEBO žánr.
- Nejnovější streamy a Novinky dabované zatím nejsou (chybí datový zdroj).

Nové v 0.3.7:
- Štítky jazyka u výsledků hledání (CZ dabing, SK dabing, CZ tit., ...). Jde o odhad z názvu souboru, ne o ověření ve streamu.
- Nastavení Výsledky hledání: nejdřív CZ/SK soubory.

Nové v 0.3.8:
- Ověření jazyků ze souboru: u výsledku podržte (nebo klávesa C / Menu) a zvolte "Zjistit jazyky ze souboru".
  Načte se prvních ~0,75 MB a přečtou se stopy zvuku a titulků (MKV, MP4 s informacemi na začátku).
  U FastShare se může odečíst z kreditu. Výsledek se pamatuje 30 dní a ukáže se jako [ověřeno: ...].
- AVI a MP4 s informacemi na konci souboru tato verze nečte.

Nové v 0.3.9:
- Hudba: katalogy z veřejných zdrojů (Deezer: novinky, žánry, alba; Apple Music: žebříček CZ a SK). Koncerty zatím katalog nemají.
- Historie přehrávání ve Filmech, Seriálech i Hudbě. Přehrání jde přes doplněk, který ho zapíše.

Nové v 0.3.10:
- Nová ikona doplňku.

Nové v 0.3.11:
- Hodnocení IMDb (přes Cinemeta) a ČSFD u titulů ve Filmech a Seriálech. ČSFD nemá veřejné API, čte se z webu a může přestat fungovat při změně stránky. Pamatuje se 7 dní. Jde vypnout v Nastavení → Výsledky hledání.

Nové v 0.3.12:
- Hodnocení s barevným názvem zdroje a počtem hodnocení (IMDb, ČSFD, TMDB) v popisu titulu a jako hodnocení pro skin.
- Počet hodnocení IMDb potřebuje OMDb klíč (Nastavení → Výsledky hledání).
- Když ČSFD selže, důvod se zapíše do kodi.log ("Hlemist.kino hodnocení") a jednou se ukáže v upozornění.

Nové v 0.3.13:
- QR kód na ČSFD: u titulu ve Filmech/Seriálech podržte tlačítko a zvolte "QR kód na ČSFD". Odkaz vede na stránku filmu, pokud ji doplněk našel, jinak na vyhledávání podle názvu.


Nové v 0.3.16 (sloučení větví 0.3.13 a 0.3.15):
- ČSFD: hodnocení se ukáže jen při jisté shodě roku; QR kód na ČSFD se tvoří přímo v doplňku (bez internetové služby).
- FastShare: nejdřív klasické rozhraní s přímými odkazy, při prázdném výsledku záložní JSON rozhraní.
  Výsledek bez přímého odkazu doplněk při přehrání vysvětlí.

Nové v 0.3.17:
- Výsledky hledání: kvalita (4K, 1080p, 720p, SD) v řádku a řazení od nejlepší, filtr kvality a jazyka (s počty), rok na konci dotazu jako filtr ("Matrix 1999"), stejný soubor z více zdrojů jako jeden řádek s ×N.
- Můj seznam ve Filmech, Seriálech i Hudbě (kontextová nabídka v katalogu).
- Ověřit zdroje: úvodní nabídka a Nastavení → Pokročilé.

Nové v 0.3.18 (důraz na FastShare):
- U výsledků velikost a stopáž (např. 1.4 GB · 1:52:12).
- Výsledky bez přímého odkazu (WebShare, FastShare "free" odkazy) se ve výchozím stavu skrývají; jde zapnout v Nastavení → Výsledky hledání.

Opravy 0.3.23:
- Ověřit zdroje: předává přihlašovací údaje FastShare/WebShare a WebShare volá se správnými argumenty (dříve vždy CHYBA). Bez zadaných údajů zdroj označí jako neověřený.
- Zjistit jazyky ze souboru: funguje i pro FastShare (cookie z přípony |Cookie= se posílá jako hlavička) a WebShare (odkaz se nejdřív vyřeší).
- Hlavní nabídka: Ověřit zdroje už není složka bez ukončení seznamu; chybová hlášení katalogu neotevírají prázdnou složku.
- Historie přehrávání neukládá session cookie FastShare ani dočasný odkaz WebShare; při opakovaném přehrání se vytvoří nový.
- Token WebShare je ve skrytém nastavení.
- Informace o titulu přes nový InfoTagVideo (se zálohou na setInfo).
- Při selhání zdroje se v upozornění ukáže konkrétní důvod.


Verze 0.3.24:
- Seriály z TMDb se otevírají přes přehled řad, následně dílů a teprve potom souborů.
- U každého dílu se zobrazuje TMDb hodnocení a počet nalezených souborů.
- Počty souborů pro řadu se ukládají do lokální cache na 12 hodin.


Verze 0.3.25:
- Velikost souboru se zobrazuje přímo vedle názvu výsledku, aby byla viditelná i ve skinech Kodi, které nezobrazují druhý řádek.

Verze 0.3.26:
- Počty souborů u dílů se neukládají do cache, když hledání selže nebo nic nevrátí (dříve zůstávaly nuly 12 hodin).
- Počítání dílů načte až 3 stránky výsledků z WebShare, aby limit 50 nezkresloval počty u delších řad.
- Při počítání souborů k dílům se zobrazuje průběh; při chybě zdroje upozornění s důvodem.
- Správné skloňování (1 díl / 2 díly / 5 dílů, soubor / soubory / souborů).
- Otevření dílu už nezapisuje do historie hledání.
- Nastavení: vlastní TMDb API klíč (prázdné = záložní klíč). Doplněna atribuce TMDb.


0.3.28: U velikosti souboru se zobrazuje také označení zdroje F (FastShare) nebo W (WebShare); při shodě z obou zdrojů F/W.


0.3.30: U asijských filmů, seriálů a epizod se při chybějícím českém názvu použije anglický název z TMDb; originální název zůstává zachován jako doplňující informace, pokud je dostupný.


Verze 0.3.31: TMDb vyhledávání filmů používá přísné párování názvu (včetně původního názvu) a roku, aby se do výsledků nedostávaly nesouvisející soubory. Běžné textové hledání a epizody seriálů zůstávají beze změny.


0.3.32
- Added main-menu item Právě se stahuje using FastShare's official top listing API.
- Displays ranking, file size, duration, upload date and thumbnail where available.
- Playback uses the locally configured FastShare account session.


Verze 0.3.62 (12. 12. 2026)
- Přidána hlavní katalogová nabídka podle požadavku: doporučení, vánoční filmy CZ/SK a zahraniční, týdenní TOP 10, pohádky, české a slovenské tituly a divadlo/Cimrman.
- Doporučení Pro tebe vychází z historie přehrávání filmů.
- Žebříčky českých a slovenských titulů zobrazují skutečné ČSFD hodnocení, pokud se ho podaří načíst; při výpadku ČSFD je uživatel upozorněn a seznam zůstane podle katalogu TMDb.
- Položky TV program a Živá TV nejsou přidány.


Verze 0.3.64
- Uspořádání hlavního menu podle požadavku uživatele.
- Hudba odstraněna pouze z hlavního menu; modul a jeho nastavení zůstávají zachovány.

0.3.79: FastShare account credit/unlimited in source diagnostics, reuse login session, suppress raw diagnostic exceptions. No menu changes.

0.3.80: Izolace sledovani pozice na vlastni prehravani, ulozeni pozice pri chybe, chyba neni dokoncena epizoda, oprava ID serialu pri dalsim dilu. Automaticky fallback zatim nezaveden.

0.3.81: Sedm hlavních položek, společné Moje kino, lokální evidence jazykových nálezů (30 dní). Nejde o globální datum vydání.

0.3.82: OpenSubtitles – řazení CZ/SK, podobnost názvu, FPS/SDH, kontrola SRT a velikosti archivu.

0.3.83: FastShare history refresh retries original catalogue query and filename variants; exact filename required.

0.3.83.1: ResumeTime/TotalTime and owned-player seek fallback.

0.3.84: Film era folders, server-side release-date filters and newest-first catalogues. Playback unchanged.

0.3.85: Fix language-news recording during search and filter crash; distinguish verified tracks from filename guesses. No automatic provider scanning.

0.3.94: Volba OpenSubtitles, veřejné vyhledávání Titulky.com s odkazem a ruční import SRT. Přímé stahování Titulky.com není implementováno.


0.4.2 EASY START
Průvodce nastavením je dostupný v hlavní nabídce do dokončení nebo přeskočení a trvale v Nastavení a diagnostika. Nemění účty ani historii.

0.4.3: Odstranění duplicit před analýzou názvů, opakované využití jazykových tříd při řazení. Přehrávání beze změny.

0.4.4: Odhad celkového datového toku z velikosti a délky souboru; bez síťových požadavků.

0.4.4.2: Ochrana diagnostiky: obecné výjimky bez původního textu, HTTP stav zachován. Úložiště účtů Kodi se nemění.

0.4.4.3: Ruční kontrola verze balíčku na GitHubu v diagnostice. Bez automatické instalace.

Dobrovolná podpora autora: https://ko-fi.com/hlemist
V Nastavení a diagnostika lze zobrazit QR kód. Všechny funkce jsou zdarma.

0.4.4.6: Lifecycle: local snapshot of selected history files on first opening after version change; no automatic restore. Background news thread receives bounded shutdown wait.

0.4.4.7: Platnost verze 180 dní od vydání, informativní odpočet v diagnostice. Přehrávání není blokováno. Datum vydání musí být aktualizováno při každém novém balíčku.

0.4.4.8: TOP 30 měsíce (odhad) pro filmy a seriály; aktuální popularita TMDb, nikoli skutečný 30denní žebříček.

0.4.4.12 – 64 lokálních PNG náhledů menu. Ikony a thumb se nemění; zobrazení poster/landscape/fanart závisí na skinu Kodi.


0.4.4.29 – soukromý test opravy další epizody.
- Nabídka běží z živého času přehrávače, nezávisle na historii a události ukončení.
- Nejvýš jednou při přehrávání epizody. Ano otevře výběr zdroje, Ne pokračuje.
- Ověř v Kodi na vlastní/licencované epizodě, která má známý následující díl:
  přetoč na 1:10 před koncem, spusť přehrávání a čekej na malý dialog vpravo dole.
  Vyzkoušej zvlášť Ne (pokračuje) a Ano (otevře výběr další epizody).

Ve Filmech a Seriálech najdete Podle sledování a Tematické seznamy. V katalogu u titulu s ID TMDb podržte OK a vyberte Prozkoumat titul. Vyberte herce pro jeho filmografii v aktuální sekci. Kolekce jsou pouze u filmů. Vyžaduje dostupné TMDb.
