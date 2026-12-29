# Hlemist.kino 0.5.2.19 – průvodce přehráváním (historická stabilní řada)

**Pro 0.6.1 použijte [nový návod](NAVOD-061.md)**: menu TV programu, přímý výpis zdrojů, filtry a barevné označení byly změněny. Následující původní návod zachovává pokyny pro starší stabilní řadu.

Když některá služba neodpoví nebo najde jen soubor chráněný heslem, HK pokračuje v hledání epizody u dostupných zdrojů. Od druhé řady zkusí také zápis 2x03 místo S02E03. Pokud hledání epizody nic nenajde, HK může zkusit další název seriálu z TMDb. Při výběru dílu vyřadí rozporná čísla řad a epizod. Webshare soubory označené jako chráněné heslem HK přeskočí a oznámí jejich počet.

Při výběru dílu z katalogu může HK po neúspěšném hledání podle čísla zkusit název seriálu spolu s názvem epizody. Uzná i průběžné číslo mezi názvy. Samotné průběžné číslo k přiřazení nestačí.

TV program otevře dnešní seznam stanic s počtem filmů. Filmové stanice včetně HBO jsou nahoře. Vyber stanici a pak film podle začátku od 00:00 do 23:00 včetně. Výběr filmu otevře hledání v HK. Program nezahrnuje předplatné ani přímý přenos. Přes Změnit den lze vybrat 5 dní zpět až 14 dní dopředu. Seriály a všechny časy najdeš pod Kompletní program, seriály a archiv PVR.

TV program zobrazuje rok výroby, pokud je uveden u filmu. Při jediné přesné shodě názvu a roku se otevře rovnou výběr zdrojů. Bez roku nebo při více shodách vyber správný titul. Podobné názvy zobrazí až volba Hledat ručně v katalogu.

TV program rozlišuje zápisy (1) a 1. část jako tentýž díl. Při výpadku nabídne označený uložený program pro daný den. Poškozená data načte znovu. U filmů HK vysvětlí prázdný výsledek. Zapnutá automatická indexace po šesti hodinách znovu ověří položky v Kodi.

Při neúspěšném hledání filmu HK zkusí ještě jeden alternativní název, pokud ho zná. U souborů sjednotí zápisy (1) a 1. část. Jazykové novinky rozliší chybějící soubory od chybějící jazykové varianty. Pokud HK zná jen titulky, odhadne dabing podle názvu souboru. Pokud zná jazyk zvukové stopy, dá mu přednost před označením v názvu.

U filmu z katalogu může HK projít až dvě stránky Webshare na dotaz. Výsledky označené „Možná shoda“ najdeš na konci. Při prázdném výběru zkus „Hledat bez filtru názvu a roku“. U seriálů HK odvodí průběžné číslo z dostupných počtů epizod předchozích řad. Ve sportu otevřeš další blok přes „Vyšší čísla“. Jde o hledání podle čísla, nikoli potvrzení konání turnaje.

Fronta upozorní, pokud server neposkytne údaje potřebné k bezpečné obnově. Po přerušení pak HK začne od začátku. Po pěti pokusech bez obnovitelného pokroku se úloha zastaví.

TV program bez PVR nabízí české, slovenské a tematické stanice. Zvol skupinu, den a stanici nebo přehled Právě běží či Večer od 20:00. Časy a názvy pořadů se načítají z TV programu iDNES.cz do zařízení s hodinovou platností. Dostupnost se liší podle dne a stanice. Pro zpětné přehrání vyber stanici označenou TV služba Kodi.

TV program v hlavním menu nabízí 5 dní zpět, dnešek a 14 dní dopředu. Vyber stanici a den. U TV služby Kodi (PVR) lze zkusit přehrát skončený pořad, pokud to podporuje poskytovatel a předplatné. Rozsah dat závisí na zdroji. V nastavení PVR a živého vysílání v Kodi nastav ukládání programu alespoň na 5 dní zpět a 14 dní dopředu. Samostatné stanice ČT nabízejí popis a odkazy, nikoli přehrávání. ČT povoluje jeden nový dotaz za minutu a od 1. 1. 2027 budou minulé dny dostupné jen z dříve načtených dat nebo přes PVR. Značka +1 znamená vysílání po půlnoci dalšího dne.

Ve Filmech i Seriálech otevři Anime pro japonsky mluvené animované tituly z TMDb. Pro konkrétní díl zvol Seriály → Hledat seriál → název → řada → díl. HK kontroluje název a číslo dílu. U první řady zkusí při prázdném výsledku také samotné číslo za názvem. Bez čitelného názvu nebo dostupných údajů o titulu nelze soubor spolehlivě přiřadit.

[Návod k instalaci a aktualizaci](../README.md). Nastavení najdete v **Moje doplňky → Video doplňky → Hlemist.kino → Nastavit → Přehrávání**.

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

## Když čas intra chybí

Na začátku delší epizody se může objevit **Posunout o 60 s**. Jde o pevný skok po potvrzení. Pokud tlačítko necháte zmizet, přehrávání pokračuje bez posunu.

## Další epizoda

U online seriálu se známým následujícím dílem se nabídka obvykle objeví minutu před koncem. U krátkých epizod se objeví později.

- **Ano** zastaví aktuální díl a otevře výběr zdroje další epizody. Vyberte soubor, který chcete přehrát.
- **Ne** ponechá aktuální díl běžet.
- Pokud Kodi hledání neotevře, doplněk se v aktivním okně videí pokusí otevřít výběr ještě jednou.
- Pokud hledání nenajde soubor, zvolte **Hledat znovu bez filtrů**. Při známém seriálu a řadě lze zvolit i **Zpět na seznam epizod**.

Nabídku další epizody a tlačítko intra lze v nastavení přehrávání vypnout samostatně. V dětském režimu jsou vypnuté.

## Hodnocení na ČSFD

QR kód pro hodnocení se nabízí pouze u filmů. Po naskenování vyberte správný film a hodnocení odešlete na ČSFD sami. Nabídku po přehrání lze vypnout v nastavení. QR kód pro dobrovolnou podporu vývoje je samostatná funkce.

[Offline sledování](NAVOD-offline-052.md) · [Hlášení chyb](https://github.com/HlemistCz/Hlemist.kino/issues)
