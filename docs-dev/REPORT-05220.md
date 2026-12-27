# Hlemist.kino 0.5.2.20 · report pro Marka a Wilsona

27. 12. 2026 · etapa 1 · testovací balíček. Veřejný katalog zůstává na 0.5.2.19.

**Marek** – [stažení artefaktu GitHub Actions](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52164082565/artifacts/17997936081) vyžaduje přihlášení na GitHub. Po rozbalení vnějšího archivu je uvnitř samostatný ZIP pro Kodi a SHA256.txt. Platnost artefaktu je nastavena na 30 dní. [Instalace, přejímka a návrat](STABILIZACE-05220.md).

**Wilson** – [automatizace](https://github.com/HlemistCz/Hlemist.kino/commit/5c50762c092c395ac67174f80c5f29e79cfced3b) · [opravy](https://github.com/HlemistCz/Hlemist.kino/commit/70d0fdb5e9d846781d1ba5e772a95e4ab6f3864a) · [výchozí běh](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52163659765) · [ověření oprav](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52164082565).

| ID | Priorita a postup | Kritérium | Skutečný výsledek | Stav |
|---|---|---|---|---|
| A01 | P0 Spustit výchozí sady nad rozbalenou .19 | Všechny aktuální kontroly bez chyby | 369/369 lokálně i v Actions | PASS |
| A02 | P0 Ověřit manifest a ZIP testovací větve, spustit všechny aktuální sady | .20, shoda s obsahem zdrojů, všechny sady projdou | 378/378 v 19 sadách lokálně i v Actions | PASS |
| A03 | P0 Porovnat ID neúspěšných historických testů | Žádné nové selhání | Stejných 28 z 83, [rozpis](HISTORIE-05220.md) | PASS |
| A04 | P0 Stáhnout veřejný katalog a checksum.txt, porovnat SHA-256 a ZIP s repozitářem | .19, platný archiv, každý soubor odpovídá zdrojům | 191 položek, shoda | PASS |
| A05 | P0 Stáhnout návratové ZIPy .18 a .19, ověřit integritu, manifest a shodu s GitHubem | Oba ZIPy dostupné a čitelné | Oba ověřeny, instalace na zařízení zbývá | PASS |
| A06 | P0 Otevřít katalog pro .20 | Ověřit až po schválení vydání | Produkční katalog se nezměnil | NEPROVEDENO |

Výsledek A03 vyjadřuje srovnání. Samostatný historický běh stále končí chybou a je v GitHub Actions veden jako diagnostický. CSV current.csv a historical.csv i samostatné protokoly jsou v artefaktu. Fyzické testy TV01–TV10 jsou 0/10. Výkon živých služeb a kvalitu výsledků na celém uživatelském vzorku nelze ze syntetických dat potvrdit. SQLite nebyla zahájena.

## Text pro Discord

🐌 **Hlemist.kino 0.5.2.20 – připraveno k testování**

Upravili jsme jazykové novinky, rozpoznávání názvů filmů a chování při výpadcích. HK umí zobrazit načtený TV program i při chybě zápisu. Prázdný odkaz už nemá přepsat pozici přehrávání.

✅ 378 automatizovaných testů prošlo. Veřejná verze zatím zůstává 0.5.2.19.

Hledáme praktická ověření na Android TV, zejména CZ/SK dabing, další díl a offline knihovnu na USB. Pokud narazíte na chybu, napište verzi Kodi, zařízení, název titulu, případně řadu a díl, postup a výsledek. Neposílejte hesla ani soukromé odkazy.

[Postup testování](https://github.com/HlemistCz/Hlemist.kino/blob/stabilize/0.5.2.20/docs-dev/STABILIZACE-05220.md) · [Výsledky](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52164082565)
