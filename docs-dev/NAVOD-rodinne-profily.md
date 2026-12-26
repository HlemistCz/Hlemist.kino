# Uživatelský návod Hlemist.kino – rodinné profily a dětské kino

Veřejný katalog Kodi k 26. 12. 2026 nabízí **0.4.8.4**. Rodinné profily jsou součástí tohoto vydání; dětské kino zůstává beta funkcí. Pokud máte stejnou testovací verzi 0.4.8.4, Kodi ji automaticky nepřeinstaluje; veřejný ZIP lze nainstalovat ručně.

## 1. Instalace a aktualizace
- Veřejné vydání: postup [instalace přímo v Kodi](../README.md#instalace-přímo-v-kodi) nebo z [repozitáře](https://hlemistcz.github.io/Hlemist.kino/).
- Testovací sestavení: stáhněte ZIP poskytnutý autorem, nerozbalujte jej. V Kodi zvolte Nastavení → Doplňky → Instalovat ze souboru ZIP. Podle potřeby povolte Neznámé zdroje, instalujte jen důvěryhodný soubor.
- Při aktualizaci přes existující doplněk jej neodinstalovávejte a nemažte uživatelská data. Úplně zavřete Kodi, znovu jej otevřete a zkontrolujte číslo verze v Moje doplňky → Video doplňky → Hlemist.kino.
- Před instalací testu si při ukončeném Kodi zazálohujte celý adresář uživatelských dat doplňku (userdata/addon_data/plugin.video.hlemistkino). Zálohu uchovejte soukromě, obsahuje nastavení a může obsahovat údaje účtů. Nepřepisujte novější stav starší verzí bez zálohy.

## 2. První kroky
V HK otevřete **Nastavení a diagnostika → Průvodce nastavením**. Nastavte vlastní účty, jazyk a ověřte dostupnost služeb. Průvodce nabízí také Rodinné profily a nápovědu. Používejte pouze zdroje a obsah, ke kterým máte oprávnění.

## 3. Rodinné profily
1. Otevřete v hlavním menu **Profil: Hlavní** (nebo jméno aktivního profilu).
2. Zvolte **Přidat profil** a zadejte jedinečný název (nejvýše 24 znaků).
3. Nový běžný profil se aktivuje. Chcete-li přepnout, vyberte jiný profil. Před přepnutím ukončete přehrávání.
4. Výběr je dostupný i v **Nastavení doplňku → Rodinné profily → Vybrat nebo přidat profil**, v průvodci a v Nastavení a diagnostika.

Každý profil má vlastní historii vyhledávání a přehrávání, rozkoukané a zhlédnuté pořady, Můj seznam a doporučení vycházející z jeho historie. Účty poskytovatelů a technické nastavení jsou společné. Hlavní profil zachová původní data. Maximálně osm aktivních profilů včetně Hlavního; běžné profily nejsou samostatnými soukromými účty.

### Správa profilů
Otevřete **Rodinné profily → Správa profilů a PINu**.
- Přejmenování nemění historii ani identifikátor profilu.
- Archivace skryje neaktivní profil, ale nemaže jeho soubory. Hlavní a právě aktivní profil nelze archivovat.
- Obnovení archivovaného profilu vrátí jeho původní data, pokud je místo mezi osmi aktivními profily.
- Maximálně 32 archivovaných profilů. Názvy musí být jedinečné i v archivu.
- Pokud je nastaven rodičovský PIN, je vyžadován i při správě profilů. Změnu PINu potvrďte původním PINem.

## 4. Dětské kino – beta omezený režim
1. V dospělém profilu vyberte **Přidat dětský profil**. Při prvním vytvoření nastavte a zopakujte šestimístný PIN. Zůstanete v dospělém profilu.
2. Vyhledejte pořad, otevřete seznam souborů a osobně zkontrolujte konkrétní soubor WebShare či HellSpy.
3. V kontextové nabídce souboru (dlouhý stisk OK na mnoha ovladačích nebo kontextové menu Kodi) zvolte **Schválit soubor pro dětské kino**. Vyberte dítě, potvrďte kontrolu obsahu a zadejte PIN.
4. V Rodinných profilech přepněte na dítě. Zobrazí se jen schválené soubory. Rozkoukané soubory lze obnovit.
5. Návrat: **Rodičovský režim – zadat PIN**, vyberte běžný profil a zadejte PIN. Po pěti chybných pokusech je přístup na pět minut uzamčen.
6. V dospělém profilu použijte **Správa schválených souborů**, vyberte dítě a položku k odebrání.

**Omezení:** automatické věkové hodnocení není implementováno. FastShare nelze schvalovat, protože trvalý identifikátor souboru není v používané odpovědi ověřen. Dětský režim nenabízí volné vyhledávání, náhradní zdroje, externí titulky ani další epizodu. Kontrola se týká HK, nikoli celého Kodi, jeho historie nebo ostatních doplňků. Rodič vždy ověřuje obsah; zdroj se může změnit. PIN nemá v této beta funkci samoobslužné obnovení.

## 5. Když něco nefunguje
- **Profily nevidíte:** zkontrolujte verzi 0.4.8 nebo novější vydání, ukončete Kodi a znovu otevřete hlavní menu HK.
- **Přepnutí nefunguje:** nejprve zastavte přehrávání; případně otevřete nové hlavní menu místo staré nabídky.
- **Dětský seznam je prázdný:** v dospělém profilu ověřte, že byl konkrétní soubor schválen správnému dítěti.
- **Schválený soubor není dostupný:** rodič musí zkontrolovat nový soubor a znovu schválit. Režim nevybere náhradní soubor sám.
- **PIN nefunguje:** zkontrolujte šest číslic a vyčkejte pět minut po uzamčení. Nemažte data ani nezkoušejte starší verzi; PIN v testu nelze obnovit z nabídky.
- **Obecné chyby:** Nastavení a diagnostika → Nápověda a řešení problémů / Ověřit zdroje a kredit. Do hlášení připojte verzi HK a Kodi, typ zařízení, přesný postup a anonymizovaný log. Nesdílejte hesla, PINy, tokeny ani přehrávací odkazy.

[README](../README.md) · [Přehled verzí](../CHANGELOG.md) · [Nahlásit chybu](https://github.com/HlemistCz/Hlemist.kino/issues)
