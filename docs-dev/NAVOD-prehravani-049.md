# Hlemist.kino 0.4.9 – průvodce přehráváním

Testovací sestavení 0.4.9. Veřejný katalog zůstává na 0.4.8.4. Instalační ZIP poskytnutý autorem instalujte přes Nastavení → Doplňky → Instalovat ze souboru ZIP; nerozbalujte. Před testem zazálohujte celý adresář uživatelských dat doplňku, neodinstalovávejte ho.

## Nastavení přeskočení intra
1. Otevřete **Seriály**, najděte seriál a zobrazte jeho řady.
2. V kontextové nabídce řady (na mnoha ovladačích dlouhý stisk OK) vyberte **Nastavit přeskočení intra**.
3. Zadejte ručně začátek a konec podle konkrétních epizod, např. 00:25 a 01:15. Potvrďte. Podporovaný formát je MM:SS nebo sekundy; začátek nejvýše 10 minut a délka 3–180 sekund.
4. Spusťte epizodu. Během zadaného intervalu se zobrazí **Přeskočit intro? – Přeskočit / Ponechat**.
5. Přeskočit provede jednorázový skok na ručně zadaný konec. Ponechat nebo zavření dialogu ponechá video beze změny. Dialog je nejvýše jednou za přehrávání.
6. V kontextové nabídce lze čas změnit nebo odstranit.

Časy jsou místní pro aktivní profil a řadu, nikoli automaticky detekované. Pokud se intro liší mezi epizodami nebo verzemi souborů, zadaný čas nepoužívejte bez kontroly. Posun se neprovádí automaticky ani mimo nastavený úsek. U posledního dílu bez další epizody může být intro nabídnuto také.

## Další epizoda
Přibližně 60 sekund před koncem (u kratších epizod později, podle dosavadního omezení na čtvrtinu délky) se u seriálu s dostupnými metadaty zobrazí **Vybrat další epizodu? Ano/Ne**. Ano zastaví nynější přehrávání a otevře výběr zdroje dalšího dílu. Ne zachová přehrávání. Nejde o automatické přehrání nového zdroje.

## Nastavení a omezení
**Nastavení doplňku → Přehrávání** umožňuje vypnout obě nabídky nezávisle. Dětský režim obě nabídky zakazuje. Funkce přeskočení intra vyžaduje zadaná data a schopnost Kodi přejít na konkrétní čas v přehrávaném souboru.

## Co ověřit v Kodi před vydáním
- Nastavení a odstranění intra, profilová izolace, seriál bez další epizody.
- Potvrzení, odmítnutí, uplynutí intervalu a pokračování od rozkoukané pozice (žádný nevyžádaný skok).
- Další epizoda v běžné řadě a na hranici řad, odmítnutí, chyba zdroje.
- Vypnutí obou voleb a dětský režim.
- Zobrazení dialogů a ovládání dotykem/ovladačem na TV a Androidu. 64 offline testů prošlo, reálné chování zatím neověřeno.

[README](../README.md) · [Přehled verzí](../CHANGELOG.md) · [Hlášení chyb](https://github.com/HlemistCz/Hlemist.kino/issues)
