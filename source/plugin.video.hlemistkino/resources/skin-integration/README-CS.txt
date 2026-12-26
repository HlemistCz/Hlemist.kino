EXPERIMENTÁLNÍ integrace značek intra do skinnu Kodi

Základní doplněk nemění soubory Kodi, skin ani mapování kláves.
Vlastní časovou osu ovládá skin, nikoli video doplněk.

Pro autora vlastního skinnu odvozeného z Estuary:
- V DialogSeekBar.xml najděte VOD slider 401 a vložte samostatný
  ranges control z estuary-intro-range.xml hned za slider do stejné skupiny.
- Je-li rozložení jiné, upravte polohu a šířku podle skutečné časové osy.
- Žlutý úsek obsahuje začátek i konec intra; není samostatným sliderem.
- Pro vlastní tlačítko/skok použijte
  RunPlugin(plugin://plugin.video.hlemistkino/?action=intro_skip)
  s podmínkou String.IsEqual(Window(Home).Property(HlemistKino.IntroAvailable),true).
- Alternativa: volitelný soubor hlemist-intro-keymap.xml zkopírujte do
  special://profile/keymaps/ a restartujte Kodi. Klávesa F8 skočí na konec
  intra, pouze je-li přehráván příslušný díl a aktuální čas je uvnitř intra.
  Pro dálkový ovladač musí uživatel zvolit konkrétní nepoužívanou klávesu.
  Před kopírováním zkontrolujte vlastní mapování F8. Odstranění souboru
  a restart vrátí původní mapování.

Fragment zatím nebyl odzkoušen v živém Kodi. Neupravujte vestavěný skin.
Standardní Estuary bez integrace žlutou značku nezobrazí. Doplněk sám
nepřeskakuje automaticky. V nastavení lze povolit nebo vypnout malé
tlačítko Přeskočit intro nezávisle na značkách.
