"""Reproduce the combined draft and technical filters without Kodi or network."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import advanced_filter as af, profiles
from resources.lib.providers import release_metadata

class Tests(unittest.TestCase):
    def dialog(self, actions):
        d=Mock()
        steps=iter(actions)
        def select(title,options,**kwargs):
            choice=next(steps)
            if isinstance(choice,int):
                return choice
            return options.index(choice)
        d.select.side_effect=select
        return d

    def test_multiple_changes_apply_together(self):
        items=[{"quality":"4K","classes":["dub"],"year":"2026"},{"quality":"1080p","classes":["sub"],"year":"2025"}]
        fields=af.file_fields(items,{})
        d=self.dialog(["Kvalita: Vše","4K","Jazyk: Vše","Dabing CZ/SK","Dolby Vision (odhad): Vše","Bez označení Dolby Vision","Použít filtr"])
        result=af.edit(d,fields,{},"Pokročilý filtr souborů")
        self.assertEqual((result["fq"],result["fl"],result["fdv"]),("4K","dub","no"))

    def test_cancel_does_not_change_current(self):
        original={"genre":"Drama","year":"2026","sort":"rating"}
        d=self.dialog(["Žánr: Drama","Vše","Zrušit"])
        self.assertIsNone(af.edit(d,af.catalog_fields(["Drama"]),original,"Filter"))
        self.assertEqual(original,{"genre":"Drama","year":"2026","sort":"rating"})

    def test_reset_clears_all_draft_fields(self):
        d=self.dialog(["Reset","Použít filtr"])
        x=af.edit(d,af.file_fields([],{"fq":"4K","fy":"2026"}),{"fq":"4K","fy":"2026","fdv":"no","fsize":"min5","sort":"largest"},"Filter")
        self.assertEqual(x,dict(dict.fromkeys(af.FIELDS,""),sort="recommended"))

    def test_saved_preset_isolated_and_validated(self):
        with tempfile.TemporaryDirectory() as root:
            a=profiles.personal_path(root,"main","filter-files-movies.json")
            other=profiles.personal_path(root,"main","filter-files-series.json")
            d=self.dialog(["Uložit filtr","Zrušit"])
            current={"fq":"4K","fdv":"no","q":"private film","src":"private url"}
            result=af.edit(d,af.file_fields([],current),current,"Filter",a)
            self.assertIsNone(result)
            saved=af.read_preset(a)
            self.assertNotIn("q",saved)
            self.assertNotIn("src",saved)
            self.assertEqual(saved["fq"],"4K")
            self.assertEqual(af.read_preset(other),{})
            identity=profiles.create(root,"Jiný","main")
            self.assertEqual(af.read_preset(profiles.personal_path(root,identity,"filter-files-movies.json")),{})
            from resources.lib import profile_backup
            import zipfile
            with zipfile.ZipFile(profile_backup.create(root,"0.6.1.14")) as archive:
                self.assertIn("filter-files-movies.json",archive.namelist())
                self.assertEqual(json.loads(archive.read("filter-files-movies.json")),saved)
                self.assertNotIn("viewers/"+identity+"/filter-files-movies.json",archive.namelist())
            d=self.dialog(["Načíst uložený filtr","Použít filtr"])
            loaded=af.edit(d,af.file_fields([],{},saved),{},"Filter",a)
            self.assertEqual(loaded["fq"],"4K")
            Path(a).write_text('{"fq":"unrecognized","src":"private"}')
            self.assertEqual(af.normalize(af.read_preset(a),af.file_fields([],{}))["fq"],"")

    def test_technical_flags_and_units(self):
        dv={"release_meta":release_metadata("Fixture.2160p.Dolby.Vision.HEVC.Atmos"),"size":"8 GB","duration":"2:00:00"}
        normal={"release_meta":release_metadata("Fixture.1080p.AVC.AAC"),"size":"2 GB","duration":"2:00:00"}
        self.assertTrue(af.matches_technical(dv,{"fhdr":"yes","fdv":"yes","fatmos":"yes","fcodec":"HEVC / H.265","fsize":"max10","fbitrate":"max10"}))
        self.assertFalse(af.matches_technical(dv,{"fdv":"no"}))
        self.assertTrue(af.matches_technical(normal,{"fdv":"no","fcodec":"AVC / H.264","fsize":"max2"}))
        self.assertFalse(af.matches_technical(normal,{"fatmos":"yes"}))
        self.assertFalse(af.matches_technical({},{"fsize":"max10"}))
        self.assertFalse(af.matches_technical({},{"fbitrate":"max10"}))
        self.assertTrue(af.matches_technical({},{"fdv":"no"})) # "bez označení", not verified SDR

    def test_catalog_year_genre_and_sort(self):
        d=self.dialog(["Rok vydání: Vše","Žánr: Vše","Drama","Seřadit podle: Nejpopulárnější","Nejlépe hodnocené","Použít filtr"])
        d.numeric.return_value="2025"
        self.assertEqual(af.edit(d,af.catalog_fields(["Drama"]),{},"Filter"),
                         {"year":"2025","genre":"Drama","sort":"rating"})

if __name__=="__main__":
    unittest.main(verbosity=2)
