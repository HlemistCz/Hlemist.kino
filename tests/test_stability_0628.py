import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,sys.argv.pop(1))
from resources.lib import event_calendar as cal, ratings, tv_stations as tv


class Stability(unittest.TestCase):
    def test_calendar_dates(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.object(cal.urllib.request, "urlopen") as fetch:
                response = fetch.return_value.__enter__.return_value
                response.geturl.return_value = cal.URL
                response.read.return_value = b"<h2>OKTAGON 101: Duel</h2> 16.01.2027 <h2>OKTAGON 102</h2> 19.02.2027"
                cal.refresh(root)
                cal.refresh(root)
                fetch.assert_called_once()
            self.assertEqual(cal.latest(root,dt.date(2027,1,16)),100)
            self.assertEqual(cal.latest(root,dt.date(2027,1,17)),101)

    def test_calendar_corruption(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root,"oktagon_dates.json").write_text("{")
            self.assertEqual(cal.latest(root),100)
            self.assertEqual(cal.parse("<script>OKTAGON 999 10.01.2027</script>OKTAGON 201 31.02.2027"),{})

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
