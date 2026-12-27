# Ověření HK 0.5.2.21 · etapa 1

Datum 27. 12. 2026. Testovací větev nevydává balíček do katalogu Kodi. P0 znamená překážku vydání, P1 kontrolu nutnou před uzavřením stabilizace. Změny ověřujeme na vlastních nebo oprávněně dostupných videích. Výsledky z emulace nejsou zkouška přehrávače na TV.

## Audit a automatické testy

- [#1](https://github.com/HlemistCz/Hlemist.kino/issues/1) – Kód doplňku je již verzovaný. Navigace má testy první, prostřední, poslední a chybné stránky. Sken novinek dříve vyžadoval přesný zápis SxxExx a ignoroval údaj o dabingu při ověření samotných titulků. Nová sada ověřuje obě opravy. Potvrzení s účtem zbývá.
- [#2](https://github.com/HlemistCz/Hlemist.kino/issues/2) – Produkční workflow spouštělo 13 aktuálních sad. Samostatná kontrola na větvi zahrnuje i knihovnu, službu, frontu, pomalý přenos a další epizodu. Při vypnutých službách je v novinkách cesta k nastavení. Chybí fyzické ověření aktualizace a návratu.
- Hlášení komunity – kontrolní názvy Matrix, Přátelé, Naruto, The Office, Columbo, Solo Leveling, Lajna a Specialisté ověřujeme proti syntetickým datům. Původních 424 souborů není k dispozici. Z testů nelze odvodit procento úspěchu ve skutečném katalogu.
- [Výchozí běh](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52163659765) a [běh po opravách](https://github.com/HlemistCz/Hlemist.kino/actions/runs/52171108568). Artefakt HK-test-and-results obsahuje protokoly, CSV výsledky, instalační ZIP a SHA256.txt. Záznamy obsahují ID, testovací soubor, očekávání, výsledek a stav. Podrobný postup každého automatického testu je jeho funkce v tests/. Lokálně z kořene projektu spusťte python tools/regression.py a odděleně python tools/regression.py --legacy. Testy běží nad rozbaleným ZIPem.
- Historie má vlastní návratový kód. V obou lokálních bězích selhala stejná ID. Rozpad podle souborů je v [seznamu rozdílů](HISTORIE-05220.md). Nezapočítávat je mezi aktuální testy ani je vydávat za opravené.

## Instalace a návrat

1. Na samostatném testovacím profilu Kodi zaznamenejte verzi Kodi, zařízení, volné místo, verzi HK a zdroje bez přihlašovacích údajů. Před změnou zastavte přehrávání i stahování. V HK otevřete Rodinné profily → Správa profilů a PINu → Vytvořit soukromou zálohu profilů. Po úplném ukončení Kodi uložte samostatnou kopii celé složky userdata/addon_data/plugin.video.hlemistkino. Offline videa záloha profilů neobsahuje.
2. Přímo v Kodi otevřete Nastavení → Správce souborů → Přidat zdroj. Zadejte https://hlemistcz.github.io/Hlemist.kino/test/ a název HK test. V Nastavení → Doplňky → Instalovat ze souboru ZIP → HK test vyberte plugin.video.hlemistkino-0.5.2.21.zip. Tento samostatný zdroj není automatická aktualizace. Původní doplněk předem neodinstalujte.

   Alternativně stáhněte artefakt z běhu po opravách. Rozbalte jen vnější archiv. Ověřte vnitřní instalační ZIP podle přiloženého SHA256.txt, například příkazem Get-FileHash ve Windows. Při neshodě zastavte test. V Kodi otevřete Nastavení → Doplňky → Instalovat ze souboru ZIP. Vyberte plugin.video.hlemistkino-0.5.2.21.zip. V informacích o doplňku ověřte číslo verze. Po testu obnovte původní volby zdrojů a aktualizací.
3. Pro návrat použijte [původní instalační ZIP 0.5.2.19](https://hlemistcz.github.io/Hlemist.kino/plugin.video.hlemistkino/plugin.video.hlemistkino-0.5.2.19.zip). SHA-256 je b79a0745e5fb13f08239e4da89d54d25f7bf5bf00ab8d77c2e53604ad3d0bb99. Instalujte přes stejnou nabídku. Pokud Kodi odmítne nižší verzi, použijte oddělenou testovací instalaci se zálohou původního profilu. Nemažte provozní data. Před případnou obnovou uchovejte také novější kopii dat. Složky obnovujte výhradně při vypnutém Kodi a pouze do odpovídajícího testovacího profilu.
4. Výsledek každého testu zapište spolu s verzí, časem a pozorováním. Při chybě přiložte reprodukovatelný postup a anonymizovaný výpis bez URL s tokeny, jmen účtů a PINů. Pokud chybí účet, hardware nebo testovací data, zachovejte NEPROVEDENO.

## Změny oproti .20

- [Zdroj změn](https://github.com/HlemistCz/Hlemist.kino/commit/d2e7ee0c16ad05f404e76d3f42bfe41d41c84478) · 386/386 aktuálních testů lokálně a na GitHubu, 55/83 historických. U historických simulací oblíbených a dokončení dílu bylo upraveno volání úložiště. Před touto úpravou skončilo neúspěšně 30 kontrol, po ní zůstávají stejná neúspěšná ID jako u .19 a .20. Historická selhání se nezapočítávají mezi úspěšné testy.
- Zápisy historie, posledních přehrání, oblíbených, pozic a dokončených titulů používají zámek pro každý soubor. Při poškození JSON se využije čitelná kopie .good. Původní poškozený obsah zůstane vedle souboru pod příponou .damaged-… . Tyto kopie obsahují soukromá data, neposílejte je na Discord. Záměrně smazaný soubor se neobnovuje. Bez použitelné kopie HK odmítne přepis. Záloha profilu před testem je nadále nutná.
- Automatický test čtyř procesů zachoval 80/80 jedinečných záznamů. Další testy pokrývají opožděné a souběžné zápisy, poškození, plné úložiště a shodu filmů bez roku. Nejde o záruku odolnosti při každém výpadku napájení.

## Přejímací testy na zařízení

| ID | Priorita | Postup | Očekáváno | Skutečnost | Stav |
|---|---|---|---|---|---|
| TV01 | P0 | Založit v .19 profily A a B. V A uložit oblíbený film a pozici po 2 minutách. Zálohovat, aktualizovat ZIPem a dvakrát restartovat. | .21 se otevře, A má stejnou historii a pozici, B ji nevidí. | Bez zařízení | NEPROVEDENO |
| TV02 | P0 | Vypnout zdroje, otevřít CZ a SK novinky. Poté přihlásit oprávněný účet a prověřit známý film i epizodu s CZ a SK stopou. Vyzkoušet filtr i volbu všech jazyků. | Při vypnutí cesta k nastavení. Ověřená stopa má přednost, pouhý odhad je viditelně odlišen. | Bez TV a účtu | NEPROVEDENO |
| TV03 | P0 | Z katalogu vybrat Matrix 1999, Lajna S02E03 a Solo Leveling S01E02. Projít další i poslední stránku. Odpojit síť na druhé stránce. | Žádná záměna pokračování nebo dílu, návrat do menu funguje, částečný výsledek se nevydává za úplný. | Bez TV a účtu | NEPROVEDENO |
| TV04 | P0 | U řady nastavit intro 00:25–01:15. Vyzkoušet přeskočení i ignorování. Minutu před koncem vybrat Ano a podruhé Ne. Opakovat s výpadkem. | Přeskočení jen na pokyn, Ano otevře správný další díl, Ne ponechá přehrávání. Bez smyčky dialogu. | Bez TV | NEPROVEDENO |
| TV05 | P0 | Přehrát vlastní film běžně, poté s externím SRT. Přerušit připojení před obnovením zdroje. | Běžné přehrání nevyhledává titulky, SRT se zobrazí. Chybný odkaz nepřepíše pozici. | Bez TV | NEPROVEDENO |
| TV06 | P1 | Otevřít HBO dnes, před 5 dny a za 14 dní. Vybrat film s rokem. Znovu otevřít uložený den po hodině bez sítě. | Správný den a rok, případně vysvětlení nedostupnosti. Uložené údaje jsou označené. | Bez TV | NEPROVEDENO |
| TV07 | P0 | Na testovací USB FAT/exFAT stáhnout vlastní film i díl, pozastavit, restartovat, pokračovat. Druhou úlohu zrušit. Po bezpečném odpojení zkusit jiný disk a vrátit původní. | Shodné kontrolní součty, žádný zápis na cizí disk ani ztráta dat. Zrušená úloha se nezveřejní. | Bez fyzického USB | NEPROVEDENO |
| TV08 | P0 | Na omezeném testovacím úložišti simulovat nedostatek místa. Uvolnit místo. Zapnout export do Kodi, přerušit sken a restartovat. | Bez neúplného filmu v nabídce, po obnově skenu film i díl právě jednou. | Bez TV | NEPROVEDENO |
| TV09 | P0 | Přepnout na dětský profil, ověřit omezení, poté návrat na .19 dle bodu 3. Porovnat profily, PIN, pozici, historii a oblíbené se záznamem před instalací. | Bez přístupu k neschváleným položkám a bez ztráty dat. | Bez TV | NEPROVEDENO |
| TV10 | P0 | V odděleném Kodi s .18 a oficiálním repozitářem povolit automatické aktualizace a restartovat. Zkontrolovat verzi po dokončení kontroly. | Katalog nabídne veřejnou .19 bez ručního ZIPu, testovací .21 se sama nenainstaluje. | Bez Kodi | NEPROVEDENO |
| TV11 | P0 | Během ukládání pozice filmu přidat do Mého seznamu dva různé tituly, přehrát další film, restartovat Kodi a ověřit oba profily. | Obě položky i pozice zůstaly ve správném profilu, nic se neduplikuje. | Bez TV | NEPROVEDENO |
| TV12 | P1 | Vybrat film s jednoznačným rokem a porovnat zdroje s rokem, bez roku a s jiným rokem. | Shodný rok má přednost, bez roku pouze možná shoda, chybný rok chybí. | Bez přihlášených služeb | NEPROVEDENO |

Etapa 1 končí po doložení všech přejímacích testů, bez otevřené potvrzené regrese a po kontrole balíčku. Při selhání se postup zopakuje po opravě. Teprve poté založit feature/0.6.0-sqlite.
