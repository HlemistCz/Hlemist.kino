# HK 0.4.9.4 — zálohy profilů a ČSFD po zhlédnutí (26. 12. 2026)

**Stav: testovací kandidát.** Navazuje na [0.4.9.3 Stability Update](STABILITY-0.4.9.3-TEST.md). Oficiální 0.4.9.2, veřejné balíčky a katalog Kodi se tímto nemění.

## Změny

1. **Soukromé zálohy rodinných profilů.** Před změnou verze se vytvoří lokální ZIP s ověřením CRC a SHA-256 každého souboru v manifestu; uchovávají se poslední tři automatické snímky. Ruční snímky se nemažou. Ruční vytvoření: Rodinné profily → Správa profilů a PINu → Vytvořit soukromou zálohu profilů, bez přehrávání a s rodičovským PINem, pokud je nastaven.
2. ZIP pokrývá hlavní, ostatní aktivní a archivované profily, historii, seznamy, dokončené filmy/díly, značky intra a schválené dětské soubory. Záloha obsahuje i profilový seznam a dosavadní ověřovací údaje PINu (saltovaný hash, nikoli PIN v otevřeném textu). Soukromá nešifrovaná data nepřenášet na GitHub. Nastavení poskytovatelů (settings.xml), logy a samostatné tokeny se nezálohují. Historie může obsahovat citlivé URL; zálohu uchovávat pouze soukromě.
3. Manifest obsahuje i seznam chybějících spravovaných souborů pro přesnou ruční obnovu. Automatická obnova záměrně není implementována: při vypnutém Kodi je nutné nejprve uložit celý současný addon_data a obnovit pouze vyjmenované soubory. Návod je v README.txt a help. Obnova z testovacího ZIPu do oddělené složky ověřena fixture, ne na živém zařízení. Automatická záloha při běžícím Kodi není globálně transakční; ruční zálohování vyžaduje zastavené přehrávání.
4. **ČSFD po zhlédnutí.** Nastavení → Přehrávání → Nabídnout hodnocení na ČSFD po zhlédnutí (výchozí zapnuto, lze vypnout). Po skutečném dokončení podle pravidel historie se nabídka odloží za ukončení přehrávání a opuštění fullscreen; nebude zobrazena při chybě, dětském profilu, změně relace/profilu nebo potvrzené další epizodě. V případě potvrzení se otevře místně vytvořený QR kód na vyhledávání podle názvu. U seriálu se hledá seriál (ne tvrzení o přesném odkazu konkrétní epizody). Zhlédnuté tituly mají v kontextové nabídce také Ohodnotit na ČSFD (QR). Vlastní přihlášení a hodnocení probíhá na webu ČSFD; HK neukládá ČSFD heslo a samo nic nezapisuje do účtu. Skutečné naskenování QR na telefonu neověřeno.
5. Texty nastavení CS/EN, návod, help, verze a historie změn aktualizovány. Zachovány opravy z 0.4.9.3.

## Výsledky kontroly

Z rozbaleného finálního kandidáta **135/135 offline testů** (95 historická brána, 21 stabilizačních scénářů aktualizovaných pro nové nastavení, 19 nových scénářů záloh a ratingu). Nové testy: [test_backup_rating_0494.py](../tests/test_backup_rating_0494.py), [test_stability_0494.py](../tests/test_stability_0494.py). Testy nepoužívají osobní data, účty, síť ani Kodi.

ZIP: 181 souborů, CRC bez chyb, XML/Python syntaxe zkontrolovány, žádné userdata, zálohy, logy ani Python cache; uživatelská jména, hesla, tokeny a API klíče v settings.xml mají prázdné výchozí hodnoty. Dříve veřejně distribuovaný fallback TMDb klíč z 0.4.9.2 zůstává; žádná nová hodnota se do patche nedostala. Před veřejným vydáním ověřit oprávnění k distribuci.

SHA-256 testovacího ZIPu: `9e68d45306312014a05f5d52622de582fafa4bed9373ee56014a6243a63c38ef`.

Reprodukce: aplikovat [patch 0.4.9.3](../patches/0.4.9.3-stability-test.patch) na přesný veřejný strom 0.4.9.2, poté [patch 0.4.9.4](../patches/0.4.9.4-backup-rating-test.patch). Oba ověřeny bez fuzz, všech 181 výsledných souborů shodných s kandidátem.

## Před vydáním
- Skutečný Android telefon/TV: aktualizace 0.4.9.2 → kandidát, ověřit vlastní profily, zálohu a její soukromé umístění, dětská schválení, normální přehrávání, titulky, resume, další epizodu, QR po skončení a ruční QR v historii.
- Otevřené: dynamický sportovní kalendář UFC/OKTAGON, experimentální KRA.SK, oprávnění distribuovaného TMDb fallback klíče, živé testování.
- Automatický zápis do ČSFD účtu není implementován (QR je bezpečnější ruční workflow).
- Pokud se po testování sestava změní, oficiální vydání musí mít vyšší verzi; jinak stejné číslo Kodi nemusí automaticky nahradit.
