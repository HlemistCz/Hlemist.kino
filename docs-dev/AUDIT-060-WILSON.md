# HK 0.6.0 – kontrola jazykových Novinek a obnovy profilu
29. 12. 2026. Výchozí commit e7fb75d. Změny jsou vývojové; veřejná 0.5.2.27 se nemění.

## Kořenové příčiny a opravy
- Nová SQLite cache Novinek ověřovala typy a Unicode, ale starší JSON cache jazykových Novinek měla slabší vstupní kontrolu. Neplatný znak v názvu nebo metadatech vyvolal chybu při tvorbě Kodi URL a přerušil výpis ostatních titulů. Nyní se kontrolují jednotlivé záznamy včetně klíčů a hodnot, a jen vadné položky se přeskočí.
- SQL profil je odvozený z autoritativních JSON seznamů. Předchozí obnova ukládala trvalé surové kopie již rekonstruované SQL databáze; ty mohly uchovat smazanou historii. Při opravě zůstává původní DB v místě až do ověřeného atomického nahrazení. Neúspěšná obnova ji nezničí; po úspěšné obnově nezůstává surová duplicitní kopie. Starší redundantní karantény z vývojových verzí se při přístupu k historii uklidí pouze pokud lze ověřit autoritativní seznamy a není rozpracovaný transakční žurnál. Symlinky, jiné profily, neznámé názvy a migrační zálohy se nemění. Pokud jsou kanonická data poškozená, karanténa zůstane pro bezpečnou obnovu; kontrola se opakuje později. Nejde o garanci fyzického forenzního vymazání média.

## Ověření
- Nových 10 testů v test_language_json_boundary.py a test_profile_quarantine.py.
- Upraven očekávaný výsledek starého testu obnovy: místo trvalé surové kopie se testuje zachování původní DB při selhání nahrazení, zachování všech platných seznamů a po úspěchu absence redundantní kopie.
- Python 3.12.16/Linux: 515/515 aktuálních a 83/83 historických testů, 17/17 původních nezávislých syntetických scénářů (včetně rollbacku), 4/4 předchozích poruchových scénářů Novinek.
- Skutečné Kodi / Android TV, přehrávání a služby bez autorizovaných testovacích přístupů nebyly ověřeny.

Před označením za stabilní: CI všech podporovaných verzí Pythonu, komunitní Android TV validace a ověření aktualizačního balíčku.
