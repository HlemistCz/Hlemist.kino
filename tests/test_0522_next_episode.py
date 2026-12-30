"""Reproductions of the next-episode and service regressions found after 0.5.2.
Only synthetic Kodi objects and catalogue fixtures, no provider/media access.
"""
import ast
import json
import pathlib
import sys
import tempfile
import types
import unittest
import urllib.parse
from unittest.mock import Mock, patch

ROOT=pathlib.Path(sys.argv.pop(1)).resolve()
sys.path.insert(0,str(ROOT))
SERVICE=ast.parse((ROOT/"service.py").read_text())
DEFAULT=ast.parse((ROOT/"default.py").read_text())
sys.modules.setdefault("xbmcgui",types.ModuleType("xbmcgui"))
from resources.lib import playback

def extract(tree,name,ns):
    ns.setdefault("_marked",lambda label,row:label)
    n=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[n],type_ignores=[]),"<fixture>","exec"),ns)
    return ns[name]


class PopupTests(unittest.TestCase):
    def setUp(self):
        self.now=100.0
        self.sample=(950,1000)
        self.episode={"next_q":"Fixture S01E02","next_name":"Fixture E02"}
        self.playing=True
        self.attempts=[]
        self.p=types.SimpleNamespace(viewer_current=lambda:True,viewer_is_child=lambda:False,
              next_launch=None,next_completed_key=None,intro_dialog=None,next_item=self.episode,next_dialog=None,
              next_dialog_session=None,session=1,next_prompt_shown=False,next_attempts=0,next_retry_at=0,
              _video_sample=lambda:self.sample,owned_key="fixture",isPlaying=lambda:self.playing,
              getPlayingFile=lambda:"fixture",stop=Mock(),open_next_episode=Mock())
        def dispose(cancel=True):
            old,self.p.next_dialog=self.p.next_dialog,None
            self.p.next_dialog_session=None
            if old and cancel and not old.closed: old.cancel()
            return old
        self.p._dispose_dialog=dispose
        self.ns={"ADDON":Mock(getSetting=lambda k:"true"),"time":types.SimpleNamespace(monotonic=lambda:self.now),
           "NEXT_DIALOG_MAX_ATTEMPTS":3,"NEXT_DIALOG_RETRY_SECONDS":1.0,"NEXT_SWITCH_TIMEOUT":15,"NEXT_LEAD_SECONDS":60,
           "xbmc":Mock(LOGINFO=1,LOGWARNING=2,getCondVisibility=lambda *a:False),
           "xbmcgui":Mock(),"playback":types.SimpleNamespace(media_key=lambda x:x)}
        self.tick=extract(SERVICE,"tick_next_episode",self.ns)
        self.mod=types.ModuleType("resources.lib.next_episode_dialog")
        self.ctx=patch.dict(sys.modules,{"resources.lib.next_episode_dialog":self.mod})
        self.ctx.start();self.addCleanup(self.ctx.stop)

    def dialog(self, show_error=False):
        d=types.SimpleNamespace(closed=False,accepted=False,episode=None,
                                show=Mock(side_effect=RuntimeError("fixture") if show_error else None))
        def cancel(): d.closed=True
        d.cancel=Mock(side_effect=cancel)
        return d

    def test_constructor_transient_failure_retries_after_delay(self):
        good=self.dialog()
        self.mod.NextEpisodeDialog=Mock(side_effect=[RuntimeError("fixture"),good])
        self.tick(self.p)
        self.assertFalse(self.p.next_prompt_shown)
        self.tick(self.p)
        self.assertEqual(self.mod.NextEpisodeDialog.call_count,1)
        self.now+=1.1;self.tick(self.p)
        self.assertTrue(self.p.next_prompt_shown);self.assertIs(self.p.next_dialog,good)
        good.show.assert_called_once()

    def test_show_failure_retries_bounded(self):
        self.mod.NextEpisodeDialog=Mock(side_effect=lambda *a,**k:self.dialog(show_error=True))
        for _ in range(8):
            self.tick(self.p);self.now+=2
        self.assertEqual(self.mod.NextEpisodeDialog.call_count,3)
        self.assertFalse(self.p.next_prompt_shown)
        self.assertIsNone(self.p.next_dialog)

    def test_buffering_sample_loss_can_rearm_same_episode(self):
        first,second=self.dialog(),self.dialog()
        self.mod.NextEpisodeDialog=Mock(side_effect=[first,second])
        self.tick(self.p);self.sample=None;self.tick(self.p)
        self.assertIsNone(self.p.next_dialog);self.assertFalse(self.p.next_prompt_shown)
        self.sample=(955,1000);self.now+=1.1;self.tick(self.p)
        self.assertIs(self.p.next_dialog,second)
        second.show.assert_called_once()

    def test_explicit_no_never_reopens_same_session(self):
        d=self.dialog();self.mod.NextEpisodeDialog=Mock(return_value=d)
        self.tick(self.p);d.closed=True;d.accepted=False;self.tick(self.p)
        self.now+=10;self.tick(self.p)
        self.assertTrue(self.p.next_prompt_shown);self.assertEqual(self.mod.NextEpisodeDialog.call_count,1)
        self.p.stop.assert_not_called()

    def test_seek_back_rearms_unanswered_popup(self):
        first,second=self.dialog(),self.dialog();self.mod.NextEpisodeDialog=Mock(side_effect=[first,second])
        self.tick(self.p);self.sample=(100,1000);self.tick(self.p)
        self.assertFalse(self.p.next_prompt_shown);self.assertEqual(self.p.next_attempts,0)
        self.sample=(950,1000);self.now+=1;self.tick(self.p)
        self.assertIs(self.p.next_dialog,second)

    def test_stale_yes_after_stream_loss_never_navigates(self):
        d=self.dialog();self.mod.NextEpisodeDialog=Mock(return_value=d)
        self.tick(self.p);d.closed=True;d.accepted=True
        self.playing=False;self.p.owned_key=None;self.p.next_item=None
        self.tick(self.p);self.now+=5;self.tick(self.p)
        self.p.stop.assert_not_called();self.p.open_next_episode.assert_not_called()
        self.assertIsNone(self.p.next_launch)

    def test_no_popup_when_no_successor_or_not_in_window(self):
        self.mod.NextEpisodeDialog=Mock(return_value=self.dialog())
        self.p.next_item=None;self.tick(self.p)
        self.p.next_item=self.episode;self.sample=(100,1000);self.tick(self.p)
        self.sample=(79,80);self.p.next_item=self.episode;self.tick(self.p)
        self.mod.NextEpisodeDialog.assert_not_called()


    def actual_dialog(self):
        import importlib.util
        class Control:
            def __init__(self,*args,**kwargs): self.control_id=id(self)
            def getId(self): return self.control_id
            def controlRight(self,other): self.right=other
            def controlLeft(self,other): self.left=other
        class Window:
            def __init__(self): self.focus=None; self.closes=0
            def addControl(self,control): pass
            def setFocus(self,control): self.focus=control
            def getFocusId(self): return self.focus.getId()
            def close(self): self.closes+=1
            def show(self): pass
        gui=types.SimpleNamespace(WindowDialog=Window,ControlImage=Control,ControlLabel=Control,ControlButton=Control)
        addon=types.SimpleNamespace(Addon=lambda *_:types.SimpleNamespace(getAddonInfo=lambda _:str(ROOT)))
        with patch.dict(sys.modules,{"xbmcgui":gui,"xbmcaddon":addon}):
            spec=importlib.util.spec_from_file_location("actual_next_dialog",ROOT/"resources/lib/next_episode_dialog.py")
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        return mod.NextEpisodeDialog

    def test_actual_remote_yes_stops_then_navigates_to_exact_next_sources(self):
        self.episode.update(next_season="1",next_episode="2",show_tmdb_id="42",
                            next_name="Fixture (E02), český",show_name="Fixture")
        self.mod.NextEpisodeDialog=self.actual_dialog()
        self.p.viewer="main"
        self.ns["urllib"]=urllib
        self.p.open_next_episode=lambda item:extract(SERVICE,"open_next_episode",self.ns)(self.p,item)
        self.p.stop=Mock(side_effect=lambda:setattr(self,"playing",False))
        self.tick(self.p)
        dialog=self.p.next_dialog
        self.assertEqual(dialog.getFocusId(),dialog.no_id)
        dialog.setFocus(dialog.no.left)
        dialog.onAction(types.SimpleNamespace(getId=lambda:7))
        self.assertTrue(dialog.accepted and dialog.closed)
        # Native callback may arrive twice: acceptance remains one-shot.
        dialog.onControl(dialog.yes)
        self.assertEqual(dialog.closes,1)
        self.tick(self.p)
        self.p.stop.assert_called_once()
        self.now+=1
        self.tick(self.p)
        self.ns["xbmc"].executebuiltin.assert_called_once()
        command=self.ns["xbmc"].executebuiltin.call_args.args[0]
        self.assertTrue(command.startswith('ActivateWindow(Videos,"plugin://plugin.video.hlemistkino/?'))
        self.assertTrue(command.endswith('",return)'))
        query=urllib.parse.parse_qs(command.split("?",1)[1].split('",return)',1)[0])
        self.assertEqual(query["action"],["search"])
        self.assertEqual(query["files"],["1"])
        self.assertEqual(query["next_transition"],["1"])
        self.assertEqual(query["name"],["Fixture (E02), český"])
        self.assertEqual(query["season"],["1"]);self.assertEqual(query["episode"],["2"])
        self.assertEqual(query["show_tmdb_id"],["42"])
        self.now+=1;self.tick(self.p)
        self.ns["xbmc"].executebuiltin.assert_called_once()

    def test_active_video_window_retry_once(self):
        self.p.viewer="main"
        self.playing=False
        self.ns["urllib"]=urllib
        kodi=self.ns["xbmc"]
        kodi.getCondVisibility=lambda key:key=="Window.IsActive(videos)"
        extract(SERVICE,"open_next_episode",self.ns)(self.p,self.episode)
        self.assertTrue(kodi.executebuiltin.call_args.args[0].startswith("Container.Update("))
        verify=extract(SERVICE,"verify_navigation",self.ns)
        for t in (104,110,120):
            self.now=t
            verify(self.p)
        self.assertEqual(kodi.executebuiltin.call_count,2)
        self.ns["xbmcgui"].Dialog().notification.assert_called_once()

    def test_ack_and_changed_profile_prevent_retry(self):
        self.playing=False
        verify=extract(SERVICE,"verify_navigation",self.ns)
        self.ns["xbmc"].getCondVisibility=lambda k:True
        for ticket,current in (("x",True),("y",False)):
            self.p.viewer_current=lambda:current
            self.ns["xbmcgui"].Window().getProperty.return_value="x"
            self.p.navigation_check=(1,ticket,"url",0,False)
            verify(self.p)
        self.ns["xbmc"].executebuiltin.assert_not_called()

    def test_empty_sources_recovery(self):
        folder=Mock()
        extract(DEFAULT,"episode_choices",dict(add_info=Mock(),add_folder=folder))(
            dict(section="series",files="1",season="2",episode="3",show_tmdb_id="42",q="Show S02E03",fl="dub"))
        retry,episodes=folder.call_args_list
        self.assertEqual((retry.kwargs["q"],retry.kwargs["fl"]),("Show S02E03",""))
        self.assertEqual((episodes.kwargs["tmdb_id"],episodes.kwargs["season"]),("42","2"))

    def test_actual_remote_no_and_mouse_no_do_not_stop(self):
        self.mod.NextEpisodeDialog=self.actual_dialog()
        self.tick(self.p)
        dialog=self.p.next_dialog
        dialog.onAction(types.SimpleNamespace(getId=lambda:7))
        self.assertFalse(dialog.accepted)
        self.tick(self.p)
        self.p.stop.assert_not_called()

    def test_actual_click_acceptance_survives_notification_exception(self):
        self.mod.NextEpisodeDialog=self.actual_dialog()
        self.ns["xbmcgui"].Dialog.return_value.notification.side_effect=RuntimeError("fixture")
        self.p.stop=Mock(side_effect=lambda:setattr(self,"playing",False))
        self.tick(self.p)
        dialog=self.p.next_dialog
        dialog.onControl(types.SimpleNamespace(getId=lambda:dialog.yes_id))
        self.assertTrue(dialog.accepted)
        self.tick(self.p)
        self.p.stop.assert_called_once()
        self.now+=1;self.tick(self.p)
        self.p.open_next_episode.assert_called_once_with(self.episode)


class MetadataTests(unittest.TestCase):
    def test_resolved_search_successor_survives_direct_files_and_filter(self):
        dirs=[]
        class Li:
            def __init__(self,**k): pass
            def setArt(self,*a): pass
            def setProperty(self,*a): pass
            def addContextMenuItems(self,*a): pass
        meta={"season":"1","episode":"2","show_tmdb_id":"55","next_q":"Fixture S01E03",
              "next_name":"Fixture E03","next_season":"1","next_episode":"3","next_status":"known"}
        provider=types.ModuleType("resources.lib.providers");provider.size_bytes=lambda v:0
        ns={"_episode_play_metadata":lambda p:dict(meta),"ADDON":types.SimpleNamespace(getSetting=lambda k:"",setSetting=lambda *a:None),
            "search_all":lambda *a,**k:([{"name":"synthetic","url":"fixture"}],[],None),
            "is_playable":lambda i:True,"load_probe_cache":lambda:{},"_probe_cache_key":lambda u:u,"_lang_classes":lambda i:[],
            "remember_language_news":lambda *a:None,"_NEWS_LANG":{},"atomic_json":lambda *a:None,
            "_search_cache_path":lambda:"fixture","_filename_year":lambda n:"","_QRANK":{},"_FILTER_LANG":{},
            "xbmcplugin":types.SimpleNamespace(addDirectoryItem=lambda h,route,li,isfolder:dirs.append(route),setContent=lambda *a:None),
            "xbmcgui":types.SimpleNamespace(ListItem=Li),"HANDLE":7,"url_for":lambda **p:p,"set_info":lambda *a:None,
            "language_badge":lambda item:"CZ", "fmt_size":lambda *a:"", "fmt_duration":lambda *a:"",
            "estimated_bitrate":lambda *a:"", "duration_seconds":lambda *a:0,
            "parental":types.SimpleNamespace(source_allowed=lambda url:False), "_offer_subtitles_for_film":lambda *a:False}
        with patch.dict(sys.modules,{"resources.lib.providers":provider}):
            ns["menu_art"] = Mock()
            extract(DEFAULT,"show_search",ns)(dict(action="search",section="series",q="Fixture S01E02",show_tmdb_id="55",season="1",episode="2"))
        route=next(x for x in dirs if x.get("action")=="play")
        self.assertEqual(route["next_q"],meta["next_q"])
        self.assertEqual(route["next_episode"],"3")
        self.assertEqual(route["next_status"],"known")
        filt=next(x for x in dirs if x.get("action")=="result_filter")
        self.assertEqual(filt["next_q"],meta["next_q"])
        self.assertEqual(filt["files"],"1")
        self.assertNotIn("search",[x.get("action") for x in dirs])

    def test_confirmed_no_successor_clears_previous_but_unknown_preserves_it(self):
        ns={"_EPISODE_TEXT":("show_tmdb_id","show_name","search_name","show_year","year","original_title","next_q","next_name"),
            "_EPISODE_NUMBERS":("season","episode","next_season","next_episode")}
        ident=extract(DEFAULT,"_episode_identity",ns)
        old={"section":"series","next_q":"Fixture S01E02","next_name":"Next","next_episode":"2"}
        new={"section":"series","next_status":"none","next_episode":"0"}
        merged=ident(old);merged.update(ident(new))
        self.assertEqual(merged["next_q"],"")
        self.assertEqual(merged["next_episode"],"0")
        for uncertain in ({"section":"series"},{"section":"series","next_status":"unknown","next_episode":"0","next_q":""}):
            merged=ident(old);merged.update(ident(uncertain))
            self.assertEqual(merged["next_q"],"Fixture S01E02")
            self.assertEqual(merged["next_episode"],"2")

    def test_lookup_known_then_failure_then_confirmed_final(self):
        ns={"get_tv_season":Mock(return_value={"episodes":[{"episode_number":2},{"episode_number":3,"name":"Fixture E03"}]}),
            "get_tv_show":Mock(return_value={"seasons":[{"season_number":1,"episode_count":3},{"season_number":2,"episode_count":0}]}),
            "tmdb_key":lambda:"fixture","xbmc":Mock(LOGDEBUG=1),"safe_error":lambda e:type(e).__name__}
        f=extract(DEFAULT,"_episode_play_metadata",ns)
        q={"section":"series","show_tmdb_id":"55","show_name":"Fixture","search_name":"Fixture","season":"1","episode":"2"}
        data=f(q)
        self.assertEqual(data["next_status"],"known")
        self.assertEqual(data["next_q"],"Fixture S01E03")
        ns["get_tv_season"].side_effect=RuntimeError("metadata unavailable")
        self.assertEqual(f(dict(q,**data))["next_q"],"Fixture S01E03")
        ns["get_tv_season"].side_effect=None
        ns["get_tv_season"].return_value={"episodes":[{"episode_number":2}]}
        ns["get_tv_show"].side_effect=RuntimeError("metadata unavailable")
        self.assertEqual(f(q)["next_status"],"unknown")
        ns["get_tv_show"].side_effect=None
        final=f(dict(q,**data))
        self.assertEqual(final["next_status"],"none")
        self.assertEqual(final["next_q"],"")
        self.assertEqual(final["next_episode"],"0")

    def test_history_replay_identity_and_search_again(self):
        first={"section":"series","q":"Fixture S01E01","name":"Fixture E01","src":"fixture",
               "show_tmdb_id":"55","season":"1","episode":"1","next_q":"Fixture S01E02","next_episode":"2"}
        different=dict(first,episode="2",q="Fixture S01E02",next_q="Fixture S01E03",position=22)
        routes=[]
        def url_for(**q):routes.append(q);return "plugin://fixture/"
        ns={"load_watched":lambda:[first],"load_completed":lambda:[first],"load_progress":lambda:[different],
             "xbmcgui":Mock(ListItem=Mock()),"xbmcplugin":Mock(),"HANDLE":1,"set_info":Mock(),
             "url_for":url_for,"time":__import__("time"),"rating_offer":Mock(),
             "fmt_duration":lambda n:str(n),"_safe_history_seconds":lambda n:int(n),
             "_EPISODE_TEXT":("show_tmdb_id","show_name","search_name","show_year","year","original_title","next_q","next_name"),
             "_EPISODE_NUMBERS":("season","episode","next_season","next_episode"),
             "urllib":urllib,"playback":playback}
        extract(DEFAULT,"_episode_identity",ns);extract(DEFAULT,"_replay_params",ns)
        extract(DEFAULT,"show_watched",ns)("series")
        again=next(r for r in routes if r.get("action")=="search")
        replay=next(r for r in routes if r.get("action")=="play")
        self.assertEqual(again["episode"],"1")
        self.assertEqual(again["show_tmdb_id"],"55")
        self.assertEqual(replay["episode"],"1")
        self.assertEqual(replay["next_q"],"Fixture S01E02")


    def test_search_history_keeps_verified_episode_identity(self):
        from resources.lib import profile_rows
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=pathlib.Path(tmp.name)/"history.json"
        ns={"_EPISODE_TEXT":("show_tmdb_id","show_name","search_name","show_year","year","original_title","next_q","next_name"),
            "_EPISODE_NUMBERS":("season","episode","next_season","next_episode"),
            "load_history":lambda:profile_rows.read(path),"profile_rows":profile_rows,"_hist_path":lambda:path,
            "xbmc":Mock(),"safe_error":lambda e:type(e).__name__}
        extract(DEFAULT,"_episode_identity",ns)
        f=extract(DEFAULT,"add_history",ns)
        f("Fixture S01E02","series","Fixture E02",{"show_tmdb_id":"55","season":"1","episode":"2","next_q":"Fixture S01E03","next_episode":"3","next_status":"known"})
        self.assertEqual(len(profile_rows.read(path)),1)
        added=[];ns["add_folder"]=lambda label,**q:added.append(q)
        extract(DEFAULT,"show_history",ns)("series")
        self.assertEqual(added[0]["episode"],"2")
        self.assertEqual(added[0]["show_tmdb_id"],"55")
        self.assertEqual(added[0]["next_q"],"Fixture S01E03")

class LifecycleTests(unittest.TestCase):
    def test_malformed_progress_rows_do_not_escape_to_player(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"progress.json"
            p.write_text(json.dumps([{"valid":"row"},"malformed"]))
            ns={"profiles":Mock(personal_path=lambda *a:p),"PROFILE":d,"json":json}
            load=extract(SERVICE,"load_items",ns)
            self.assertEqual(load("main"),[])
            self.assertEqual(json.loads(p.read_text()),[{"valid":"row"},"malformed"])

    def test_service_ticks_survive_attach_capture_retry_failures(self):
        player=Mock()
        player.isPlaying.return_value=True;player.owned_key=None
        player.attach_current.side_effect=[RuntimeError("fixture"),None]
        player.capture.side_effect=[RuntimeError("fixture"),None,None]
        player.retry_pending.side_effect=[RuntimeError("fixture"),None]
        monitor=Mock();monitor.abortRequested.return_value=False;monitor.waitForAbort.side_effect=[False,True]
        kodi=Mock(Monitor=lambda:monitor)
        news=types.ModuleType("news_service");news.run=lambda:None
        runtime=Mock();runtime.is_busy.return_value=False;updater=Mock()
        ns={"Player":lambda:player,"xbmc":kodi,"PROFILE":"/fixture"}
        with patch.dict(sys.modules,{"news_service":news}),patch("resources.lib.offline_service.OfflineRuntime",return_value=runtime),patch("resources.lib.startup_update.StartupUpdate",return_value=updater):
            extract(SERVICE,"run",ns)()
        self.assertEqual(player.tick_next_episode.call_count,2)
        self.assertEqual(player.retry_pending.call_count,2)
        runtime.close.assert_called_once()

    def test_stop_callback_disposes_dialog_and_keeps_confirmed_next_launch(self):
        launch=(1,110,101,{"next_q":"Fixture E02"})
        p=types.SimpleNamespace(_dispose_intro=Mock(),_dispose_dialog=Mock(),capture=Mock(return_value={}),
            pending_rating=None,queue_rating=Mock(),next_completed_key=(1,"owned"),next_launch=launch,
            retry_item=None,last_owned_sample=None,next_item={},owned_key="owned")
        ns={"xbmc":Mock(LOGWARNING=2)}
        extract(SERVICE,"onPlayBackStopped",ns)(p)
        p._dispose_dialog.assert_called_once()
        self.assertEqual(p.next_launch,launch)
        p.queue_rating.assert_not_called()

    def test_error_callback_drops_unprocessed_accepted_dialog(self):
        dialog=types.SimpleNamespace(closed=True,accepted=True,episode={"next_q":"Fixture E02"})
        p=types.SimpleNamespace(_dispose_intro=Mock(),capture=Mock(),pending_rating=None,
            next_dialog=dialog,next_item={"next_q":"Fixture E02"},owned_key="fixture",
            next_launch=None,last_owned_sample=None,viewer="main",viewer_is_child=lambda:False,
            viewer_current=lambda:True,session=1,next_dialog_session=1,intro_dialog=None,
            retry_history={},_video_sample=lambda:None,open_next_episode=Mock())
        def dispose(*a,**k):
            old,p.next_dialog=p.next_dialog,None
            return old
        p._dispose_dialog=dispose
        ns={"xbmc":Mock(LOGWARNING=2),"xbmcgui":Mock(),"load_items":lambda *_:[],
            "ADDON":Mock(getSetting=lambda k:"true")}
        extract(SERVICE,"onPlayBackError",ns)(p)
        self.assertIsNone(p.next_dialog)
        self.assertIsNone(p.next_item)
        extract(SERVICE,"tick_next_episode",ns)(p)
        self.assertIsNone(p.next_launch)
        p.open_next_episode.assert_not_called()


if __name__=="__main__":unittest.main(verbosity=2)
