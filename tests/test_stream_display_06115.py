"""Presentation-only display of stream quality and filename."""
import sys
import unittest
from pathlib import Path
ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib.menu_art import quality_badge, compact_filename, compact_language
class DisplayTests(unittest.TestCase):
    def test_agreed_colors(self):
        for quality,color in (("4K","FFFFD76A"),("1080p","FF8FE39D"),("720p","FF9ACDFF"),("SD","FFE2E2E2")):
            self.assertEqual(quality_badge(quality),"[COLOR %s]%s[/COLOR]"%(color,quality))
        self.assertEqual(quality_badge("[COLOR red]SD"),"")
        self.assertEqual(quality_badge(None),"")
    def test_compact_name_preserves_start_and_tail(self):
        raw="Výrazně.dlouhý.název.filmu.2026.CZ.2160p.REMUX.Dolby.Vision.Speciální.Edice.mkv"
        short=compact_filename(raw)
        self.assertLessEqual(len(short),44)
        self.assertIn("…",short)
        self.assertTrue(short.startswith("Výrazně dlouhý"))
        self.assertTrue(short.endswith("ální Edice"))
        self.assertEqual(compact_filename("Film.S01E02.CZ.mkv"),"Film S01E02 CZ")
        self.assertNotIn("[",compact_filename("Film.[COLOR red]A.mkv"))
    def test_language_evidence_stays_visible(self):
        self.assertEqual(compact_language("🇨🇿 CZ + 💬 / 🇸🇰 SK (odhad)"),"CZ+tit./SK ~")
        self.assertEqual(compact_language("💬 CZ TIT (ověřeno)"),"CZ tit. ✓")
        self.assertEqual(compact_language("❔ Jazyk neověřen"),"Jazyk ?")
if __name__=="__main__":
    unittest.main(verbosity=2)
