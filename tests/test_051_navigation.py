"""Offline regression checks for paged Kodi directory navigation."""
import ast
import pathlib
import sys
import unittest

root = pathlib.Path(sys.argv.pop(1)) if len(sys.argv) > 1 else pathlib.Path("source/plugin.video.hlemistkino")
sys.path.insert(0,str(root))
from resources.lib import sport_results as sport
from unittest.mock import patch
parsed = ast.parse((root / "default.py").read_text(encoding="utf-8"))
names = {"_page_number", "add_pagination_navigation", "sport_numbers"}
tree = ast.Module(body=[node for node in parsed.body if isinstance(node, ast.FunctionDef) and node.name in names], type_ignores=[])
folders = []
info = []
ns = {"add_folder": lambda label, **q: folders.append((label, q)), "add_info": lambda *a: info.append(a)}
exec(compile(tree, "navigation", "exec"), ns)

class NavigationTests(unittest.TestCase):
    def setUp(self):
        folders.clear()
        info.clear()

    def test_middle_paged_catalog_preserves_filters(self):
        ns["add_pagination_navigation"]({"action":"catalog_notice", "section":"movies", "genre":"Komedie", "period":"genre"}, 2, True)
        self.assertEqual([x[1].get("page") for x in folders], [1,3,None])
        self.assertEqual(folders[0][1]["genre"], "Komedie")
        self.assertEqual(folders[1][1]["period"], "genre")
        self.assertEqual(folders[-1][1], {"action":"home"})

    def test_last_page(self):
        ns["add_pagination_navigation"]({"action":"series_search", "q":"Test"}, 4, False)
        self.assertEqual(folders[0][1]["page"], 3)
        self.assertEqual(folders[-1][1], {"action":"home"})

    def test_first_and_malformed_page(self):
        ns["add_pagination_navigation"]({"action":"catalog_notice"}, "bad", False)
        self.assertEqual(len(folders), 1)
        self.assertEqual(folders[0][1], {"action":"home"})
        self.assertEqual(ns["_page_number"](-9,0),0)

    def test_both_menus(self):
        for kind in ("oktagon","ufc"):
            folders.clear()
            ns["sport_numbers"]({"kind":kind})
            self.assertEqual([x[0] for x in folders],["Vyhledat turnaj","Nalezené dostupné záznamy"])
            self.assertEqual(folders[1][1]["q"],kind.upper())

    def test_legacy_bookmark(self):
        ns["sport_numbers"]({"kind":"oktagon","anchor":"80","page":"3"})
        self.assertEqual(len(folders),2)
        self.assertEqual(folders[1][1]["sport_feed"],"1")

    def test_newest(self):
        self.assertGreater(sport.number("UFC 101","ufc"),sport.number("UFC 99","ufc"))

    def test_alternate(self):
        self.assertEqual(sport.number("Octagon_78","oktagon"),78)

    def test_other_brand(self):
        self.assertEqual(sport.number("UFC 78","oktagon"),-1)

    def test_resolution(self):
        self.assertEqual(sport.number("OKTAGON 1080p","oktagon"),0)

if __name__ == "__main__":
    unittest.main()
