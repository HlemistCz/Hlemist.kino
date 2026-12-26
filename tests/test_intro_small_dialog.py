"""Offline regression tests for intro markers, small skip dialog and explicit skipping."""
import ast
from pathlib import Path
import tempfile
import sys
import types
import unittest

ROOT=Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
from resources.lib import intro_markers as intro, intro_osd as osd, profiles, parental

class Intro(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=self.temp.name
        self.path=profiles.personal_path(self.root,profiles.MAIN,"intro-markers.json")

    def test_time_parser_and_validation(self):
        self.assertEqual(intro.seconds("01:15"),75)
        self.assertEqual(intro.seconds("75"),75)
        for value in ("-10","1:80","1.5","", "1:2","a"):
            with self.assertRaises(ValueError):intro.seconds(value)
        for a,b in [(10,10),(10,9),(0,181),(601,650),(-1,40),(True,20)]:
            with self.assertRaises(ValueError):intro.validate(a,b)
        self.assertEqual(intro.validate(25,75),{"start":25,"end":75})

    def test_profile_and_season_isolation(self):
        a=profiles.create(self.root,"Divák",profiles.MAIN)
        second=profiles.personal_path(self.root,a,"intro-markers.json")
        intro.edit(self.path,"120",1,25,75)
        self.assertIsNone(intro.lookup(second,120,1))
        self.assertIsNone(intro.lookup(self.path,120,2))
        intro.edit(second,120,1,1,20)
        self.assertEqual(intro.lookup(self.path,120,1)["end"],75)
        intro.edit(self.path,120,1)
        self.assertIsNone(intro.lookup(self.path,120,1))
        self.assertEqual(intro.lookup(second,120,1)["end"],20)

    def test_no_unknown_identity(self):
        for a,b in [("",1),("abc",1),(0,1),(12,0),(12,-1)]:
            with self.assertRaises(ValueError):intro.key(a,b)

    def test_only_active_intro_interval(self):
        m={"start":25,"end":75}
        self.assertFalse(intro.can_offer(m,24,1800))
        self.assertTrue(intro.can_offer(m,25,1800))
        self.assertFalse(intro.can_offer(m,74,1800))
        self.assertFalse(intro.can_offer(m,25,100))
        self.assertFalse(intro.can_offer(m,float("nan"),1800))
        self.assertFalse(intro.can_offer(None,25,1800))

    def test_child_cannot_edit(self):
        self.assertFalse(parental.child_route("intro_edit"))

    def _player(self, child=False, sample=(30,1800), setting="true", popup="true", fullscreen=True):
        tree=ast.parse((ROOT/"service.py").read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="Player")
        nodes=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in ("tick_intro","_dispose_intro","_close_intro_dialog")]
        calls=[]
        props={}
        class Dialog:
            closed=False
            accepted=False
            shown=False
            def __init__(self, *args): pass
            def show(self): self.shown=True
            def cancel(self): self.closed=True;self.accepted=False
        module=types.ModuleType("resources.lib.intro_dialog")
        module.IntroDialog=Dialog
        from unittest.mock import patch
        context=patch.dict(sys.modules,{"resources.lib.intro_dialog":module})
        context.start();self.addCleanup(context.stop)
        window=types.SimpleNamespace(setProperty=lambda k,v:props.__setitem__(k,v),
            getProperty=lambda k:props.get(k,""),clearProperty=lambda k:props.pop(k,None))
        p=types.SimpleNamespace(intro_marker={"start":25,"end":75}, resume_target=0,
          _video_sample=lambda:sample, viewer_current=lambda:True, viewer_is_child=lambda:child,
          viewer=profiles.MAIN, owned_key="stream-hash", seekTime=lambda pos:calls.append(pos),
          intro_dialog=None,intro_shown=False,intro_session=None,session=1,next_dialog=None,next_launch=None,
          series_skip=True, credits_shown=False, skip_kind=None, next_item=None, intro_attempts=0, credits_attempts=0)
        ns=dict(intro_osd=osd,xbmcgui=types.SimpleNamespace(Window=lambda _:window),
                ADDON=types.SimpleNamespace(getSetting=lambda k:popup if k=="intro_small_dialog" else setting),
                xbmc=types.SimpleNamespace(getCondVisibility=lambda c: fullscreen if c=="Window.IsActive(fullscreenvideo)" else False,
                                          log=lambda *a:None, LOGWARNING=1))
        exec(compile(ast.Module(body=nodes,type_ignores=[]),"service.py","exec"),ns)
        p._close_intro_dialog=lambda:ns["_close_intro_dialog"](p)
        p._dispose_intro=lambda:ns["_dispose_intro"](p)
        return p,calls,props,lambda:ns["tick_intro"](p)

    def test_service_does_not_seek_without_user_and_publishes_range(self):
        p,calls,props,tick=self._player()
        tick()
        self.assertEqual(calls,[])
        self.assertEqual(props[osd.RANGE],"1.388889,4.166667")
        self.assertEqual(props[osd.AVAILABLE],"true")
        self.assertTrue(p.intro_dialog.shown)
        p._dispose_intro()
        self.assertEqual(props,{})

    def test_outside_intro_retains_markers_but_disables_skip(self):
        p,calls,props,tick=self._player(sample=(90,1800));tick()
        self.assertEqual(calls,[])
        self.assertEqual(props[osd.AVAILABLE],"false")
        self.assertIn(osd.RANGE,props)

    def test_child_no_markers(self):
        p,calls,props,tick=self._player(child=True);tick()
        self.assertEqual(props,{})

    def test_disabled_no_markers(self):
        p,calls,props,tick=self._player(setting="false");tick()
        self.assertEqual(props,{})

    def test_resume_clears_markers(self):
        p,calls,props,tick=self._player();tick();p.resume_target=100;tick()
        self.assertEqual(props,{})

    def test_one_click_seeks_once(self):
        p,calls,props,tick=self._player()
        tick()
        p.intro_dialog.accepted=True
        p.intro_dialog.closed=True
        tick();tick()
        self.assertEqual(calls,[75.0])
        self.assertIsNone(p.intro_dialog)

    def test_back_dismisses_without_seek(self):
        p,calls,props,tick=self._player()
        tick();p.intro_dialog.cancel();tick();tick()
        self.assertEqual(calls,[])
        self.assertIsNone(p.intro_dialog)

    def test_expired_dialog_does_not_seek(self):
        p,calls,props,tick=self._player()
        tick();d=p.intro_dialog
        d.accepted=True;d.closed=True
        p._video_sample=lambda:(75,1800)
        tick()
        self.assertEqual(calls,[])
        self.assertIsNone(p.intro_dialog)

    def test_stale_session_does_not_seek(self):
        p,calls,props,tick=self._player()
        tick();p.intro_dialog.accepted=True;p.intro_dialog.closed=True
        p.session+=1;tick()
        self.assertEqual(calls,[])

    def test_popup_off_preserves_markers(self):
        p,calls,props,tick=self._player(popup="false")
        tick()
        self.assertIn(osd.RANGE,props)
        self.assertIsNone(p.intro_dialog)

    def test_no_new_popup_outside_fullscreen(self):
        p,calls,props,tick=self._player(fullscreen=False);tick()
        self.assertIsNone(p.intro_dialog)
        self.assertIn(osd.RANGE,props)

    def test_next_episode_dialog_excludes_intro(self):
        p,calls,props,tick=self._player();p.next_dialog=object();tick()
        self.assertIsNone(p.intro_dialog)

    def test_no_popup_when_profile_changes(self):
        p,calls,props,tick=self._player();tick()
        p.viewer_current=lambda:False;tick()
        self.assertIsNone(p.intro_dialog)
        self.assertEqual(props,{})

    def test_target_requires_matching_live_session(self):
        record=osd.data({"start":25,"end":75},30,1800,"main","hash",now=100)
        self.assertEqual(osd.target(record,"main","hash",30,1800,now=101),75)
        for viewer,key,pos,total,now in [("other","hash",30,1800,101),("main","bad",30,1800,101),
                ("main","hash",80,1800,101),("main","hash",24,1800,101),
                ("main","hash",30,100,101),("main","hash",30,1800,105)]:
            self.assertIsNone(osd.target(record,viewer,key,pos,total,now))
        self.assertIsNone(osd.target({},"main","hash",30,1800,101))

    def test_child_cannot_skip(self):
        self.assertFalse(parental.child_route("intro_skip"))

    def test_invalid_range(self):
        self.assertEqual(osd.range_text({"start":25,"end":75},100),"")
        self.assertEqual(osd.range_text({"start":25,"end":75},float("nan")),"")

    def test_skin_fragment_and_shortcut(self):
        import xml.etree.ElementTree as ET
        directory=ROOT/"resources"/"skin-integration"
        root=ET.parse(directory/"estuary-intro-range.xml").getroot()
        self.assertEqual(root.attrib["type"],"ranges")
        self.assertEqual(root.findtext("info"),"Window(Home).Property("+osd.RANGE+")")
        keymap=ET.parse(directory/"hlemist-intro-keymap.xml").getroot()
        self.assertIn("action=intro_skip",keymap.findtext("FullscreenVideo/keyboard/f8"))

    def _actual_dialog(self):
        import importlib.util
        from unittest.mock import patch
        class Window:
            def __init__(self):self.focus=None;self.controls=[];self.was_closed=False
            def addControl(self,c):self.controls.append(c)
            def setFocus(self,c):self.focus=c
            def getFocusId(self):return self.focus.getId()
            def close(self):self.was_closed=True
        class Control:
            def __init__(self,*args,**kwargs):self.args=args;self.kwargs=kwargs
            def getId(self):return id(self)
        players=[]
        def stop():players.append("stop")
        def pause():players.append("pause")
        modules={"xbmc":types.SimpleNamespace(Player=lambda:types.SimpleNamespace(stop=stop,pause=pause)),
                 "xbmcgui":types.SimpleNamespace(WindowDialog=Window,ControlImage=Control,ControlButton=Control),
                 "xbmcaddon":types.SimpleNamespace(Addon=lambda *_:types.SimpleNamespace(getAddonInfo=lambda _:str(ROOT)))}
        c=patch.dict(sys.modules,modules);c.start();self.addCleanup(c.stop)
        spec=importlib.util.spec_from_file_location("dialog_test",ROOT/"resources/lib/intro_dialog.py")
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        return mod.IntroDialog(),players

    def test_dialog_single_action_touch_and_geometry(self):
        d,players=self._actual_dialog()
        self.assertEqual(len(d.controls),2)
        self.assertLess(d.skip.args[2],320)
        self.assertIn("Přeskočit intro",d.skip.args[4])
        d.onClick(d.skip_id)
        self.assertTrue(d.accepted and d.closed and d.was_closed)

    def test_dialog_remote_ok_and_back(self):
        d,players=self._actual_dialog()
        d.onAction(types.SimpleNamespace(getId=lambda:7))
        self.assertTrue(d.accepted and d.closed)
        d,players=self._actual_dialog()
        d.onAction(types.SimpleNamespace(getId=lambda:92))
        self.assertFalse(d.accepted)
        self.assertTrue(d.closed)

    def test_dialog_pause_stop(self):
        d,players=self._actual_dialog()
        d.onAction(types.SimpleNamespace(getId=lambda:12))
        self.assertFalse(d.closed)
        d.onAction(types.SimpleNamespace(getId=lambda:13))
        self.assertTrue(d.closed)
        self.assertFalse(d.accepted)
        self.assertEqual(players,["pause","stop"])

    def test_last_episode_receives_identity(self):
        sys.modules["xbmcgui"]=types.SimpleNamespace()
        from resources.lib import playback
        class Win:
            raw=""
            def setProperty(self,k,v):self.raw=v
            def getProperty(self,k):return self.raw
            def clearProperty(self,k):self.raw=""
        w=Win();playback.xbmcgui=types.SimpleNamespace(Window=lambda _:w)
        playback.arm_language_selection("https://example.invalid/x",{"section":"series","show_tmdb_id":"12","season":2,"episode":5},profiles.MAIN)
        t=playback.claim_playback("https://example.invalid/x")
        self.assertEqual(t["episode"]["season"],2)
        self.assertEqual(t["episode"]["episode"],5)
        self.assertNotIn("next_q",t["episode"])

    def test_next_lead_one_minute(self):
        tree=ast.parse((ROOT/"service.py").read_text())
        n=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="NEXT_LEAD_SECONDS" for t in n.targets))
        self.assertEqual(ast.literal_eval(n.value),60)

if __name__=="__main__":
    unittest.main()
