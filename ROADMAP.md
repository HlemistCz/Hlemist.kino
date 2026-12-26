# Hlemist.kino – plán vývoje

Schválené pořadí k 26. 12. 2026. Termíny vydání nejsou zatím stanoveny. Každá verze nejprve projde testem, až poté aktualizací veřejného repozitáře Kodi.

| Verze | Cíl |
|---|---|
| 0.4.7 | Jazykové novinky CZ/SK, stabilita titulků, rychlost a opravy |
| 0.4.8 | Rodinné profily a dětský režim |
| 0.4.9 | Přeskočení intra, další epizoda, pokračování |
| 0.5.0 | Synchronizace se SIMKL (volitelná) |
| 0.6.0 | Ovládání a vyhledávání z mobilu |
| 0.7.0 | Kalendář, kolekce a trailery |
| 1.0.0 | Stabilní vydání, kompletní audit a dokumentace |

## 0.4.7
- [ ] Rozlišit skutečně ověřené jazykové stopy a odhady.
- [ ] Zamezit zablokování aktualizací jazykových novinek při výpadku jednoho zdroje.
- [ ] Ověřit přehrávání, titulky, časové limity a odezvu na Android TV i telefonu.
- [ ] Ověřit čistou instalaci a automatickou aktualizaci ze stávající veřejné verze.
- [ ] Audit citlivých údajů: do veřejného ZIP nesmí přijít uživatelská data, tokeny, hesla ani privátní API klíče.
- [ ] Experimentální integrace kra.sk zůstává oddělená do ověření dokumentovaného a povoleného přístupu.

## 0.4.8
- [ ] Výběr a přepínání profilů (lokálně v Kodi).
- [ ] Oddělit historii, rozkoukané tituly, zhlédnuté, oblíbené, doporučení a osobní hodnocení.
- [ ] Zachovat existující data v hlavním profilu, bezpečná migrace se zálohou.
- [ ] Zapisovat průběh přehrávání vždy do profilu, který přehrávání spustil.
- [ ] Dětský profil: hranice věku, neznámé nebo nevhodné tituly skrýt; filtrovat i výsledky hledání a přímé cesty.
- [ ] Rodičovské nastavení a odchod z dětského profilu chránit PINem. PIN neukládat v prostém textu.
- [ ] Účty poskytovatelů spravuje dospělý; přístupové údaje nepatří do profilů ani do veřejného repozitáře.
- [ ] Ověřit, že údaje z jiného profilu neprosakují do dětského profilu a že přímé otevření položky neobchází filtr. Ochrana platí uvnitř HK, nikoli pro celé Kodi.

## Pravidla vydávání
- Přípravné sestavení nesmí automaticky měnit veřejný katalog Kodi.
- Ověřit integritu ZIP, metadata, syntaxi Pythonu a XML, regresní testy a reálné chování ve dvou zařízeních.
- Vydání musí mít jednoznačné číslo verze a poznámky ke změnám.
- Externí služby a obsah používat výhradně v souladu s oprávněními a jejich podmínkami.
