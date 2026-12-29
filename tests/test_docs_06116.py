"""Packaged Czech help matches the current README rather than historical notes."""
import sys
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(sys.argv.pop(1)).resolve()
class DocsTests(unittest.TestCase):
    def test_current_help_and_readme_match(self):
        helptext=(ROOT/"resources/help_cs.txt").read_text()
        readme=(ROOT/"README.txt").read_text().split("--- HISTORIE VÝVOJE")[0]
        self.assertEqual(helptext.strip(),readme.strip())
        version=ET.parse(ROOT/"addon.xml").getroot().get("version")
        self.assertIn(version,helptext.splitlines()[0])
    def test_release_scope_and_features(self):
        text=(ROOT/"resources/help_cs.txt").read_text()
        for value in ("OD 0.6.1.6","Moje kino","Podle žánru → Anime",
                      "Nejde o index celého online katalogu HK","Pokročilý filtr katalogu",
                      "Načíst uložený filtr","4K UHD žlutá/zlatá","1080p Full HD zelená",
                      "720p HD modrá","SD šedobílá","Filmové stanice → HBO",
                      "Přehrávání se samo nespustí","veřejné stabilní verze"):
            self.assertIn(value,text)
        self.assertNotIn("Záloha profilů nezahrnuje offline videa ani jejich index",text)
if __name__=="__main__":
    unittest.main()
