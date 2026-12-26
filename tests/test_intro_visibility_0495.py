"""Regression fixtures for the visible intro setup and transient window failures."""
import ast
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

ROOT=pathlib.Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import intro_markers, intro_osd
DEFAULT=ast.parse((ROOT/"default.py").read_text())
SERVICE=ast.parse((ROOT/"service.py").read_text())

def fn(tree,name,ns):
    node=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),name,"exec"),ns)
    return ns[name]

class Visibility(unittest.TestCase):
    def test_setup_visible_without_marker_and_with_marker(self):
        class Item:
            def __init__(self,label):self.label=label
            def setProperty(self,*args):pass
        with tempfile.TemporaryDirectory() as d:
            path=str(pathlib.Path(d)/"intro.json")
            added=[]
            ns=dict(intro_markers=intro_markers,_personal_path=lambda _:path,
                    xbmcgui=types.SimpleNamespace(ListItem=Item),
                    xbmcplugin=types.SimpleNamespace(addDirectoryItem=lambda h,url,li,folder:added.append((url,li.label,folder))),
                    url_for=lambda **q:q,set_info=lambda *a:None,HANDLE=1)
            setup=fn(DEFAULT,"add_intro_setup",ns)
            setup("12",1)
            self.assertEqual(added[0][0],dict(action="intro_edit",tmdb_id="12",season=1,from_menu="1"))
            self.assertIn("nenastaveno",added[0][1])
            self.assertFalse(added[0][2])
            intro_markers.edit(path,"12",1,25,75)
            setup("12",1)
            self.assertIn("00:25–01:15",added[-1][1])
            setup("12",0)
            self.assertEqual(len(added),2)

    def test_episode_view_calls_setup(self):
        node=next(n for n in ast.walk(DEFAULT) if isinstance(n,ast.FunctionDef) and n.name=="show_tv_episodes")
        self.assertTrue(any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="add_intro_setup" for n in ast.walk(node)))

    def fixture(self):
        window=types.SimpleNamespace(setProperty=Mock(),clearProperty=Mock())
        p=types.SimpleNamespace(intro_marker={"start":25,"end":75},resume_target=0,
            _video_sample=lambda:(30,1800),viewer_current=lambda:True,viewer_is_child=lambda:False,
            viewer="main",owned_key="fixture",seekTime=Mock(),intro_dialog=None,intro_shown=False,
            intro_session=None,intro_attempts=0,session=1,next_dialog=None,next_launch=None)
        ns=dict(intro_osd=intro_osd,xbmcgui=types.SimpleNamespace(Window=lambda _:window),
                ADDON=types.SimpleNamespace(getSetting=lambda k:"true"),
                xbmc=types.SimpleNamespace(getCondVisibility=lambda c:c=="Window.IsActive(fullscreenvideo)",log=Mock(),LOGWARNING=1))
        p._close_intro_dialog=lambda: fn(SERVICE,"_close_intro_dialog",ns)(p)
        p._dispose_intro=lambda: fn(SERVICE,"_dispose_intro",ns)(p)
        return p,fn(SERVICE,"tick_intro",ns)

    def test_retry_after_dialog_exception(self):
        p,tick=self.fixture()
        good=types.SimpleNamespace(show=Mock(),closed=False,cancel=Mock())
        constructor=Mock(side_effect=[RuntimeError("fixture"),good])
        module=types.ModuleType("resources.lib.intro_dialog")
        module.IntroDialog=constructor
        with patch.dict(sys.modules,{"resources.lib.intro_dialog":module}):
            tick(p)
            self.assertFalse(p.intro_shown)
            tick(p)
            self.assertTrue(p.intro_shown)
            self.assertIs(p.intro_dialog,good)
            good.show.assert_called_once()
            p.seekTime.assert_not_called()

    def test_retry_bounded_and_no_marker_no_seek(self):
        p,tick=self.fixture()
        module=types.ModuleType("resources.lib.intro_dialog")
        module.IntroDialog=Mock(side_effect=RuntimeError("fixture"))
        with patch.dict(sys.modules,{"resources.lib.intro_dialog":module}):
            for _ in range(7):tick(p)
            self.assertEqual(module.IntroDialog.call_count,3)
            p.intro_marker=None
            tick(p)
            p.seekTime.assert_not_called()

if __name__=="__main__":unittest.main(verbosity=2)
