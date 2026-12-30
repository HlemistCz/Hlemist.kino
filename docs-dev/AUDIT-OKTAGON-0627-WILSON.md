# HK 0.6.2.7 – kořenový audit sportovního výběru (30.12.2026)

Výchozí veřejný tag `v0.6.2.7`, commit `160c10fb0fdd26e7e0c601c4eadda2c161a66b96`, SHA-256 instalačního ZIP `18649da3b3b20f133210c3b64fee49a882f8b5446147d8086af33806b8be30cb`. Hash ověřen vůči release, upravované zdrojové a testovací soubory shodné s tagem před úpravou.

## Doložené příčiny a rozsah

1. `sport_numbers` měl pevný výchozí bod OKTAGON 80. Oficiální pořadatel doložil [OKTAGON 100 dne 29.12.2026](https://oktagonmma.com/en/events/oktagon-100-prague/). Výchozí seznam byl zastaralý o 20 čísel; vyšší čísla byla až ve vedlejší položce. Oprava: výchozí ověřený bod 100, datum a zdroj, respektování explicitního historického nebo vyššího bodu a označení ručního výběru neověřených čísel. Nejedná se o živý kalendář; do budoucna je vhodný ověřený, podporovaný zdroj metadat.
2. Sportovní výběr používal zbytečnou druhou složku a další dotaz. Výsledek se mohl mezi dvěma dotazy změnit. Oprava: přímý seznam variant; jeden průchod poskytovatelů. Stávající kontrola organizace a čísla zůstala zachována.
3. Omezený výsledek od poskytovatelů a filtrace byly nerozlišitelné od skutečné absence záznamu. Oprava: pouze agregované počty (unikátní výsledky, vyřazené chráněné položky, shoda názvu/čísla, nepřehratelné, uživatelský filtr, chyba zdroje, zobrazené). Žádné nové síťové dotazy, neukládat URL ani tokeny, neobcházet hesla/DRM. Chráněné soubory nadále vyřazeny. Hláška o hesle již nepřisuzuje každý chráněný výsledek jedinému poskytovateli.

**Nedoložené:** skutečný počet oprávněných souborů ke konkrétním turnajům na uživatelských účtech, skutečné přehrání a příčina konkrétního jediného záznamu. Nedoplňujeme neověřené záznamy ani neprovádíme hromadné vyhledávání sportovních přenosů. Při další praktické zkoušce zaznamenat pouze agregovanou diagnostiku, přesnou verzi, zařízení a aktivní filtry; log bez hesel/tokenů/privátních adres. Testy níže jsou offline se syntetickými položkami.

## Testy

- Python 3.12.16; syntaxi pěti změněných Python souborů navíc ověřil parser v režimu 3.8 (nikoli skutečný běh na 3.8).
- Před opravou: nové testy reprodukovaly výchozí 80 a chybějící vysvětlení nulového výsledku (2 selhání).
- Po opravě: 9/9 testů navigace včetně historického a neplatného anchoru, 3/3 přehrání navigačních cest přes `default.py` s vypnutou sítí, syntetickými výsledky a kontrolou jediného dotazu/hesla/filtru.
- Porovnání 57 testovacích skriptů: původní 726 PASS, 4 FAIL, 3 ERROR z 733 vykonaných testů; po opravě 731 PASS, 4 FAIL, 3 ERROR z 738. Dva další skripty v obou případech skončily před startem testů (historická integrace 0.6.2.6 a modul channels, který v aktuálním balíčku není). Stejné názvy selhávajících scénářů: starý očekávaný počet rout (dvě sady), 180 namísto 60 dní, stará očekávaná verze manifestu, chybějící explore/menu_art v AST fixture, chybějící historický ZIP pro upgrade. Žádné nové selhání.

## Brána vydání

Pouze kandidátní změny na oddělené větvi. Nepovyšovat na stabilní release bez nezávislé akceptace a ověření Android TV/Windows, bez kontroly ZIP a aktualizace. Vydání .7 zůstává beze změny. Testovat nejprve nabídku aktuálních a starších turnajů a diagnostiku skutečných oprávněných výsledků bez přehrávání neověřených souborů. ČSFD a TV program jsou samostatné závady a tento commit je neřeší.
