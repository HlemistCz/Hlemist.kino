# HK 0.6.2.8 – testovací balíček

Základ ab150d4b14567e3cb87a5bd4b5158ff03eba9a3e. Produkční katalog a automatické aktualizace zůstávají na .7.
SHA-256 balíčku vytvořeného přes tools/regression.py je 95a06d6a1e96768a4e02fdef678617568ff1c7dd71e474375ac2fa0c5292fab8.

Python 3.12.16, lokálně bez Kodi. Spusťte z úplného checkoutu včetně docs/plugin.video.hlemistkino se ZIPy 0.5.2.24 a 0.6.2.7.

- python -B tools/regression.py --out ../verified — 666/666
- python -B tools/regression.py --legacy --out ../verifiedold — 83/83
- Samostatně test_release_0626.py nad archivem a zdroji tagu v0.6.2.6 — 33/33. Tato sada ověřuje odstraněnou integraci a do výsledku .8 se nezapočítává.

Doplněny závislosti testů explore a menu_art, opraveny očekávané verze, informační platnost 60 dní a kontrola konkrétních akcí místo počtu. Přechod z .7 je simulovaný nad uloženou cestou žánru a profilem. Reálný návrat profilu po instalaci není ověřen.

## Před vydáním
Na Windows a Android TV ověřte otevření TV programu, Filmové stanice, HBO, přechod na jiný den, výběr ČSFD a opakování po výpadku. Ověřte načtení skutečného kalendáře při zapnutých novinkách na pozadí. Při změně formátu stránky zůstane poslední uložený seznam nebo číslo 100. Plánované termíny nepotvrzují konání. U OKTAGON 78 porovnejte agregované počty před a po vypnutí filtrů, bez přihlašovacích údajů. Ověřte přehrávání a návrat se zálohou profilu. Původní hlášení z konkrétních zařízení zůstávají otevřená.
