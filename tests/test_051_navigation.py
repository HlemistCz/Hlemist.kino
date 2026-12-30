"""Offline regression checks for paged Kodi directory navigation."""
import ast
import pathlib
import sys
import unittest

root = pathlib.Path(sys.argv.pop(1)) if len(sys.argv) > 1 else pathlib.Path("source/plugin.video.hlemistkino")
sys.path.insert(0,str(root))
from resources.lib import event_calendar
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
        ns["_profile_root"] = lambda: "."
        fake = patch.object(event_calendar,"latest",return_value=100)
        self.addCleanup(fake.stop)
        fake.start()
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

    def test_sport_middle_page(self):
        ns["sport_numbers"]({"kind":"oktagon","page":"1"})
        nav = [q for _,q in folders if q.get("action")=="sport_numbers"]
        self.assertEqual([q["page"] for q in nav], ["0","2"])
        self.assertEqual(folders[-1][1], {"action":"home"})

    def test_sport_higher_numbers(self):
        for kind, last in (("ufc",320),("oktagon",100)):
            folders.clear()
            ns["sport_numbers"]({"kind":kind})
            higher = next(q for label,q in folders if label.startswith("Vyšší čísla"))
            folders.clear()
            ns["sport_numbers"](higher)
            numbers = [int(q["sport_number"]) for _,q in folders if "sport_number" in q]
            self.assertEqual(numbers,list(range(last+30,last,-1)))
            older = next(q for label,q in folders if label.startswith("Dalších"))
            folders.clear()
            ns["sport_numbers"](older)
            self.assertEqual(folders[0][1]["sport_number"],str(last))

    def test_sport_last_page(self):
        ns["sport_numbers"]({"kind":"oktagon","page":"3"})
        nav = [q for _,q in folders if q.get("action")=="sport_numbers"]
        self.assertEqual([q["page"] for q in nav], ["2"])
        self.assertEqual(folders[-1][1], {"action":"home"})

    def test_sport_preserves_historical_anchor(self):
        ns["sport_numbers"]({"kind":"oktagon","anchor":"80"})
        self.assertEqual(folders[0][1]["sport_number"], "80")
        self.assertEqual(folders[0][1]["files"], "1")

    def test_sport_anchor_validation(self):
        for anchor in ("bad", "-3", "10000"):
            folders.clear()
            ns["sport_numbers"]({"kind":"oktagon","anchor":anchor})
            self.assertEqual(folders[0][1]["sport_number"], "100")

    def test_sport_out_of_range(self):
        ns["sport_numbers"]({"kind":"oktagon","page":"999"})
        self.assertEqual(folders[0][1]["page"], "3")
        self.assertEqual(folders[-1][1], {"action":"home"})

if __name__ == "__main__":
    unittest.main()
