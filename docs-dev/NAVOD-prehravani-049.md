# Hlemist.kino 0.4.9.2 – průvodce přehráváním

Veřejné vydání 0.4.9.2 (intro beta). Aktualizujte z repozitáře Hlemist.kino nebo použijte veřejný ZIP; nerozbalujte. Pokud máte ruční testovací ZIP 0.4.9.2, Kodi stejnou verzi automaticky znovu nenabídne. Před testem zazálohujte celý adresář uživatelských dat doplňku, neodinstalovávejte ho.

## Nastavení přeskočení intra
1. Otevřete **Seriály**, najděte seriál a zobrazte jeho řady.
2. V kontextové nabídce řady (na mnoha ovladačích dlouhý stisk OK) vyberte **Nastavit přeskočení intra**.
3. Zadejte ručně začátek a konec podle konkrétních epizod, např. 00:25 a 01:15. Potvrďte. Podporovaný formát je MM:SS nebo sekundy; začátek nejvýše 10 minut a délka 3–180 sekund.
4. Spusťte epizodu. Během označeného intra se vpravo dole jednou zobrazí malé tlačítko **Přeskočit intro** (pokud je zapnuté). Video se nezastaví. OK nebo dotyk provede skok; Zpět tlačítko zavře. Bez zásahu po konci úseku zmizí. Doplněk také poskytuje značky pro kompatibilní skin.
5. Na výslovný povel uvnitř označeného úseku proběhne skok na jeho konec. Bez povelu přehrávání pokračuje.
6. V kontextové nabídce lze čas změnit nebo odstranit.

Časy jsou místní pro aktivní profil a řadu, nikoli automaticky detekované. Pokud se intro liší mezi epizodami nebo verzemi souborů, zadaný čas nepoužívejte bez kontroly. Posun se neprovádí automaticky ani mimo nastavený úsek. U posledního dílu bez další epizody může být intro nabídnuto také.

## Integrace do časové osy
Malé tlačítko nevyžaduje úpravu skinu. Vestavěný skin se automaticky nemění, bez integrace v něm značky neuvidíte. V instalačním ZIP je `resources/skin-integration/README-CS.txt`, experimentální XML fragment `estuary-intro-range.xml` pro vlastní skin a volitelný `hlemist-intro-keymap.xml` pro F8. U TV je třeba zvolit konkrétní nepoužívanou klávesu ovladače. Skutečné zobrazení a ovládání musí být ověřeno na Kodi. Nejde o hotové univerzální řešení všech skinů.

## Další epizoda
Přibližně 60 sekund před koncem (u kratších epizod později, podle dosavadního omezení na čtvrtinu délky) se u seriálu s dostupnými metadaty zobrazí **Vybrat další epizodu? Ano/Ne**. Ano zastaví nynější přehrávání a otevře výběr zdroje dalšího dílu. Ne zachová přehrávání. Nejde o automatické přehrání nového zdroje.

## Nastavení a omezení
**Nastavení doplňku → Přehrávání** umožňuje vypnout přeskočení intra a značky, malé tlačítko i nabídku další epizody. Dětský režim tyto funkce zakazuje. Funkce přeskočení intra vyžaduje zadaná data a schopnost Kodi přejít na konkrétní čas v přehrávaném souboru.

## Co ověřit v Kodi po aktualizaci
- Nastavení a odstranění intra, profilová izolace, seriál bez další epizody.
- Rychlý povel, žádný povel, uplynutí intervalu a pokračování od rozkoukané pozice (žádný nevyžádaný skok).
- Další epizoda v běžné řadě a na hranici řad, odmítnutí, chyba zdroje.
- Vypnutí obou voleb a dětský režim.
- Zobrazení značek v kompatibilním skinu, skok na TV a Androidu, zachování běžného ovládání. 77 offline testů prošlo, reálné chování zatím neověřeno.

[README](../README.md) · [Přehled verzí](../CHANGELOG.md) · [Hlášení chyb](https://github.com/HlemistCz/Hlemist.kino/issues)
