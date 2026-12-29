# HK 0.6.1 – komunitní test A–Z

Vývojová větev vychází z Wilsonova pilotu a9f5cc0. Stabilní katalog se nemění.
Před instalací zálohujte profily a zvlášť videa. Testujte na kopii profilu Kodi.
V Kodi zvolte Nastavení → Doplňky → Instalovat ze souboru ZIP a po instalaci restartujte Kodi.

## Rozsah a soukromí

V sekci Filmy nebo Seriály otevřete A–Z · moje knihovna Kodi → Načíst.
Po potvrzení načte HK přes místní VideoLibrary.GetMovies nebo GetTVShows všechny
dostupné položky daného typu v aktivní knihovně Kodi. Používejte jen vlastní
nebo oprávněná metadata. Profil Kodi může obsahovat položky z více profilů HK.
Pro soukromé knihovny použijte oddělené profily Kodi. Dětský režim nemá přístup.
Index a rozpracované stránky jsou lokální nešifrovaná data v adresáři profilu HK.
Po dokončení znovu otevřete A–Z. Výběrem názvu spustíte běžné hledání HK,
které může poslat název nastaveným službám. Samotný import je místní.

TMDb a Cinemeta zůstávají v online hledání. Oprávnění pro plošné kopie
jejich katalogů ani pro kra.sk a sleduj.tv nebylo doloženo. Další adaptér
vyžaduje doložené podmínky, povolenou dobu uložení a úplný verzovaný zdroj.

## Kontrola na TV

1. Poznamenejte si počty oblíbených, historie a rozkoukaných. V obou sekcích
   spusťte import samostatně. Ověřte po restartu počet titulů a druhou stránku.
2. Vyzkoušejte Č pod C, Ž pod Z a čísla pod #. Kombinujte rok, žánr, jazyk a část názvu.
   U filmů se čtou jazyky zvukových stop. U obou typů lze použít štítky Kodi
   lang:cs, lang:sk a alias:Další název. Chybějící jazyk se neodhaduje.
3. Přerušte načítání přehráváním nebo příkazem Pozastavit. Znovu zvolte Načíst.
   HK znovu čte stránky pro kontrolu shody a využije připravené nezměněné dávky.
   Poslední zápis do indexu se při přerušení opakuje od začátku.
4. Během obnovy přepněte profil. Ověřte nedostupnost starého odkazu a původní historii.
   Prázdný zdroj ponechá starý snímek. Po odebrání všech titulů tak mohou zůstat staré názvy.
5. Ověřte Fantasy ve filmech a Sci-fi a fantasy v seriálech. Porovnejte s Novinkami.
   Při výpadku TMDb se kombinují dvě stránky Cinemety. Deduplikace platí pro danou stránku.
6. Vraťte se instalací původního ZIPu bez odinstalace a porovnejte seznamy.
   Na Discord pošlete model, verze, průběh a časy. Nepřikládejte zálohy ani přihlašovací údaje.

## Omezení pilotu

Snímek do 100 000 položek. Odhad volného místa je rezerva, nikoli záruka.
Při importu neupravujte knihovnu. Změnu počtu a duplicity HK odmítne,
ale API neposkytuje transakční pohled přes více stránek. Po změně dat obnovte znovu.
První pozorování platí pro nepřetržitě přítomné tituly. Po vyřazení a návratu
se počítá znovu. Výkon, RunScript a viditelnost dialogů na Android TV ověří komunita.
