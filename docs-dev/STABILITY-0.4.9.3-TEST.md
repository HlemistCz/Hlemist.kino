# HK 0.4.9.3 — stabilizační test (26. 12. 2026)

**Stav: testovací kandidát.** Oficiální 0.4.9.2 a katalog Kodi se tímto nemění. Základ je přesný veřejný strom 0.4.9.2; změny jsou v [patchi](../patches/0.4.9.3-stability-test.patch). Patch ověřen aplikací s nulovým fuzz, všech 179 souborů výsledného stromu se shoduje s kandidátem. Vydání ZATÍM neaktivovat v automatickém repozitáři.

## Opravy z reverzního auditu

- R01/R02: samostatné české a slovenské filmy, společné katalogy, ČSFD výběr, vánoční CZ/SK a zahraniční podle období; zachováno původní společné členění.
- R03: Můj seznam ukládá katalogovou identitu, rok a originální název pro nové položky. Seriály otevírají řady. Stejnojmenné položky s různými ID se nepřepisují; staré záznamy bez ID se ponechávají a otevírají dosavadním hledáním.
- R04/R05: explicitní ČSFD výběr funguje nezávisle na přepínači zobrazení hodnocení. Zachována stránkovací navigace při prázdném seznamu. Pořadí je po stránkách ověřených TMDb kandidátů, nikoli celý ČSFD.
- R06: potvrzení Ano při další epizodě označuje aktuální díl jako dokončený, pouze pokud jde o přehrávání vlastněné aktuální relací. Ne, chyba nebo jiné video tuto značku nedostanou. Běžné zastavení bez potvrzení má dosavadní práh 92 %.
- Rozkoukané: identita filmu podle TMDb ID, seriálu podle ID + řada + epizoda, nikoli podle názvu souboru. Nabídka alternativního zdroje, zachovaná možnost přehrát od začátku. Dětský režim nadále používá schválený konkrétní soubor. Jiný střih může mít jinou časovou osu.
- Titulky: normální spuštění neprovádí síťové hledání externích titulků; nová výslovná volba v kontextovém menu souboru připravuje SRT odděleně, teprve poté spouští video. Zkráceny timeouty OpenSubtitles a Titulky.com. Zrušení přípravy nepřepisuje rozkoukanou pozici. Příčina historického zamrznutí Kodi nebyla prokázána a kompletní runtime test je stále nutný.
- ČSFD: jednoznačný viditelný název nebo originální název a rok v kontextu konkrétního výsledku; odmítnutí více shod a známého konfliktu typu. Cache invalidována změnou schématu. Při nejasné shodě raději žádné hodnocení než nesprávné. Skutečné HTML a dostupnost ČSFD je třeba ověřit živě.
- Návod, nápověda, metadata verze a texty nastavení CS/EN aktualizovány.

## Ověření

95 předchozích offline testů (legacy 18, language news 9, profiles 11, parental 12, profile admin 11, profile UI release 7, intro small dialog 27) + 21 testů stability = **116/116**. Nové testy: [test_stability_0493.py](../tests/test_stability_0493.py). Historické testy reverzního auditu jsou charakterizační pro starý build a nepoužívají se jako pozitivní brána pro kandidáta.

Kontrola ZIP: 179 souborů, ZIP CRC bez chyb, všechna XML a Python syntaxe v pořádku, addon ID zachováno, verze 0.4.9.3. Žádné userdata, logy ani Python cache; výchozí hodnoty uživatelských jmen, hesel, tokenů a API klíčů v settings.xml prázdné. Dříve veřejně distribuovaný vestavěný fallback TMDb klíč zůstal nezměněný; patch jeho hodnotu neobsahuje. Jeho oprávnění k distribuci nebylo ověřeno; před oficiálním vydáním vyjasnit.

ZIP SHA-256: `ffe6c124eb750c122fde51399c2656b4d6a0e8cd780a60e3617d4b5a1add8377`.

## Test před veřejným vydáním
Zálohovat celý addon_data/plugin.video.hlemistkino při vypnutém Kodi; instalovat test ZIP ručně bez odstranění dat. Restart Kodi; ověřit verzi. Otestovat Android telefon a TV: přechod z 0.4.9.2; změna zdroje rozkoukaného titulu; výběr řady ze seznamu; krátká epizoda Ano/Ne; běžné spuštění ENG filmu; explicitní titulky a zrušení; ČSFD shoda a další strana. Ověřit profilovou izolaci a dětský seznam. Živé externí služby ani skutečné Kodi nebyly v tomto testu dostupné.

**Otevřeno:** automatický zápis hodnocení ČSFD po zhlédnutí, integrace KRA.SK (experiment), dynamický sportovní kalendář, úplná záloha rodinných profilů, oprávnění fallback klíče, živé testování. Bez těchto ověření nelze označit celé vydání za bezchybné. Test 0.4.9.3 se v Kodi hlásí jako 0.4.9.3; pozdější změněná oficiální sestava musí dostat vyšší číslo nebo být ručně přeinstalována.
