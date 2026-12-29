"""News opens directly and retains the seven filter choices on every view."""
import ast
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(sys.argv.pop(1))
TREE = ast.parse((ROOT / "default.py").read_bytes())

def functions(ns, *names):
    nodes = [n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<news>", "exec"), ns)

def dispatch_branch(ns, action, params):
    main = next(n for n in TREE.body if getattr(n, "name", "") == "main")
    ns["params"], ns["action"], ns["ok"] = params, action, True
    for node in ast.walk(main):
        if not isinstance(node, ast.If):
            continue
        has_action = any(isinstance(c, ast.Compare) and isinstance(c.left, ast.Name) and c.left.id == "action" for c in ast.walk(node.test))
        if has_action and eval(compile(ast.Expression(node.test), "<condition>", "eval"), ns):
            exec(compile(ast.Module(body=node.body, type_ignores=[]), "<news dispatch>", "exec"), ns)
            return ns["ok"]
    raise AssertionError(action)

class NewsFilter(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.ns = dict(add_folder=lambda label, **q: self.rows.append((label, q)),
                       add_info=lambda label, message: self.rows.append((label, {"info": message})),
                       time=time, ADDON=Mock(), language_scan_due=lambda s: False,
                       load_language_scan_state=dict, load_language_news=dict,
                       SECTIONS={"movies":{"genres":["Komedie", "Kids"]},"series":{"genres":["Drama"]}})
        self.ns["ADDON"].getSetting.side_effect=lambda k: "true" if k == "fastshare_enabled" else ""
        functions(self.ns, "news_filter_header", "news_menu", "news_catalog", "show_language_news",
                  "show_new_genres", "_news_files","_page_number", "add_pagination_navigation")
        def catalogue(params):
            self.rows.append(("Sample title", {"action":"search"}))
            self.ns["add_pagination_navigation"](params, params.get("page", 1), True)
            return True
        self.ns["show_catalog"] = Mock(side_effect=catalogue)

    def test_open_movies_and_series_directly(self):
        for section in ("movies", "series"):
            self.rows.clear()
            self.assertTrue(dispatch_branch(self.ns, "news_menu", {"section":section}))
            self.assertEqual(self.rows[0], ("Filtr: Poslední měsíc", {"action":"news_menu","section":section,"filters":"1"}))
            self.assertEqual(self.rows[1][0], "Sample title")
            self.ns["show_catalog"].assert_called_with({"action":"catalog_notice","section":section,"period":"month","news_filter":"1"})

    def test_seven_original_choices(self):
        dispatch_branch(self.ns, "news_menu", {"section":"movies","filters":"1"})
        self.assertEqual([label for label,_ in self.rows], [
            "Nalezené zdroje za 24 hodin","Novinky s českým dabingem","Novinky se slovenským dabingem",
            "Novinky s českými titulky","Poslední týden","Poslední měsíc","Novinky podle žánru"])
        self.assertTrue(all(q["news_filter"]=="1" and q["section"]=="movies" for _,q in self.rows))
        self.ns["show_catalog"].assert_not_called()

    def test_period_genre_and_pagination_keep_filter(self):
        params={"section":"series","period":"week","genre":"Drama","news_filter":"1","page":"2"}
        self.assertTrue(dispatch_branch(self.ns, "catalog_notice",params))
        self.assertEqual(self.rows[0][0],"Filtr: Poslední týden · Drama")
        for _,q in self.rows[2:4]:
            self.assertEqual((q["genre"],q["period"],q["news_filter"]),("Drama","week","1"))
        self.assertEqual([q["page"] for _,q in self.rows[2:4]],[1,3])

    def test_genre_returns_to_filtered_month(self):
        dispatch_branch(self.ns,"newgenres",{"section":"movies","news_filter":"1"})
        self.assertEqual(self.rows,[("Komedie",{"action":"catalog_notice","section":"movies","period":"month","genre":"Komedie","news_filter":"1"})])

    def test_failed_catalogue_still_has_filter(self):
        self.ns["show_catalog"].side_effect=None
        self.ns["show_catalog"].return_value=False
        self.assertTrue(dispatch_branch(self.ns,"news_menu",{"section":"movies"}))
        self.assertEqual(self.rows[0][0],"Filtr: Poslední měsíc")
        self.assertIn("nepodařilo",self.rows[1][0])

    def test_language_refresh_keeps_filter(self):
        for lang,label in (("cz_audio","Český dabing"),("sk_audio","Slovenský dabing"),("cz_sub","České titulky")):
            self.rows.clear()
            self.ns["show_language_news"]("movies",lang,news_filter=True)
            self.assertEqual(self.rows[0][0],"Filtr: "+label)
            self.assertEqual(self.rows[1][1]["news_filter"],"1")
            self.assertEqual(self.rows[1][1]["lang"],lang)

    def test_unrelated_catalogue_is_unchanged(self):
        # Direct catalog_notice without the news filter must never get an extra header.
        params={"section":"movies","period":"genre","genre":"Komedie"}
        dispatch_branch(self.ns,"catalog_notice",params)
        self.assertEqual(self.rows[0][0],"Sample title")
        self.ns["show_catalog"].assert_called_with(params)

if __name__=="__main__":
    unittest.main()
