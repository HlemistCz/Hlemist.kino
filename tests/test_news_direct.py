import ast
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"
if __name__ == "__main__" and len(sys.argv)>1 and not sys.argv[1].startswith("-"):
    root = Path(sys.argv.pop(1))

class Direct(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((root/"default.py").read_bytes())
        tree.body = [f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name in
                     ("_news_files","show_language_news")]
        self.ns = dict(ADDON=Mock(),add_folder=Mock(),add_info=Mock(),time=__import__("time"),
                       language_scan_due=lambda s:False,load_language_scan_state=dict)
        self.ns["ADDON"].getSetting.side_effect=lambda k:"true" if k=="fastshare_enabled" else ""
        exec(compile(tree,"default","exec"),self.ns)

    def test_catalog(self):
        for period in ("week","month","genre"):
            self.assertEqual(self.ns["_news_files"]("movies",period),"1")

    def test_other_routes(self):
        self.assertEqual(self.ns["_news_files"]("movies","filter"),"0")
        self.assertEqual(self.ns["_news_files"]("series","month"),"0")

    def test_language_link(self):
        for lang in ("cz_audio","sk_audio","cz_sub"):
            self.ns["load_language_news"]=lambda:{"id":dict(lang=lang,first=self.ns["time"].time(),
                params=dict(section="movies",q="Film 2026",strict="1"))}
            self.ns["show_language_news"]("movies",lang)
            route=self.ns["add_folder"].call_args.kwargs
            self.assertEqual((route["files"],route["news_lang"],route["strict"]),("1",lang,"1"))

if __name__=="__main__":
    unittest.main()
