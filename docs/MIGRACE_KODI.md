# Přechod Hlemist Cinema → Hlemist.kino

## Cíl
Nový veřejný projekt a značka **Hlemist.kino**, bez ztráty instalací a nastavení stávajících uživatelů.

## Ověřený stav (16. 12. 2026)
- Stávající online instalační zdroj: `https://hlemistcz.github.io/HlemistCinema/`.
- Na Android TV se úspěšně nainstaloval a spustil doplněk `plugin.video.hlemistcinema` ve verzi `0.4.4.34`.
- Nový repozitář `HlemistCz/Hlemist.kino` je založen; není zatím zdrojem aktualizací.
- Novější testovací sestava `0.4.4.40` není ověřená jako publikovaná v aktivním online repozitáři.

## Technická pravidla
1. Neměnit ID `plugin.video.hlemistcinema` ani `repository.hlemistcinema` bez samostatného migračního plánu.
2. Změnit lze uživatelsky zobrazovaný název na **Hlemist.kino**.
3. Nový katalog Kodi musí odkazovat na skutečně dostupné ZIP soubory a mít platný `addons.xml` a `addons.xml.md5`.
4. Nezveřejňovat hesla, tokeny ani soukromé údaje v balíčcích.
5. Původní repozitář neodstavovat, dokud není migrace otestovaná.

## Kontrolní seznam
- [x] Založen nový veřejný GitHub repozitář.
- [x] Ověřen zápis přes GitHub integraci.
- [ ] Přenést a prověřit zdrojový kód.
- [ ] Ověřit manifest a integritu novějšího testovacího ZIP.
- [ ] Nastavit automatický build a publikování Kodi katalogu.
- [ ] Zapnout GitHub Pages v novém repozitáři.
- [ ] Ověřit dostupnost instalačního ZIP a katalogu přes HTTPS.
- [ ] Otestovat instalaci a aktualizaci na Android TV.
- [ ] Otestovat vyhledávání, přehrávání, obnovení sledování a seriály.
- [ ] Až potom připravit veřejnou verzi 1.0.0.
