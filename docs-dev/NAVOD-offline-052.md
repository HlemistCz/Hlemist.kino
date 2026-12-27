# Offline sledování v Hlemist.kino 0.5.2

**Používejte jen vlastní soubory nebo obsah, k jehož kopírování a offline sledování máte skutečné oprávnění.** Předplatné či přístup ke streamu sám o sobě takové oprávnění nezaručuje.

## První stažení

1. Otevřete `Hlemist.kino → Stažené filmy a seriály / Offline`.
2. V menu **Vybrat úložiště (interní / USB)** zvolte výchozí interní složku HK nebo připojenou a zapisovatelnou místní složku. Volné místo lze zkontrolovat položkou **Aktuální úložiště a volné místo**.
3. Zvolte **Zkopírovat vlastní video ze souboru** nebo **Stáhnout oprávněné video z přímého odkazu**. Druhá volba vyžaduje odkaz na konkrétní video soubor přes HTTP(S), se známou velikostí a bez přihlašovacích údajů, podpisu v URL, DRM, playlistu nebo extrakce streamu.
4. Výslovně potvrďte oprávnění ke kopii. Vyberte film / epizodu seriálu, doplňte název a případně název seriálu, řadu a epizodu.
5. Sledujte procenta a přenesená data. Dialog umožňuje **Zrušit**. Během stahování se do knihovny nepřidává nehotové video.
6. Hotové video najdete ve **Stažené filmy** nebo **Stažené seriály → název → řada**. Po odpojení internetu ho spustíte ze stejné nabídky. Smazání uložené kopie potvrďte pouze v kontextovém menu příslušné položky.

## USB a ochrana souborů

- USB musí být připojené, pro Kodi i Python skutečně zapisovatelné a musí umět nahlásit volné místo. Pokud Android přístup nepovolí, vyberte jinou místní složku. Síťové virtuální cesty a Android SAF/content URI nejsou podporovány. FAT32 navíc omezuje velikost jednotlivého souboru; pro velká videa potřebujete kompatibilní formát.
- Výběr nového úložiště nepřesouvá původní videa. Při odpojení USB zůstane záznam nedostupný do opětovného připojení odpovídajícího úložiště.
- Po násilném ukončení Kodi může zůstat pracovní soubor mimo knihovnu. Nikdy se nepovažuje za hotovou kopii; při známém přerušeném přenosu se odstraní.
- Offline seznam patří konkrétnímu běžnému profilu. Dětský profil nemá přístup. Offline soubory ani index nejsou součástí standardní zálohy HK profilů; uchovávejte je soukromě; kopie indexu sama o sobě nezaručuje přenos knihovny na jiné zařízení nebo disk. Původní soubor se při odstranění uložené kopie nemaže.
- Stahování je v popředí, bez plánování na pozadí nebo automatického procházení poskytovatelů. Nepodporuje stahování DRM, streamovacích manifestů, účtů a podepsaných URL; nedochází k automatickému zpřístupnění obsahu z cizích doplňků.

## Ověření na Android TV po vydání

1. Na funkční 0.5.1 ponechte autoaktualizace zapnuté, Kodi úplně ukončete a znovu spusťte. Nechte minutu až několik minut v klidu bez přehrávání; ověřte, zda se skutečně nainstalovala 0.5.2 bez ručního zásahu.
2. Vyzkoušejte malé vlastní video (například vlastní záznam bez hudby) v interním úložišti. Odpojte Wi-Fi a přehrajte video ze Stažených. Restartujte Kodi a zopakujte.
3. Připojte USB, zvolte složku, přerušte zkušební přenos a ověřte, že se neobjevil v seznamu. Poté zopakujte dokončený přenos, odpojení a připojení USB.
4. Ověřte původní vyhledávání, TOP 30, oblíbené, pokračování, intro, další epizodu Ano/Ne a hodnocení ČSFD na oprávněném testovacím obsahu.

Skutečné Android TV a USB se musí ověřit na zařízení. Offline testy na počítači a kontrola živého repozitáře nenahrazují instalaci na televizoru.
