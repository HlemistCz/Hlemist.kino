# HK – schválená grafická aktualizace (0.4.4.47)

**Stav:** vizuální návrh schválen, instalační ZIP 0.4.4.47 připraven pro nahrání. Tento dokument **není důkaz**, že už je 0.4.4.47 publikovaná v repozitáři; vydání potvrdí až katalog `docs/addons.xml`.

## Závazná předloha

Poslední schválená grafika Hlemist.kino (tmavomodrá, tlumené modré zvýraznění, velké originální logo HK vlevo, bez malých log v MENU 1 a MENU 2). Zdrojový obrázek schválený v konverzaci projektu KODI dne 17. 12. 2026:

- Originální rozměr: **1672 × 941 px**.
- SHA-256 originálu: `644bd3c4fc1986bb3d4cab356719866a70607b2e3e337f141838c58054fa9262`.
- **MENU 1**: Filmy / Seriály / Divadlo / Oblíbené.
- **MENU 2**: Doporučené / Žebříčky / Pokračovat ve sledování / Vyhledávání.
- **Sekce pro filmy**: CZ/SK / Novinky / Top / Titulky.
- Hlavní grafické rozvržení, text i barevnost zachovat; neměnit logo HK.
- V popisu uvádět dobrovolnou podporu na **https://ko-fi.com/hlemist**.
- Bez dalšího marketingového obrázku vloženého do `fanart`: Kodi překrývá pozadí svým vlastním textem.

## Správná integrace do Kodi

Obrazovku s informacemi o doplňku a tlačítky vykresluje samotný skin Kodi. **Nezapisovat celý schválený plakát do screenshotů ani do fanartu.** `addon.xml` má uvádět právě tři **samostatné** screenshoty jednotlivých horních panelů:

1. `resources/media/branding/v04447/screenshot1.jpg` – MENU 1.
2. `resources/media/branding/v04447/screenshot2.jpg` – MENU 2.
3. `resources/media/branding/v04447/screenshot3.jpg` – Sekce pro filmy.

`icon.png` musí zůstat oficiálním původním logem Hlemist Kino. `fanart.jpg` musí být čisté tmavé pozadí, bez textů, log a QR kódů. Popis obsahuje Ko-fi. Žádné soubory HC, žádná změna názvu na HC.

## Distribuce

Schválený ZIP se jmenuje `plugin.video.hlemistkino-0.4.4.47.zip`. Nahrává se do `packages/`, potom GitHub Actions vytvoří veřejný `docs/addons.xml` a ZIP v `docs/plugin.video.hlemistkino/`. Před vydáním ověřit aktualizaci v Kodi a neoznačovat grafický mockup za reálný screenshot Kodi.

**HC = Hlemist Cinema (oddělený původní projekt). HK = Hlemist.kino (veřejný doplněk).**
