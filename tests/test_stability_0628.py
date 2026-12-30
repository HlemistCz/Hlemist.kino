import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,sys.argv.pop(1))
from resources.lib import sport_results as sport, ratings, tv_stations as tv


class Stability(unittest.TestCase):
    def test_cache(self):
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root,"sport.json"))
            settings = {"hellspy_enabled":"true"}
            row = dict(name="UFC 123",url="hellspy://3/fixture",source="HellSpy")
            lookup = Mock(return_value=([row],[],""))
            with patch.object(sport.time,"time",side_effect=[1,2,21601,21602]):
                for force in [False,False,False,True]:
                    result = sport.fetch(path,"ufc",settings,lookup,{},force)
                    self.assertEqual(result[0][0]["name"],"UFC 123")
            self.assertEqual(lookup.call_count,3)

    def test_credentials(self):
        with tempfile.TemporaryDirectory() as root:
            path = str(Path(root,"sport.json"))
            row = dict(name="UFC 123",url="https://invalid/|Cookie=secret",source="FastShare")
            sport.fetch(path,"ufc",{"fastshare_enabled":"true"},Mock(return_value=([row],[],"")),{})
            self.assertNotIn("secret",Path(path).read_text())

    def test_station_markup(self):
        page = """<li id='a' class='tab act'><a href='?x=3&amp;dt=30.12.2026'>
        <img data-channel='5' title='HBO' class='tvlogo wide'>
        <a data-show='1' data-start='800' data-channel='5'><h3>Film</h3><span class='x-flm'></span></a>"""
        self.assertEqual(tv.parse(page,dt.date(2026,12,30))["5"],["HBO",[[800,0,"Film",True]]])
        with self.assertRaises(ValueError):
            tv.parse(page,dt.date(2026,12,31))

    def test_station_fallback(self):
        for schedule, channel in [({"5":["HBO",[[420,5,"News",False]]]},"filmove"), ({},"films")]:
            folder = Mock()
            with patch.object(tv,"schedule",return_value=schedule):
                tv.films(dict(group="filmove",station="5"),"",dt.date.today(),folder,Mock())
            self.assertEqual(folder.call_args.kwargs["channel"],channel)

    def test_csfd_scale(self):
        with patch.object(ratings,"_csfd_candidates",return_value=["/film/1/"]), patch.object(ratings,"_html",return_value='{"ratingValue":8,"bestRating":100}'):
            self.assertEqual(ratings.csfd_info({"name":"Film"})[0],8)

    def test_retry_missing(self):
        with tempfile.TemporaryDirectory() as root, patch.object(ratings,"imdb_info",return_value=(None,None)), patch.object(ratings,"csfd_info",side_effect=[ratings.CsfdError("offline"),(75,12,"/film/1/")]) as lookup:
            for retry, expected in [(False,None),(False,None),(True,75),(True,75)]:
                item = dict(name="Test",_retry_missing_csfd=retry)
                ratings.enrich([item],"movies","","",True,str(Path(root,"ratings.json")))
                self.assertEqual(item["csfd"],expected)
            self.assertEqual(lookup.call_count,2)


if __name__=="__main__":
    unittest.main()
