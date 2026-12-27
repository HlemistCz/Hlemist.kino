# Offline sledování v Hlemist.kino 0.5.2.19

Fronta upozorní, pokud server neposkytne údaje potřebné k bezpečné obnově. Po přerušení pak HK začne od začátku. Po pěti pokusech bez obnovitelného pokroku se úloha zastaví.

**Používejte jen vlastní soubory nebo obsah, k jehož kopírování a offline sledování máte skutečné oprávnění.** Předplatné či přístup ke streamu sám o sobě takové oprávnění nezaručuje.

## Ruční export do Kodi

V nabídce Stažené filmy a seriály / Offline zvol Exportovat do knihovny Kodi. HK vytvoří odkazy STRM a popisy NFO dostupných videí bez kopírování videí.

Ve Videa → Soubory → Přidat videa vlož postupně obě cesty z dialogu. Hlavní profil HK používá special://profile/HK-main/Filmy/ a special://profile/HK-main/Serialy/. Nastav obsah Filmy, respektive Seriály, a použij pouze místní informace. Filmy nejsou v samostatných složkách. Po dalším exportu aktualizuj knihovnu Kodi. Již načtené popisy může být potřeba obnovit ručně.

Po ručním exportu a přidání zdrojů můžeš v nabídce Offline zapnout automatické doplňování knihovny Kodi. Výchozí stav je vypnuto pro každý profil HK. HK po skenu ověří přítomnost všech očekávaných odkazů v knihovně Kodi. Pokud některý chybí, sken zopakuje i bez dalšího stažení. Interval mezi pokusy roste od 30 sekund do 30 minut. Po dokončení fronty a mimo přehrávání HK doplní odkazy a požádá Kodi o načtení změněné složky. Použij přesné cesty z exportu jako samostatné zdroje, nikoli jejich nadřazenou složku. Vypnutí ponechá dosavadní položky. Nejde o synchronizaci mezi zařízeními. Pro změnu popisu použij ruční export a obnov informace v Kodi.

Názvy a popisy uvidí všichni uživatelé stejného profilu Kodi. Pro soukromé tituly použij oddělený profil Kodi. Přehrání vyžaduje původní aktivní profil HK a dostupné úložiště. Export je jednosměrný, nemaže staré odkazy ani nepropojuje zařízení. Neexportuje oblíbené položky ani výsledky online hledání.

## První stažení

1. Otevřete `Hlemist.kino → Stažené filmy a seriály / Offline`.
2. V menu **Vybrat úložiště (interní / USB)** zvolte výchozí interní složku HK nebo připojenou a zapisovatelnou místní složku. Volné místo lze zkontrolovat položkou **Aktuální úložiště a volné místo**.
3. Zvolte **Zkopírovat vlastní video ze souboru** nebo **Stáhnout oprávněné video z přímého odkazu**. Druhá volba vyžaduje odkaz na konkrétní video soubor přes HTTP(S), se známou velikostí a bez přihlašovacích údajů, parametrů, podpisu v URL, DRM, playlistu nebo extrakce streamu.
4. Výslovně potvrďte oprávnění ke kopii. Vyberte film / epizodu seriálu, doplňte název a případně název seriálu, řadu a epizodu.
5. Otevřete **Fronta stahování**. Přenos běží na pozadí, dokud je Kodi spuštěné. Při přehrávání videa se přenos odloží. Nedokončené video se ve stažených souborech nezobrazí.
6. Hotové video najdete ve **Stažené filmy** nebo **Stažené seriály → název → řada**. Po odpojení internetu ho spustíte ze stejné nabídky. Smazání uložené kopie potvrďte v kontextovém menu příslušné položky.

## Správa přenosů

Ve **Frontě stahování** vyberte položku. Podle stavu přenosu můžete zvolit **Pozastavit**, **Pokračovat**, **Opakovat** nebo **Zrušit přenos**. Pro aktuální stav zvolte **Obnovit přehled fronty**. Po restartu Kodi otevřete frontu znovu. Pokud zdroj nepodporuje pokračování, může být nutné začít od začátku.

## USB a ochrana souborů

- USB musí být připojené, pro Kodi i Python skutečně zapisovatelné a musí umět nahlásit volné místo. Pokud Android přístup nepovolí, vyberte jinou místní složku. Síťové virtuální cesty a Android SAF/content URI nejsou podporovány. FAT32 navíc omezuje velikost jednotlivého souboru; pro velká videa potřebujete kompatibilní formát.
- Výběr nového úložiště nepřesouvá původní videa. Při odpojení USB zůstane záznam nedostupný do opětovného připojení odpovídajícího úložiště.
- Po přerušení nejprve zkontrolujte frontu. Pracovní soubory nepřejmenovávejte ani nemažte ručně.
- Offline seznam patří konkrétnímu běžnému profilu. Dětský profil nemá přístup. Offline soubory ani index nejsou součástí standardní zálohy HK profilů; uchovávejte je soukromě; kopie indexu sama o sobě nezaručuje přenos knihovny na jiné zařízení nebo disk. Původní soubor se při odstranění uložené kopie nemaže.

## Kontrola na Android TV

Nejprve uložte krátké vlastní video. Po dokončení vypněte Wi-Fi a případné kabelové připojení. Restartujte Kodi a spusťte video z knihovny. Při zkoušce USB nechte disk připojený. Pokud se video nezobrazí, ověřte aktivní profil, dostupnost disku a stav fronty.

[Instalace](../README.md) · [Přehrávání](NAVOD-prehravani-049.md)
