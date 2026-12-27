# Hlemist.kino 0.5.2 – protokol regresních a offline testů

Datum: 27. 12. 2026. Výchozí zdroj: veřejná 0.5.1 na `0679e8c676f62589cab98cc6ca215234c8c792b2`, jejíž funkčnost na Android TV potvrdil uživatel.

## Automatická regresní sada

| Sada | Počet | Výsledek |
|---|---:|---|
| Offline přenosy, úložiště, lokální HTTP, integrita, zrušení a bezpečnost souborů | 30 | OK |
| Kodi offline UI, routy, profily, rodičovská ochrana a lokální přehrávání (mocks) | 14 | OK |
| Stabilizace aktualizací/katalogů/dialogů 0.5.1 | 15 | OK |
| Navigace | 6 | OK |
| Záloha, hodnocení, koordinace dialogů | 19 | OK |
| Jazykové novinky | 9 | OK |
| Rodičovské kontroly | 12 | OK |
| Správa profilů | 11 | OK |
| Rozhraní profilů | 7 | OK |
| Profily | 11 | OK |
| Přeskočení intra | 27 | OK |
| Starší regresní scénáře | 18 | OK |
| Stabilizační regresní scénáře | 21 | OK |
| **Součet** | **200** | **200/200** |

Sady se spouštějí i z rozbaleného instalačního ZIPu. Všechny Python soubory a XML se parsují, balíček prochází kontrolou CRC a manifestu; nepřidává uživatelská data, offline soubory ani nová výchozí přihlašovací pole.

## Samostatný praktický E2E test na vývojovém počítači

- Vytvořen vlastní dvousekundový syntetický H.264 MP4 bez zvuku, bez chráněného obsahu.
- Převeden přímo z lokálního HTTP serveru do offline knihovny, shodné SHA-256 se zdrojem a platný video stream H.264 128 × 72 potvrzen pomocí ffprobe.
- Ověřeno uložení a opětovné načtení indexu, průběh, změna složky, zrušení přenosu a absence `.part` při řádném zrušení.
- Simulace odpojení/připojení USB přejmenováním cílové složky, nedostupný soubor se neotevřel, původní vlastní soubor zachován po odstranění kopie.

**Důležité:** Toto nejsou zkoušky na skutečné Android TV nebo skutečném USB. Nebylo testováno přihlášení k jednotlivým externím službám, chráněný obsah ani automatické povýšení na TV. Ověření přechodu 0.5.1 → 0.5.2 vyžaduje reálné zařízení (viz [návod](NAVOD-offline-052.md)). [Audit externích doplňků](AUDIT-externich-doplnku-052.md).

