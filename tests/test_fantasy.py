import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

root = Path(sys.argv.pop(1))
sys.path.insert(0, str(root))
from resources.lib import catalogs, menu_art

sections = next(ast.literal_eval(n.value) for n in ast.parse((root / "default.py").read_bytes()).body
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SECTIONS")


class Fantasy(unittest.TestCase):
    def test_filter_and_genre_menus(self):
        for section, genre, code in (("movies", "Fantasy", 14), ("series", "Sci-fi a fantasy", 10765)):
            self.assertEqual(sections[section]["genres"].count(genre), 1)
            self.assertTrue((menu_art.MEDIA / (menu_art.GENRES[genre] + ".png")).exists())
            for period in ("filter", "genre", "month"):
                with patch.object(catalogs, "_tmdb", return_value={"results": []}) as fetch:
                    catalogs.get_catalog(section, period, genre, 1, "fixture")
                    self.assertEqual(fetch.call_args[0][2]["with_genres"], code)

    def test_legacy_and_fallback(self):
        self.assertEqual(catalogs.TMDB_GENRES["tv"]["Sci-fi"], 10765)
        self.assertEqual(catalogs.TMDB_GENRES["movie"]["Sci-fi"], 878)
        self.assertEqual(catalogs.CINEMETA_GENRES["Fantasy"], "Fantasy")


if __name__ == "__main__":
    unittest.main()
