import sys,unittest,types
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv.pop(1)).resolve()))
sys.modules.setdefault("xbmcgui",types.SimpleNamespace())
from resources.lib.view_state import Snapshot


class Labels(unittest.TestCase):
    def setUp(self):
        self.row = dict(section="series",show_tmdb_id="42",season="1",episode="2",src="webshare://a")
        self.state = Snapshot([self.row],[dict(self.row,episode="3",src="webshare://b",position=30,total=60)])

    def label(self,row):
        return self.state.label("Title",row,lambda label,state:state)

    def test_episode_alternate_source(self):
        self.assertEqual(self.label(dict(self.row,src="webshare://c")),(True,100))

    def test_episode_conflict(self):
        self.assertEqual(self.label(dict(self.row,episode="4")),"Title")

    def test_other_season(self):
        self.assertEqual(self.label(dict(self.row,season="2")),"Title")

    def test_progress(self):
        self.assertEqual(self.label(dict(self.row,episode="3",src="")),(False,50))

    def test_series_summary(self):
        label=self.label(dict(section="series",tmdb_id="42"))
        self.assertIn("Zhlédnuto: 1",label)
        self.assertIn("Rozkoukáno: 1",label)

    def test_headers_and_profiles(self):
        row={"url":"webshare://a|Cookie=x"}
        self.assertEqual(self.label(row),(True,100))
        self.assertEqual(Snapshot([],[]).label("Title",row,None),"Title")

    def test_movie_and_series_distinct(self):
        self.assertEqual(self.label(dict(section="movies",tmdb_id="42")),"Title")

    def test_no_filename_guess(self):
        self.assertEqual(self.label({"name":"Title","src":"hellspy://2/other"}),"Title")


if __name__=="__main__":
    unittest.main()
