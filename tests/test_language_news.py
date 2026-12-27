"""Offline regression tests. Run with plugin directory as first argument."""
import ast
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(sys.argv.pop(1))
tree = ast.parse((ROOT / "default.py").read_text())
names = {"_track_codes", "_matches_news_language", "_scan_language_news"}
nodes = [n for n in tree.body if
         isinstance(n, ast.FunctionDef) and n.name in names or
         isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "_NEWS_LANG" for t in n.targets)]
compiled = compile(ast.Module(body=nodes, type_ignores=[]), str(ROOT / 'default.py'), 'exec')


class Addon:
    def __init__(self, enabled=2):
        self.settings = {k + "_enabled": str(i < enabled).lower()
                         for i, k in enumerate(("fastshare", "webshare", "hellspy"))}

    def getSetting(self, key):
        return self.settings.get(key, "")

    def setSetting(self, key, value):
        self.settings[key] = value


class Regression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "news.json"
        self.state = {"movies": 0}
        self.calls = []
        self.rows = [{"name": "Example", "tmdb_id": "1", "year": "2025"}] * 8
        self.ns = dict(ADDON=Addon(), time=time, os=os, json=json,
                       language_news_path=lambda: str(self.path),
                       load_language_scan_state=lambda: self.state.copy(),
                       get_catalog=lambda *a, **k: (self.rows, False),
                       tmdb_key=lambda: "", load_probe_cache=lambda: {},
                       _probe_cache_key=lambda x: x,
                       remember_language_news=lambda *a: self.calls.append(a))
        exec(compiled, self.ns)

    def scan(self, failures=0, cancelled=None):
        self.ns["search_all"] = lambda *a, **k: ([], ["error"] * failures, "")
        result = self.ns["_scan_language_news"]("movies", True, cancelled)
        f = Path(str(self.path) + ".scan")
        return result, json.loads(f.read_text()) if f.exists() else self.state

    def test_partial_outage_advances(self):
        result, state = self.scan(1)
        self.assertEqual(result, (5, 5))
        self.assertEqual(state["movies"], 1)
        self.assertIn("movies_success", state)

    def test_full_outage_retries(self):
        result, state = self.scan(2)
        self.assertEqual(result, (0, 10))
        self.assertEqual(state["movies"], 0)
        self.assertNotIn("movies_success", state)
        self.assertAlmostEqual(state["movies_last"], time.time()-5*3600, delta=3)
        self.assertEqual(self.calls, [])

    def test_healthy_advances_bounded(self):
        result, state = self.scan()
        self.assertEqual(result, (5, 0))
        self.assertEqual(state["movies"], 1)

    def test_empty_batch_advances(self):
        self.rows = []
        result, state = self.scan()
        self.assertEqual(result, (0, 0))
        self.assertEqual(state["movies"], 1)

    def test_disabled_providers(self):
        self.ns["ADDON"] = Addon(0)
        result, state = self.scan()
        self.assertEqual(result, (0, 0))
        self.assertEqual(state["movies"], 0)

    def test_cancelled(self):
        result, state = self.scan(cancelled=lambda: True)
        self.assertEqual(result, (0, 0))
        self.assertEqual(state["movies"], 0)

    def test_verified_tracks_override_filename(self):
        item = {"verified": {"audio": ["SK"], "subs": ["CZ"]}, "tags": ["CZ dabing"]}
        match = self.ns["_matches_news_language"]
        self.assertFalse(match(item, "cz_audio"))
        self.assertTrue(match(item, "sk_audio"))
        self.assertTrue(match(item, "cz_sub"))

    def test_unverified_exact_tags(self):
        match = self.ns["_matches_news_language"]
        self.assertTrue(match({"tags": ["CZ dabing"]}, "cz_audio"))
        self.assertFalse(match({"tags": ["CZ dabing"]}, "sk_audio"))
        self.assertFalse(match({"tags": ["CZ dabing"]}, "cz_sub"))
        self.assertTrue(match({"tags": ["CZ tit."]}, "cz_sub"))
        self.assertFalse(match({"tags": []}, "cz_audio"))

    def test_partial_track_data(self):
        match = self.ns["_matches_news_language"]
        for code in ("CZ","SK"):
            item = {"verified":{"subs":["EN"]},"tags":[code+" dabing"]}
            self.assertTrue(match(item, code.lower()+"_audio"))
            item["verified"]["audio"] = ["EN"]
            self.assertFalse(match(item, code.lower()+"_audio"))

    def test_no_language_constraint(self):
        self.assertTrue(self.ns["_matches_news_language"]({}, ""))

if __name__ == "__main__":
    unittest.main()
