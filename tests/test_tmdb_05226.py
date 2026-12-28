import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
root = Path("source/plugin.video.hlemistkino")
if not root.exists():
    root = Path("plugin.video.hlemistkino")
if __name__ == "__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-"):
    root = Path(sys.argv.pop(1))
spec = importlib.util.spec_from_file_location("catalogs", root/"resources/lib/catalogs.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

def test_malformed_rows():
    for bad in (None, 42, "oops", {"broken": True}):
        with patch.object(c, "_tmdb", return_value={"name":"Test", "seasons":[bad, {"season_number":1}], "genres":[bad, {"id":18}], "episodes":[bad, {"episode_number":2,"name":"Díl"}]}):
            show = c.get_tv_show(1, "test")
            assert [r["season_number"] for r in show["seasons"]] == [1]
            assert "Drama" in show["genres_cz"]
            assert [r["episode_number"] for r in c.get_tv_season(1,1,"test")["episodes"]] == [2]

class Malformed(unittest.TestCase):
    def test_bad_rows(self):
        test_malformed_rows()

if __name__ == "__main__":
    unittest.main()
