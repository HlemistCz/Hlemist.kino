# Hlemist.kino 0.6.2.7 – komunitní vydání (30. 12. 2026)

- YouTube je z HK odstraněn: šest předvolených videí, instalace, nastavení, přímé odkazy a návod. Samostatně instalovaný doplněk YouTube se neodinstaluje.
- Relax: původní krb (online, časovač, offline), uložená videa a dosavadní dotazy na ostatní témata zůstávají; témata již nenabízejí přímé přehrání.
- Rádio zůstává odstraněno; žádná změna přehrávání filmů/seriálů, profilových dat, databázového schématu ani informativní platnosti 60 dní do 28. 2. 2027. Sjednocena nápověda a přiložena již schválená licence vlastního kódu GPL-2.0-or-later; dřívější oprávnění a práva třetích stran zůstávají zachována.
- Základ: veřejný ZIP 0.6.2.6 ověřený SHA-256, totožná zdrojová struktura; předchozí vydání ponecháno pro návrat.
- Nové lokální testy: 19/19 úspěšných i z rozbaleného instalačního ZIPu (simulace Kodi/statická kontrola). Srovnání 55 ostatních sad po 718 případech: původní 706 PASS, nová 708 PASS, 10 neúspěchů stejných v obou verzích. Dvě dříve neúspěšné kontroly synchronizace nápovědy opraveny. Staré testy výslovně určené pro 0.6.2.6 nebyly použity jako akceptační testy 0.6.2.7. Část neúspěchů souvisela se staršími předpoklady testů a chybějícími historickými ZIPy ve sparse checkoutu; nejedná se o důkaz funkčnosti všech funkcí.
- Praktické ověření aktualizace a přehrávání na reálném Kodi není součástí tohoto lokálního testu; neoznačujeme verzi za plně stabilní.
