# Hlemist.kino SPORT 0.4.5.5 — testovací větev

Uživatelsky ověřeno 19. 12. 2026: SPORT → UFC / OKTAGON → číslo turnaje → výsledky → přehrávání.

- Přehled číslovaných turnajů bez nutnosti zadat název.
- Filtr výsledků: musí odpovídat organizace i číslo (např. OKTAGON 80).
- Stávající filmové/seriálové nabídky zůstávají beze změny.
- Číselné rozsahy jsou navigační pomůcka, ne ověřený kalendář turnajů.
- Dostupnost videa není zaručena.

**Pozor:** Tato větev je určená pro vývoj a testování. Veřejná stabilní verze 0.4.5.1 na `main` se nemění. Testovací ZIP 0.4.5.5 byl vytvořen a uživatelsky vyzkoušen mimo GitHub; samotný binární ZIP zde zatím není publikován.

Soubor `sport_patch.py` obsahuje zdrojovou úpravu pro použití nad kompatibilním instalačním ZIPem. Spuštění:

```bash
python sport_patch.py plugin.video.hlemistkino-0.4.5.1.zip plugin.video.hlemistkino-0.4.5.5.zip
```

Ověřit výsledný balíček v Kodi před zveřejněním do repozitáře aktualizací.
