"""Offline responses only. No account or network is required."""
import ast
import datetime
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import catalogs as cat, providers as fs
from resources.lib.privacy import safe_error


def unauthorized():
    return HTTPError("https://example.invalid/?key=private",401,"private",{},None)


class Christmas(unittest.TestCase):
    def test_country_before_pagination(self):
        def discover(path,key,params):
            self.assertEqual(params['with_keywords'],'207317')
            self.assertEqual(params['primary_release_date.lte'],'1980-12-31')
            country = params.get('with_origin_country')
            if not country:
                return dict(results=[dict(id=8,title='Foreign',original_language='en',release_date='1979-01-01')])
            row = dict(id=1,title='Domácí',release_date='1975-01-01')
            if country == 'XC':
                row.update(id=2,title='ČSSR',origin_country=['CS'])
            return dict(results=[row,dict(row,id=3,release_date='1981-01-01')],total_pages=2)
        with patch.object(cat,'_tmdb',side_effect=discover):
            items,more = cat.get_featured_catalog('christmas_cz',1,'key',era='1980')
            self.assertEqual(sorted(i['name'] for i in items),['Domácí','ČSSR'])
            self.assertTrue(more)

    def test_partial_outage_and_foreign(self):
        def discover(path,key,params):
            country = params.get('with_origin_country')
            if country == 'CZ':
                raise cat.CatalogError('offline')
            if country == 'XC':
                return dict(results=[])
            row = dict(id=1,title='Slovensko',release_date='2019-01-01',origin_country=['SK'])
            return dict(results=[row,dict(row,id=2,title='Cizina',origin_country=['FR'],original_language='cs'),
                                 dict(row,id=3,title='ČSSR',origin_country=['XC'],release_date='1979-01-01')])
        with patch.object(cat,'_tmdb',side_effect=discover):
            for mode,name in [('christmas_cz','Slovensko'),('christmas_foreign','Cizina')]:
                items,more = cat.get_featured_catalog(mode,1,'key',era='2011')
                self.assertEqual([i['name'] for i in items],[name])
                self.assertFalse(more)

class Stage(unittest.TestCase):
    def test_actor_and_alias(self):
        names = ["Miroslav Donutil - Sluha dvou pánů.avi", "Sluha dvou panu - Donutil.mkv",
                 "Sluha 2 panu.avi", "Drákula S01E07 Sluha dvou pánů Donutil.avi"]
        rows = fs.theatre_results([dict(name=n) for n in names], "Sluha dvou pánů")
        self.assertEqual([i["name"] for i in rows], names[:3])

    def test_stage_score(self):
        rows = fs.theatre_results([dict(name="Sluha dvou pánů.avi"),
                                   dict(name="Sluha dvou pánů 2000.avi",duration="2:38:00")], "Sluha dvou pánů")
        self.assertEqual([i["stage_score"] for i in rows], [0,3])

    def test_stage_database(self):
        from resources.lib.theatre import catalogue, PLAYS
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            db = Path(d)/"plays.sqlite"
            self.assertEqual(tuple(catalogue(db)), PLAYS)
            self.assertTrue(db.exists())
            db.write_bytes(b"broken database content")
            self.assertEqual(tuple(catalogue(db)), PLAYS)

class FastShare(unittest.TestCase):
    def search(self, data):
        with patch.object(fs,"_request",return_value=json.dumps(data).encode()):
            return fs._fastshare_classic("fixture","","",auth_hash="dummy")

    def test_explicit_empty(self):
        for block in ({"file":[]},{"count":0}):
            self.assertEqual(self.search({"search":block}),[])

    def test_invalid_is_not_empty(self):
        for data in ({}, {"error":"private"}, {"search":{"error":"private","file":[]}},
                     {"search":{"file":[None]}}, {"status":401}, {"search":None}):
            with self.subTest(data=data), self.assertRaises(fs.FastShareLoginError) as err:
                self.search(data)
            self.assertNotIn("private",safe_error(err.exception))

    def test_single_file(self):
        self.assertEqual(self.search({"search":{"file":{"filename":"Film.mkv"}}})[0]["name"],"Film.mkv")

    def test_other_provider_survives(self):
        with patch.object(fs,"fastshare_login",return_value="dummy"), patch.object(
                fs,"_request",return_value=b'{"error":"private"}'), patch.object(
                fs,"_webshare_search_authenticated",return_value=[{"name":"Film.mkv","source":"WebShare","ident":"1"}]):
            rows, errors, _ = fs.search_all("Film",{"hellspy_enabled":"false"})
        self.assertEqual(rows[0]["source"],"WebShare")
        self.assertIn("FastShare",errors[0])
        self.assertNotIn("private",errors[0])


class Catalog(unittest.TestCase):
    def test_auth_fallback_does_not_forward_key(self):
        with patch.object(cat,"_get",side_effect=[unauthorized(),{"metas":[{"name":"Film"}]}]) as get:
            items,_=cat.get_catalog("movies","genre","Drama",1,"private")
        self.assertEqual(items[0]["name"],"Film")
        self.assertIn("401",items.notice)
        self.assertNotIn("private",str(get.call_args_list[1]))
        self.assertIn("genre=Drama",str(get.call_args_list[1]))

    def test_horror_series_year(self):
        with patch.object(cat,"_get",return_value={"metas":[{"name":"Old","year":1998},{"name":"New","year":2024}]}) as get:
            rows,_=cat.get_catalog("series","filter","Horor",1,"private","2024")
        self.assertEqual([x["name"] for x in rows],["New"])
        self.assertIn("/series/top/genre=Horror",str(get.call_args))

    def test_healthy_empty_is_not_failure(self):
        with patch.object(cat,"_get",return_value={"results":[]}) as get:
            self.assertEqual(cat.get_catalog("movies","genre","Drama",1,"key"),([],False))
        self.assertEqual(get.call_count,1)

    def test_no_country_substitution(self):
        with patch.object(cat,"_get",side_effect=unauthorized()) as get:
            with self.assertRaises(HTTPError):
                cat.get_featured_catalog("cz_series",1,"private")
            self.assertEqual(get.call_count,1)
            self.assertIn("with_origin_country=CZ",str(get.call_args))

    def test_no_language_substitution(self):
        with patch.object(cat,"_get",side_effect=unauthorized()) as get:
            with self.assertRaises(HTTPError):
                cat.get_catalog("series","genre","České",1,"private")
            self.assertEqual(get.call_count,1)

    def test_country_error_visible_and_safe(self):
        node=next(n for n in ast.parse((ROOT/"default.py").read_bytes()).body
                  if isinstance(n,ast.FunctionDef) and n.name=="show_catalog")
        dialog=Mock()
        ns=dict(xbmcgui=Mock(Dialog=lambda:dialog),xbmc=Mock(),ADDON=Mock(getAddonInfo=lambda _: "0.5.2.25"),
                get_featured_catalog=Mock(side_effect=unauthorized()), _page_number=int,tmdb_key=lambda:"private",
                load_watched=list,CatalogError=cat.CatalogError,safe_error=safe_error)
        exec(compile(ast.Module(body=[node],type_ignores=[]),"default.py","exec"),ns)
        self.assertFalse(ns["show_catalog"]({"section":"series","featured":"cz_series"}))
        self.assertIn("401",str(dialog.ok.call_args))
        self.assertIn("0.5.2.25",str(dialog.ok.call_args))
        self.assertNotIn("private",str(dialog.ok.call_args))

    def test_month_filter_keeps_genre_and_date(self):
        today=datetime.date.today().isoformat()
        with patch.object(cat,"_get",side_effect=[TimeoutError(),{"metas":[
                {"name":"old","releaseInfo":"2001-01-01"},{"name":"new","releaseInfo":today}]}]) as get:
            items,_=cat.get_catalog("movies","month","Drama",1,"key")
        self.assertEqual([r["name"] for r in items],["new"])
        self.assertIn("genre=Drama",str(get.call_args))

    def test_both_down(self):
        with patch.object(cat,"_get",side_effect=[unauthorized(),TimeoutError("private")]):
            with self.assertRaises(cat.CatalogError) as err:
                cat.get_catalog("movies","genre","Drama",1,"private")
        self.assertIn("401",str(err.exception))
        self.assertNotIn("private",str(err.exception))


if __name__=="__main__":
    unittest.main()
