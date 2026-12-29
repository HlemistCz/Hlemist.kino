<p align="center">
  <img src="./assets/hlemist-kino.webp" width="190" alt="Logo Hlemist.kino">
</p>

# Hlemist.kino pro Kodi

## Vývojová řada 0.6.1 (komunitní test)

**Veřejná stabilní verze 0.5.2.27 zůstává beze změny.** Předchozí veřejná ruční beta byla 0.6.0.1. Tato větev dokumentuje komunitní sestavení 0.6.1.16, které je určené k ručnímu ověření, ne k automatické aktualizaci stabilní větve.

- [Aktuální návod 0.6.1](docs-dev/NAVOD-061.md) – přechod na interní SQLite, Moje kino, Anime, Česká divadla, A–Z místní knihovny, Novinky s horním filtrem, přímé výsledky, pokročilé filtry s předvolbami, TV program, barevná kvalita a kompaktní názvy.
- [Přehled změn od 0.5.2.27](CHANGELOG.md) · [Testovací protokol](docs-dev/TEST-061.md) · [Aktuální roadmapa](ROADMAP.md).
- [Text pro Muse/Discord](docs-dev/DISCORD-061.md) – návrh, nikoli oznámení již vydané stabilní verze.

A–Z zatím pracuje pouze s vlastní knihovnou Kodi, ne s úplným online katalogem. Technické příznaky zdrojů jsou odhady, pokud nejsou ověřené. TV program na skutečné televizi potvrdil Marek v .13; ostatní praktická akceptace ještě probíhá.

## Stabilní řada 0.5.2 – dosavadní návod

V nabídce Stažené filmy a seriály / Offline zvol Exportovat do knihovny Kodi. HK vytvoří odkazy STRM a popisy NFO dostupných videí bez kopírování videí. [Postup přidání zdrojů](docs-dev/NAVOD-offline-052.md).

Po ručním exportu a přidání zdrojů můžeš v nabídce Offline zapnout automatické doplňování knihovny Kodi. Výchozí stav je vypnuto pro každý profil HK. HK po skenu ověří přítomnost všech očekávaných odkazů v knihovně Kodi. Pokud některý chybí, sken zopakuje i bez dalšího stažení. Interval mezi pokusy roste od 30 sekund do 30 minut.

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

Hlemist.kino (HK) je komunitní doplněk pro procházení filmů a seriálů. Na televizoru ho můžete nainstalovat přímo v Kodi bez počítače a USB disku.

[Instalační soubory](https://hlemistcz.github.io/Hlemist.kino/) · [Aktuální verze v katalogu Kodi](https://hlemistcz.github.io/Hlemist.kino/addons.xml) · [Nahlásit chybu](https://github.com/HlemistCz/Hlemist.kino/issues)

## Aktuální stav

- **Verze 0.5.2.27** · [Stáhnout ZIP](https://raw.githubusercontent.com/HlemistCz/Hlemist.kino/main/docs/plugin.video.hlemistkino-0.5.2.27.zip) · [Návod k přehrávání](./docs-dev/NAVOD-prehravani-049.md)
- Volba **Ano** u dalšího dílu otevře výběr zdroje. Když není žádný k dispozici, lze hledání zopakovat bez filtrů. QR hodnocení ČSFD zůstává pouze u filmů.
- Offline sledování vlastních nebo výslovně povolených video souborů: přímý odkaz nebo místní soubor, fronta na pozadí s pozastavením, pokračováním a zrušením, výběr zapisovatelného interního úložiště / USB, oddělené seznamy filmů a seriálů. Bez DRM, bez automatického stahování výsledků poskytovatelů. [Návod pro offline sledování](./docs-dev/NAVOD-offline-052.md) · [Audit externích doplňků](./docs-dev/AUDIT-externich-doplnku-052.md) · [Testovací protokol](./docs-dev/TEST-052.md). Stabilizační změny z 0.5.1 zachovány.
- [Přehled změn](./CHANGELOG.md) · [Audit všech verzí a regresí](./docs-dev/AUDIT-2026-12-26.md) · [Plán vývoje](./ROADMAP.md) · [Podrobný návod k profilům a dětskému kinu](./docs-dev/NAVOD-rodinne-profily.md)

Aktualizaci získáte přes repozitář Hlemist.kino v Kodi. Dětské kino a přeskočení intra zůstávají v beta režimu. Pro OpenSubtitles podle potřeby zadejte vlastní API klíč.

## Instalace přímo v Kodi

### 1. Přidejte zdroj

1. Na úvodní obrazovce Kodi otevřete **Nastavení** (ozubené kolečko) → **Správce souborů → Přidat zdroj**.
2. Vyberte **Žádný** a zadejte adresu včetně velkého **H** a posledního lomítka.

   ```text
   https://hlemistcz.github.io/Hlemist.kino/
   ```

3. Potvrďte **OK**. Jako název zdroje zadejte **Hlemist.kino** a znovu potvrďte **OK**.

### 2. Nainstalujte repozitář

1. V **Nastavení → Systém → Doplňky** povolte **Neznámé zdroje**, pokud jsou vypnuté. Instalujte pouze doplňky ze zdrojů, kterým důvěřujete.
2. Vraťte se do **Nastavení → Doplňky → Instalovat ze souboru ZIP**.
3. Otevřete zdroj **Hlemist.kino**. Vyberte soubor, jehož název začíná na **`repository.hlemistkino-`** a končí na **`.zip`**. Číslo mezi nimi označuje verzi repozitáře.
4. Počkejte na oznámení o instalaci **Hlemist.kino Repository**. Pokud jste kvůli instalaci povolili neznámé zdroje, můžete je opět vypnout.

### 3. Nainstalujte Hlemist.kino

1. Otevřete **Nastavení → Doplňky → Instalovat z repozitáře**.
2. Vyberte **Hlemist.kino Repository → Video doplňky → Hlemist.kino → Instalovat**.
3. Potvrďte případnou instalaci závislostí a počkejte na oznámení o dokončení.
4. Na úvodní obrazovce otevřete **Doplňky → Video doplňky → Hlemist.kino**.

## Alternativa pro ruční stažení ZIPu

Pro samotný doplněk použijte odkaz **Stáhnout ZIP** v horní části této stránky. Pro automatické aktualizace nainstalujte také [repozitář](https://hlemistcz.github.io/Hlemist.kino/). Stažený soubor **nerozbalujte**. V Kodi podle potřeby povolte **Neznámé zdroje** a otevřete **Nastavení → Doplňky → Instalovat ze souboru ZIP**. Přejděte do složky se staženým souborem.

| Začátek názvu ZIPu | Co se nainstaluje | Další krok |
| --- | --- | --- |
| `repository.hlemistkino-` | Repozitář pro instalaci a aktualizace | Pokračujte krokem 3 výše. |
| `plugin.video.hlemistkino-` | Samotný video doplněk | Přejděte k prvnímu spuštění. Pro automatické aktualizace přidejte i repozitář. |

## První spuštění a nastavení účtů

1. Otevřete **Nastavení → Doplňky → Moje doplňky → Video doplňky → Hlemist.kino → Nastavit**.
2. Povolte zdroje, které používáte. U **Webshare** a **FastShare** vyplňte přihlašovací údaje ke své službě, pokud je vyžaduje. **HellSpy** zapněte podle potřeby. Ostatní zdroje můžete vypnout.
3. Uložte nastavení tlačítkem **OK**. Vraťte se na úvodní obrazovku a otevřete **Doplňky → Video doplňky → Hlemist.kino**.
4. Vyberte **Filmy** nebo **Seriály**, otevřete titul a u seriálu zvolte řadu a epizodu. Vyberte zdroj, ke kterému máte oprávněný přístup.

Hlemist.kino neposkytuje účty ani videosoubory. Dostupnost přehrávání závisí na zvolené službě a vašem účtu.

## Rodinné profily a dětské kino (od 0.4.8.4; dětský režim beta)

V hlavním menu otevřete **Profil: Hlavní**, případně Nastavení a diagnostika → Rodinné profily. Správa je i v nastavení doplňku a v průvodci. Každý profil má vlastní historii, rozkoukané pořady, zhlédnuté, Můj seznam a doporučení. Účty a technické nastavení jsou společné. Lze přejmenovat profil, archivovat jej bez smazání dat a obnovit jej.

Dětský profil zobrazuje pouze konkrétní soubory WebShare nebo HellSpy, které rodič osobně zkontroloval a schválil. Návrat do dospělého profilu vyžaduje šestimístný PIN. Při pěti chybných pokusech se přístup na pět minut uzamkne. FastShare ani automatické věkové hodnocení zatím nejsou v dětském režimu podporovány. Jde o omezení uvnitř HK, nikoli ochranu celého Kodi.

[Jak založit profil, schválit soubor, změnit PIN a řešit problémy](./docs-dev/NAVOD-rodinne-profily.md).

## 🔄 Aktualizace a 180denní platnost verze

Při instalaci **přes repozitář** může Kodi nabízet nové veřejně vydané verze automaticky podle svého nastavení aktualizací. Aktualizace můžete zkontrolovat v nabídce **Doplňky → Moje doplňky → Video doplňky → Hlemist.kino → Verze / Aktualizovat**.

Projekt používá pravidlo **180 dní od data vydání dané verze**, nikoliv od okamžiku instalace. Přeinstalace stejné verze dobu neprodlouží. Nová vydaná verze nastaví nové období. Pravidlo nevyžaduje registraci ani serverovou autorizaci. **Samotné upozornění na uplynutí platnosti neznamená automaticky blokaci přehrávání.**

Dialog po aktualizaci obsahuje QR kód Ko-fi. Příspěvek na vývoj je vždy dobrovolný.

## Pozastavení provozu

Správce může v souboru [docs/hlemist-status.json](./docs/hlemist-status.json) změnit hodnotu `paused` na `true`. Po zveřejnění změny se při otevření podporované verze doplňku zobrazí oznámení o pozastavení. Pro obnovení nastavte `false`. Starší verze přepínač nepodporují. Při nedostupnosti serveru doplněk pokračuje v provozu. Probíhající přehrávání se tímto přepínačem neukončuje.

## 🛠️ Když něco nefunguje

- **Zdroj je prázdný** – ověřte přesný zápis adresy v kroku 1. Pokud se seznam v Kodi stále nezobrazuje, použijte ruční stažení ZIPu.
- **Vidím jen repozitář** – dokončete krok 3. Video doplněk se instaluje samostatně.
- **Nevidím novou verzi:** zkontrolujte, že máte nainstalovaný repozitář Hlemist.kino, obnovte informace o repozitáři a ověřte číslo verze v [addons.xml](https://hlemistcz.github.io/Hlemist.kino/addons.xml).
- **Nefunguje přehrávání:** ověřte internet, dostupnost externí služby a své přihlášení či oprávnění. Zkuste jiný dostupný zdroj.
- **Nejsou výsledky vyhledávání:** zkuste jiný název titulu a zkontrolujte připojení.
- **Doplněk hlásí chybu:** uveďte verzi Kodi, verzi HK, popis postupu a ideálně anonymizovaný výpis `kodi.log`. Nikdy nezveřejňujte hesla, tokeny ani osobní údaje.

Chybu nebo návrh na zlepšení můžete zapsat do [GitHub Issues](https://github.com/HlemistCz/Hlemist.kino/issues).

## ☕ Podpořte vývoj

Hlemist.kino vzniká ve volném čase. Pokud vám pomáhá, můžete vývoj dobrovolně podpořit na **[Ko-fi – Hlemist](https://ko-fi.com/hlemist)**.

**Příspěvek není podmínkou instalace, používání ani aktualizací.** Děkujeme také za hlášení chyb a zpětnou vazbu.

## ℹ️ Informace pro vývojáře

| Položka | Hodnota |
|---|---|
| Veřejný doplněk | `plugin.video.hlemistkino` |
| Repozitář Kodi | `repository.hlemistkino` |
| Veřejný katalog | [addons.xml](https://hlemistcz.github.io/Hlemist.kino/addons.xml) |
| Instalační soubory | [GitHub Pages](https://hlemistcz.github.io/Hlemist.kino/) |
| Automatické sestavení | [Build HK Kodi repository](./.github/workflows/build-hk.yml) |
| Schválený grafický návrh | [HK_GRAFIKA_SCHVALENO.md](./HK_GRAFIKA_SCHVALENO.md) |

Nové verze se publikují až po úspěšném sestavení a aktualizaci katalogu v `docs/`. Workflow umí sestavit balíček také ze zdrojů v `source/plugin.video.hlemistkino/`, jakmile jsou do repozitáře přidány. **Připravený lokální ZIP není automaticky veřejným vydáním.**

### Právní upozornění

Doplněk nehostuje ani neposkytuje videosoubory. Používejte pouze obsah, ke kterému máte příslušná práva. Externí služby mají vlastní podmínky používání.
