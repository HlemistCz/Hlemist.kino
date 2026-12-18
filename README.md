# 🎬 Hlemist.kino

**Hlemist.kino (HK)** je komunitní video doplněk pro mediální centrum **Kodi**. Pomáhá procházet katalog filmů a seriálů a pracovat s dostupnými zdroji přehrávání. Je určen pro uživatele, kteří mají oprávnění k přehrávanému obsahu.

> **Aktuálně veřejně dostupná verze: 0.4.4.50.** Verze 0.4.4.51 a 0.4.4.52 jsou připravované, ale zatím nejsou vydané v repozitáři. Číslo veřejné verze lze ověřit v [katalogu aktualizací](https://hlemistcz.github.io/Hlemist.kino/addons.xml).

## 📥 Instalace do Kodi – jednoduše

1. Stáhněte si [**instalační ZIP repozitáře Hlemist.kino**](https://hlemistcz.github.io/Hlemist.kino/repository.hlemistkino-0.1.1.zip). **ZIP nerozbalujte.**
2. V Kodi otevřete **Nastavení → Doplňky → Instalovat ze souboru ZIP**.
3. Vyberte stažený soubor `repository.hlemistkino-0.1.1.zip` a vyčkejte na oznámení o instalaci repozitáře.
4. Přejděte na **Instalovat z repozitáře → Hlemist.kino Repository → Video doplňky → Hlemist.kino → Instalovat**.
5. Doplňek najdete v **Doplňky → Video doplňky → Hlemist.kino**.

Pokud Kodi instalaci ZIPu odmítá, může být nutné v **Nastavení → Systém → Doplňky** povolit **Neznámé zdroje**. Povolujte je jen pro zdroje, kterým důvěřujete.

**Alternativa:** [Přímé stažení aktuálně publikovaného doplňku 0.4.4.50](https://hlemistcz.github.io/Hlemist.kino/plugin.video.hlemistkino-0.4.4.50.zip). Pro budoucí aktualizace doporučujeme instalaci **přes repozitář**.

## ▶️ První spuštění a používání

1. Otevřete **Hlemist.kino** v nabídce video doplňků.
2. Vyberte **Filmy** nebo **Seriály** a procházejte nabídku, případně použijte vyhledávání.
3. Otevřete detail titulu. U seriálu vyberte řadu a epizodu.
4. Pokud doplněk nabídne zdroje přehrávání, vyberte zdroj, ke kterému máte legální přístup.
5. Dostupnost výsledků a přehrávání závisí na externích službách a vašem oprávnění k obsahu.

Pro funkce napojené na externí služby může být potřeba jejich vlastní účet nebo nastavení. **Hlemist.kino neposkytuje účet k těmto službám ani žádné videosoubory.**

## 🔄 Aktualizace a 180denní platnost verze

Při instalaci **přes repozitář** může Kodi nabízet nové veřejně vydané verze automaticky podle svého nastavení aktualizací. Ruční kontrola: **Doplňky → Moje doplňky → Video doplňky → Hlemist.kino → Verze / Aktualizovat**.

Projekt používá pravidlo **180 dní od data vydání dané verze**, nikoliv od okamžiku instalace. Přeinstalace stejné verze dobu neprodlouží. Nová vydaná verze nastaví nové období. Pravidlo nevyžaduje registraci ani serverovou autorizaci. **Samotné upozornění na uplynutí platnosti neznamená automaticky blokaci přehrávání.**

Dialog po aktualizaci s QR kódem Ko-fi je **připraven pro 0.4.4.52**, ale **není součástí aktuálně zveřejněné 0.4.4.50**. Příspěvek na vývoj bude vždy dobrovolný.

## 🛠️ Když něco nefunguje

- **Nevidím novou verzi:** zkontrolujte, že máte nainstalovaný repozitář Hlemist.kino, obnovte informace o repozitáři a ověřte číslo verze v [addons.xml](https://hlemistcz.github.io/Hlemist.kino/addons.xml).
- **Nefunguje přehrávání:** ověřte internet, dostupnost externí služby a své přihlášení či oprávnění; zkuste jiný dostupný zdroj.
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

**Hlemist.kino (HK) je veřejný projekt. Hlemist Cinema (HC) je samostatný soukromý projekt; jeho zdroje, data ani nastavení se do HK automaticky nepřenášejí.**

### Právní upozornění

Doplněk nehostuje ani neposkytuje videosoubory. Používejte pouze obsah, ke kterému máte příslušná práva. Externí služby mají vlastní podmínky používání.
