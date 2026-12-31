import os,sys,unittest,ast
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace
import tempfile, zipfile
_temp = None
if os.environ.get("HKROOT"):
 root = Path(os.environ["HKROOT"])
else:
 _temp = tempfile.TemporaryDirectory()
 archive = Path(__file__).resolve().parents[1]/"docs/plugin.video.hlemistkino/plugin.video.hlemistkino-0.6.2.50.zip"
 with zipfile.ZipFile(archive) as z: z.extractall(_temp.name)
 root = Path(_temp.name)/"plugin.video.hlemistkino"
sys.path.insert(0,str(root))
from resources.lib import music_present as p, music_ui, music_directory as md
def pair(name,**kw): return ({"name":name},dict(name=name,**kw))
class Tests(unittest.TestCase):
 def test_metadata(self):
  self.assertEqual(p.details(dict(name="Kabát 720p.avi",resolution="1080p",size="1073741824")),("1080p",False,"1.0 GB","AVI"))
 def test_estimate(self):
  self.assertEqual(p.details(dict(name="live 720p.mkv",size="bad")),("720p",True,"","MKV"))
 def test_invalid(self):
  for v in (None,False,-1,"NaN","-12","999999999999999999999"):
   self.assertIsNone(p.size_bytes(v))
  self.assertEqual(p.details({}),("",True,"",""))
 def test_sources_formats(self):
  for source in ("FastShare","WebShare","HellSpy"):
   for ext in ("avi","mp4","mkv"):
    self.assertEqual(p.details(dict(name="live."+ext,source=source))[3],ext.upper())
 def test_kabat(self):
  rows=[pair(n) for n in ("Tajný agent Jack T.","Goldbergovi","Knight Rider","E.T. – Mimozemšťan","Kabát official music video","Kabát live koncert")]
  self.assertEqual([r["name"] for r,_ in p.order(rows,"Kabát")],["Kabát live koncert","Kabát official music video"])
 def test_all(self):
  rows=[pair("Kabát live"),pair("Goldbergovi")]
  self.assertEqual(len(p.order(rows,"Kabát",all_results=True)),2)
 def test_short(self):
  self.assertIsNone(p.relevance("Planet live","An"))
  self.assertIsNone(p.relevance("An film","An"))
 def test_unicode_alias(self):
  self.assertEqual(p.relevance("KABAT – koncert ŽIVĚ","Kabát"),2)
  self.assertEqual(p.relevance("AC DC live","AC/DC"),2)
  self.assertEqual(p.relevance("ACDC live","AC/DC"),2)
 def test_sort(self):
  rows=[pair("a 720p.mkv",size="500"),pair("b 4K.mp4",size="100")]
  self.assertEqual(p.order(rows,sort="quality")[0][0]["name"],"b 4K.mp4")
  self.assertEqual(p.order(rows,sort="size")[0][0]["name"],"a 720p.mkv")
  self.assertEqual(p.order(rows,sort="name")[0][0]["name"],"a 720p.mkv")
 def test_empty(self): self.assertEqual(p.order([],"Kabát"),[])
 def test_categories(self):
  for group in ("concert","classical","jazz","opera","party"):
   h=SimpleNamespace(add_folder=Mock(),add_info=Mock(),ADDON=SimpleNamespace(getSetting=lambda k:"true"),
     search_all=Mock(return_value=([],[],"")),music_fresh_items=Mock())
   self.assertTrue(music_ui.dispatch(h,dict(action="music_group",group=group)))
   h.music_fresh_items.assert_called_once_with([])
 def test_ui_toggle(self):
  h=SimpleNamespace(add_folder=Mock(),add_info=Mock(),ADDON=SimpleNamespace(getSetting=lambda k:"true"),
   search_all=Mock(return_value=([dict(source="WebShare",url="webshare://abc",name="Goldbergovi.mp4")],[],"")),music_fresh_items=Mock())
  music_ui.dispatch(h,dict(action="music_results",group="concert",q="Kabát",artist="Kabát"))
  h.music_fresh_items.assert_called_with([])
  music_ui.dispatch(h,dict(action="music_results",group="concert",q="Kabát",artist="Kabát",all="1"))
  self.assertEqual(len(h.music_fresh_items.call_args.args[0]),1)
 def test_playback_contract(self):
  tree=ast.parse((root/"default.py").read_text())
  fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="music_dispatch")
  code=ast.unparse(fn)
  self.assertIn("md.restore",code)
  self.assertIn("music_fresh.load",code)
  self.assertIn("profiles.active",code)
  self.assertTrue((root/"resources/lib/music_fresh.py").is_file())
if __name__=="__main__":unittest.main(verbosity=2)
