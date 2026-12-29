# Hlemist.kino 0.6.1 – aktuální uživatelský návod

**Stabilní vydání 0.6.1.16, [stáhnout ZIP](https://raw.githubusercontent.com/HlemistCz/Hlemist.kino/main/docs/plugin.video.hlemistkino-0.6.1.16.zip).** Nyní dostupné i přes původní repozitář Kodi. Jde o stejný bitově ověřený balíček jako komunitní sestavení .16; vnitřní text může ještě uvádět komunitní test. Návrat na .27 je možný po soukromé záloze. Úplná praktická akceptace všech funkcí zatím neproběhla.

Instalace: použijte ověřený samostatný ZIP testovacího sestavení, v Kodi otevřete Nastavení → Doplňky → Instalovat ze souboru ZIP. ZIP nerozbalujte. Před aktualizací ukončete Kodi a soukromě zazálohujte celý addon_data; nemažte původní data. [Obecný návod k instalaci](../README.md).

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
0.6.1.7: sjednocená práce se zámky a bezpečné opakování při souběhu. A–Z udržuje oddělené ověřené snímky; uživatelská data nemaže. 0.6.1.13 opravila nekompatibilní převod data na Kodi. Marek potvrdil funkčnost TV programu na své televizi. Další praktické testy katalogu, A–Z, filtrů, vzhledu, přehrávání a migrace jsou stále potřebné. Verze .16 byla povýšena na stabilní na základě rozhodnutí Marka; nemažte data ani neměňte nastavení repozitáře bez potřeby.


## Další návody
- [Přehrávání, titulky, intro a další epizoda](NAVOD-prehravani-049.md)
- [Offline knihovna a úložiště](NAVOD-offline-052.md)
- [Rodinné profily](NAVOD-rodinne-profily.md)
- [Podrobnosti A–Z a SQL benchmark](AZ-DISCORD-061.md)
- [Testovací protokol](TEST-061.md)
- [Přehled verzí](../CHANGELOG.md)

Používejte pouze zdroje a obsah, k nimž máte oprávnění.
