"""Offline regression fixtures for inherited HK features. No external accounts/network."""
from pathlib import Path
import ast, io, json, re, sys, tempfile, types, unittest
from datetime import date, timedelta
from unittest.mock import patch
ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
sys.modules.setdefault("xbmcaddon",types.SimpleNamespace(Addon=lambda *_:types.SimpleNamespace()))
sys.modules.setdefault("xbmcvfs",types.SimpleNamespace())
from resources.lib import catalogs, ratings, providers, subtitles, maintenance, updates, lifecycle, version_lifetime

def function(name,**ns):
    tree=ast.parse((ROOT/"default.py").read_text())
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
    helper=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="_page_number" and n.name!=name]
    exec(compile(ast.Module(body=helper+[node],type_ignores=[]),"default.py","exec"),ns)
    return ns[name]

class Legacy(unittest.TestCase):
    def test_pagination_keeps_filters(self):
        rows=[]
        f=function("add_pagination_navigation",add_folder=lambda label,**q:rows.append(q))
        f({"action":"featured","mode":"monthly_series","section":"series"},2,True)
        self.assertEqual([x.get("page") for x in rows],[1,3,None])
        self.assertEqual(rows[1]["mode"],"monthly_series")
        self.assertEqual(rows[2]["action"],"home")
    def test_monthly_30_excludes_and_backfills(self):
        seen=[]
        def mock(path,key,params):
            p=params["page"];seen.append(params)
            rows=[{"id":1000+p,"name":"Talk","genre_ids":[10767]}]+[
                {"id":p*100+i,"name":str(i),"genre_ids":[18]} for i in range(12)]
            return {"results":rows,"total_pages":5}
        with patch.object(catalogs,"_tmdb",mock):
            rows,more=catalogs.get_featured_catalog("monthly_series",1,"fixture")
        self.assertEqual(len(rows),30)
        self.assertFalse(any(x["name"]=="Talk" for x in rows))
        self.assertEqual(len(seen),3)
        self.assertEqual(seen[0]["with_type"],"2|4")
    def test_reality_country_partitions(self):
        fixture={"results":[{"id":1,"name":"Czech","genre_ids":[10764],"origin_country":["CZ"]},
                            {"id":2,"name":"Other","genre_ids":[10764],"origin_country":["SK"]},
                            {"id":3,"name":"Drama","genre_ids":[18],"origin_country":["CZ"]}]}
        with patch.object(catalogs,"_tmdb",return_value=fixture):
            a,_=catalogs.get_featured_catalog("reality_cz",1,"fixture")
            b,_=catalogs.get_featured_catalog("reality_other",1,"fixture")
        self.assertEqual([x["tmdb_id"] for x in a],[1])
        self.assertEqual([x["tmdb_id"] for x in b],[2])
    def test_sport_org_number(self):
        f=function("_sport_name_matches",re=re)
        for name in ("Oktagon 80 CZ.mkv","Octagon_080.mkv"):
            self.assertTrue(f(name,"oktagon",80))
        for name in ("Oktagon 81","UFC 80","Oktagon 800","Film 80"):
            self.assertFalse(f(name,"oktagon",80))
    def test_sport_browser_pages(self):
        rows=[]
        f=function("sport_numbers",_profile_root=lambda: str(ROOT),add_folder=lambda label,**q:rows.append(q),add_info=lambda *args:None)
        f({"kind":"oktagon","page":"0"})
        self.assertEqual(rows[0]["sport_number"],"100")
        self.assertEqual(rows[29]["sport_number"],"71")
        self.assertEqual(rows[30]["page"],"1")
    def test_csfd_links_deduplicate_and_wrong_domain(self):
        page='<a href="/film/123/">A</a><a href="/film/123-name/">B</a><a href="https://example.invalid/film/9/">C</a><a href="/film/456-other/prehled/">D</a>'
        self.assertEqual(ratings._film_links(page),["/film/123/","/film/456-other/"])
    def test_csfd_rating_fixture(self):
        pages=['<a href="/film/123-test/">Test</a> (2020)','<div class="film-rating-average">82 %</div><script>{"ratingCount":123}</script>']
        with patch.object(ratings,"_html",side_effect=pages):
            value,votes,url=ratings.csfd_info({"name":"Test","year":"2020"})
        self.assertEqual((value,votes),(82,123))
        self.assertTrue(url.endswith("/film/123-test/"))
    def test_csfd_reject_wrong_year(self):
        with patch.object(ratings,"_html",side_effect=['<a href="/film/123-test/">Test</a> (2019)','<div class="film-rating-average">82 %</div>']):
            with self.assertRaises(ratings.CsfdError): ratings.csfd_info({"name":"Test","year":"2020"})
    def test_provider_failure_does_not_cancel_other(self):
        cfg={"fastshare_enabled":"true","webshare_enabled":"true","hellspy_enabled":"false"}
        row={"source":"WebShare","name":"Test 2020 1080p CZ.mkv","url":"webshare://fixture","ident":"x"}
        with patch.object(providers,"fastshare_search",side_effect=RuntimeError("fixture")),patch.object(providers,"_webshare_search_authenticated",return_value=[row]),patch.object(providers,"hellspy_search") as h:
            rows,errors,_=providers.search_all("Test 2020",cfg)
        self.assertEqual(len(rows),1)
        self.assertTrue(errors[0].startswith("FastShare:"))
        h.assert_not_called()
    def test_source_dedup(self):
        a={"source":"WebShare","ident":"x","url":"webshare://fixture"}
        b={"source":"FastShare","ident":"x","url":"https://example.invalid/test.mkv"}
        rows=providers._unique_results([a,a,b])
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["count"],2)
    def test_bitrate(self):
        self.assertEqual(providers.estimated_bitrate(1000000000,1000),"8.00 Mb/s")
    def test_srt_validation_and_encoding(self):
        raw="1\r\n00:00:01,000 --> 00:00:03,000\r\nPříliš žluťoučký kůň\r\n"
        self.assertIn("Příliš",subtitles.normalize_srt(raw.encode("cp1250")).decode())
        with self.assertRaises(subtitles.SubtitleError): subtitles.normalize_srt(b"not an srt")
    def test_subtitle_ranking(self):
        rows=[{"language":"sk","downloads":100},{"language":"en","downloads":400},{"language":"cz","downloads":1}]
        self.assertEqual([r["language"] for r in subtitles.rank_results(rows,"fixture")],["cz","sk"])
    def test_update_numeric_order(self):
        names=["0.4.4.52","0.4.5","0.4.9.2","0.4.9.10"]
        entries=[{"type":"file","name":"plugin.video.hlemistkino-"+v+".zip"} for v in names]
        entries.append({"type":"file","name":"plugin.video.hlemistkino-9.9.9-test.zip"})
        self.assertEqual(updates.latest_version(entries),"0.4.9.10")
    def test_60_day_nonblocking_lifetime(self):
        self.assertEqual(version_lifetime.remaining_days(version_lifetime.RELEASE_DATE),60)
        self.assertEqual(version_lifetime.remaining_days(version_lifetime.RELEASE_DATE+timedelta(days=61)),0)
        self.assertFalse(version_lifetime.ENFORCE_EXPIRY)
    def test_maintenance_offline_fail_open(self):
        with patch.object(maintenance.urllib.request,"urlopen",side_effect=OSError("fixture")):
            self.assertFalse(maintenance.is_paused())
    def test_lifecycle_snapshot_and_notice(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"progress.json").write_text("[]");(p/"settings.xml").write_text("fixture")
            lifecycle.prepare(d,"0.4.8.4")
            self.assertTrue(lifecycle.prepare(d,"0.4.9.2"))
            self.assertTrue(lifecycle.notice_pending(d,"0.4.9.2"))
            self.assertFalse((p/"lifecycle-backup"/"settings.xml").exists())
            self.assertTrue((p/"lifecycle-backup"/"progress.json").exists())
            lifecycle.acknowledge_notice(d,"0.4.9.2")
            self.assertFalse(lifecycle.notice_pending(d,"0.4.9.2"))
    def test_subtitle_offer_cz_and_unknown(self):
        f=function("_offer_subtitles_for_film",re=re,urllib=__import__("urllib"),load_probe_cache=lambda:{},_probe_cache_key=lambda x:x,_track_codes=lambda x:set())
        self.assertFalse(f("Fixture CZ",{"section":"movies"}))
        self.assertFalse(f("Fixture",{"section":"movies"}))
        self.assertTrue(f("Fixture ENG",{"section":"movies"}))
        self.assertFalse(f("Fixture ENG",{"section":"series"}))

if __name__=="__main__":unittest.main()
