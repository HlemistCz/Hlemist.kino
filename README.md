# Hlemist.kino (HK)

Veřejný Kodi doplněk, oddělený od soukromého projektu HC – Hlemist Cinema.

- **ID doplňku:** `plugin.video.hlemistkino`
- **ID repozitáře:** `repository.hlemistkino`
- **Distribuce:** [GitHub Pages](https://hlemistcz.github.io/Hlemist.kino/addons.xml)
- **Schválená grafická aktualizace:** [HK_GRAFIKA_SCHVALENO.md](./HK_GRAFIKA_SCHVALENO.md)

## ☕ Podpořte vývoj Hlemist.kino

Hlemist.kino vzniká ve volném čase. Pokud vám doplněk pomáhá a chcete podpořit jeho další vývoj, můžete přispět na **[Ko-fi – ko-fi.com/hlemist](https://ko-fi.com/hlemist)**.

**Podpora je zcela dobrovolná** a není podmínkou používání doplňku. Děkujeme za každou podporu i zpětnou vazbu.

## Stav aktualizací

Kodi získává veřejné verze z `docs/addons.xml`. Značka grafického návrhu a připravený instalační balíček nejsou totéž co publikovaná aktualizace. Balíček `plugin.video.hlemistkino-0.4.4.47.zip` je po schválení určen do složky `packages/` a veřejnou verzí se stane až po úspěšném běhu GitHub Actions.

## Publikace verze HK

1. Nahraj nový schválený ZIP do [packages](./packages/) beze změny názvu.
2. GitHub Actions [Build HK Kodi repository](./.github/workflows/build-hk.yml) vytvoří katalog a instalační soubory v `docs/`.
3. Ověř v [addons.xml](https://hlemistcz.github.io/Hlemist.kino/addons.xml) nové číslo verze, potom instalaci přímo v Kodi.

## Grafika a právní zásady

Originální logo HK vlevo, **tři samostatné obrázky** MENU 1 / MENU 2 / Sekce pro filmy nahoře, tmavomodré pozadí bez vložené celé informační stránky. Na MENU 1 a MENU 2 se malé logo HK nesmí opakovat. Popis obsahuje dobrovolnou podporu [Ko-fi](https://ko-fi.com/hlemist).

Doplněk sám neposkytuje videosoubory. Používejte pouze obsah, ke kterému máte oprávnění. HC zůstává oddělené a nedotčené.
