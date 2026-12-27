"""Offline UI/profile integration on synthetic Kodi mocks, no network/video."""
import ast
import tempfile
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, urlsplit
import pathlib
import sys
import types
import unittest
from unittest.mock import Mock, patch, patch

ROOT = pathlib.Path(sys.argv.pop(1) if len(sys.argv)>1 else "source/plugin.video.hlemistkino").resolve()
sys.path.insert(0,str(ROOT))

xbmc=types.ModuleType("xbmc")
xbmc.executebuiltin=Mock()
xbmc.log=Mock()
xbmc.LOGWARNING=2
xbmc.Monitor=lambda:types.SimpleNamespace(abortRequested=lambda:False)
xbmcgui=types.ModuleType("xbmcgui")
xbmcgui.Dialog=Mock()
xbmcgui.DialogProgress=Mock()
xbmcgui.ListItem=Mock()
xbmcplugin=types.ModuleType("xbmcplugin")
xbmcplugin.addDirectoryItem=Mock()
xbmcplugin.setResolvedUrl=Mock()
xbmcplugin.setContent=Mock()
xbmcplugin.endOfDirectory=Mock()
xbmcvfs=types.ModuleType("xbmcvfs")
xbmcvfs.translatePath=lambda path:path
sys.modules.update(xbmc=xbmc,xbmcgui=xbmcgui,xbmcplugin=xbmcplugin,xbmcvfs=xbmcvfs)
from resources.lib.offline_ui import OfflineUI
from resources.lib.offline_store import OfflineError, DownloadCancelled
from resources.lib import parental, profiles, kodi_export

TREE=ast.parse((ROOT/"default.py").read_text())

def fn(name,ns):
    node=next(n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name==name)
    exec(compile(ast.Module(body=[node],type_ignores=[]),"<fixture>","exec"),ns)
    return ns[name]


class UI(unittest.TestCase):
    def setUp(self):
        for m in (xbmc.executebuiltin,xbmc.log,xbmcplugin.addDirectoryItem,xbmcplugin.setResolvedUrl,
                  xbmcplugin.setContent,xbmcplugin.endOfDirectory,xbmcgui.ListItem):
            m.reset_mock()
        self.dialog=Mock()
        self.dialog.yesno.return_value=True
        xbmcgui.Dialog.return_value=self.dialog
        self.progress=Mock()
        self.progress.iscanceled.return_value=False
        xbmcgui.DialogProgress.return_value=self.progress
        self.store=Mock(manifest_path="/fixture/offline-index.json")
        self.store.storage.return_value="/fixture"
        self.store.free_bytes.return_value=1024**3
        self.rows=[]
        self.store.entries.side_effect=lambda kind:self.rows.copy()
        self.folders=[]
        self.info=[]
        self.current=Mock(return_value=True)
        self.queue=Mock()
        self.queue.jobs.return_value=[]
        self.queue.enqueue.return_value={"id":"job","state":"queued"}
        self.library=Mock()
        self.library.metadata.return_value={"title":"","plot":"","year":"","poster":""}
        self.library.position.return_value=(0,0)
        self.library.arm.return_value=("/fixture/record.mp4",0)
        self.ui=OfflineUI(1,lambda **q:q,
                 lambda label,**q:self.folders.append((label,q)),
                 lambda *a:self.info.append(a),Mock(),self.store,"/fixture",self.current,self.queue,self.library)
        self.entry={"id":"record","title":"Vlastní test","path":"/fixture/record.mp4",
                    "available":True,"size":128,"kind":"movies","created":1}

    def test_menu_contains_both_kinds_and_explicit_sources(self):
        self.assertTrue(self.ui.dispatch("offline_menu",{}))
        self.assertEqual([x[1].get("kind") for x in self.folders[:2]],["movies","series"])
        routes=[x.args[1] for x in xbmcplugin.addDirectoryItem.call_args_list]
        self.assertEqual([r["source"] for r in routes if r["action"]=="offline_download"],["url","file"])

    def test_movie_list_routes_by_record_id_never_path(self):
        self.rows=[self.entry]
        self.assertTrue(self.ui.dispatch("offline_list",{"kind":"movies","path":"bad"}))
        route=xbmcplugin.addDirectoryItem.call_args.args[1]
        self.assertEqual(route,{"action":"offline_play","id":"record"})
        self.store.entries.assert_called_once_with("movies")

    def test_series_group_season_episode_navigation(self):
        self.rows=[dict(self.entry,kind="series",series_title="Můj seriál",season=2,episode=3)]
        self.ui.list({"kind":"series"})
        self.assertEqual(self.folders[0][1]["show"],"Můj seriál")
        self.folders.clear()
        self.ui.list({"kind":"series","show":"Můj seriál"})
        self.assertEqual(self.folders[0][1]["season"],"2")
        self.ui.list({"kind":"series","show":"Můj seriál","season":"2"})
        self.assertEqual(xbmcplugin.addDirectoryItem.call_args.args[1]["id"],"record")

    def test_play_resolves_only_record_from_active_store(self):
        self.store.get.return_value=self.entry
        self.assertIsNone(self.ui.dispatch("offline_play",{"id":"record","path":"/forged.mp4"}))
        xbmcgui.ListItem.assert_called_with(path="/fixture/record.mp4")
        xbmcplugin.setResolvedUrl.assert_called_once()
        self.assertTrue(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_missing_usb_and_unknown_record_fail_closed(self):
        for row in (None,dict(self.entry,available=False)):
            self.store.get.return_value=row
            xbmcplugin.setResolvedUrl.reset_mock()
            self.ui.dispatch("offline_play",{"id":"record"})
            self.assertFalse(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_explicit_delete_confirmation_and_missing_disk(self):
        self.store.get.return_value=self.entry
        self.dialog.yesno.return_value=False
        self.ui.dispatch("offline_remove",{"id":"record"})
        self.store.remove.assert_not_called()
        self.dialog.yesno.return_value=True
        self.ui.dispatch("offline_remove",{"id":"record"})
        self.store.remove.assert_called_once_with("record")
        self.library.remove.assert_called_once_with("record")
        xbmc.executebuiltin.assert_called_with("Container.Refresh")
        self.store.remove.reset_mock()
        self.store.get.return_value=dict(self.entry,available=False)
        self.ui.dispatch("offline_remove",{"id":"record"})
        self.store.remove.assert_not_called()

    def test_storage_uses_picker_and_checks_space(self):
        self.dialog.select.return_value=1
        self.dialog.browseSingle.return_value="/fixture/usb"
        self.ui.dispatch("offline_storage",{})
        self.store.set_storage.assert_called_once_with("/fixture/usb")
        self.store.free_bytes.assert_called_once()

    def test_declined_rights_does_not_read_network_or_file(self):
        self.dialog.yesno.return_value=False
        self.ui.dispatch("offline_download",{"source":"url"})
        self.dialog.input.assert_not_called()
        self.store.download.assert_not_called()
        self.queue.enqueue.assert_not_called()

    def test_enqueue_returns_without_blocking_transfer(self):
        self.dialog.input.side_effect=["https://example.invalid/fixture.mp4","Můj film"]
        self.dialog.select.return_value=0
        self.ui.dispatch("offline_download",{"source":"url","url":"forged"})
        self.queue.enqueue.assert_called_once_with("https://example.invalid/fixture.mp4","Můj film","movies")
        self.store.download.assert_not_called()
        self.progress.create.assert_not_called()
        self.dialog.notification.assert_called_once()

    def test_profile_changed_denies_all_commands(self):
        self.current.return_value=False
        self.ui.dispatch("offline_download",{"source":"url"})
        self.store.download.assert_not_called()
        self.queue.enqueue.assert_not_called()
        self.ui.dispatch("offline_play",{"id":"record"})
        self.store.get.assert_not_called()
        self.assertFalse(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_offline_enqueue_error_is_handled(self):
        self.dialog.input.side_effect=["https://example.invalid/fixture.mp4","Můj film"]
        self.dialog.select.return_value=0
        self.queue.enqueue.side_effect=OfflineError("Nedostatek místa.")
        self.ui.dispatch("offline_download",{"source":"url"})
        self.progress.create.assert_not_called()
        self.dialog.ok.assert_called_with("Hlemist.kino | Offline","Nedostatek místa.")


    def _job(self,state="running"):
        return {"id":"job","title":"Můj film","state":state,"done":1024,"total":4096,
                "speed":512,"eta":6,"error":"","kind":"movies"}

    def test_queue_status_and_commands(self):
        self.queue.jobs.return_value=[self._job()]
        self.assertTrue(self.ui.dispatch("offline_jobs",{}))
        label=xbmcgui.ListItem.call_args.kwargs["label"]
        self.assertIn("25 %",label)
        self.assertIn("512.0 B/s",label)
        self.assertIn("zbývá 0:06",label)
        self.assertIn("Stahování",label)
        self.ui.dispatch("offline_job_control",{"id":"job","op":"pause"})
        self.queue.pause.assert_called_once_with("job")
        self.ui.dispatch("offline_job_control",{"id":"job","op":"remove"})
        self.queue.remove.assert_not_called()

    def test_queue_retry_and_cancel_requires_confirmation(self):
        self.queue.jobs.return_value=[self._job("failed")]
        self.ui.dispatch("offline_job_control",{"id":"job","op":"retry"})
        self.queue.retry.assert_called_once_with("job")
        self.dialog.yesno.return_value=False
        self.ui.dispatch("offline_job_control",{"id":"job","op":"cancel"})
        self.queue.cancel.assert_not_called()
        self.dialog.yesno.return_value=True
        self.ui.dispatch("offline_job_control",{"id":"job","op":"cancel"})
        self.queue.cancel.assert_called_once_with("job")

    def test_monitor_closes_without_cancelling_background(self):
        self.queue.jobs.return_value=[self._job()]
        self.progress.iscanceled.side_effect=[False,True]
        mon=types.SimpleNamespace(abortRequested=lambda:False,waitForAbort=lambda _:False)
        with patch.object(xbmc,"Monitor",return_value=mon):
            self.ui.monitor_job("job")
        self.progress.update.assert_called_once()
        self.assertEqual(self.progress.update.call_args.args[0],25)
        self.progress.close.assert_called_once()
        self.queue.cancel.assert_not_called()

    def test_resume_explicit_selection_and_startoffset(self):
        self.store.get.return_value=self.entry
        self.library.position.return_value=(30,120)
        self.library.arm.return_value=("/fixture/record.mp4",30)
        self.dialog.select.return_value=0
        self.ui.dispatch("offline_play",{"id":"record","path":"/forged"})
        self.library.arm.assert_called_once_with("record",resume=True)
        xbmcgui.ListItem.return_value.setProperty.assert_any_call("StartOffset","30.0")
        self.assertTrue(xbmcplugin.setResolvedUrl.call_args.args[1])
        self.library.arm.reset_mock();self.dialog.select.return_value=-1
        self.ui.dispatch("offline_play",{"id":"record"})
        self.library.arm.assert_not_called()
        self.assertFalse(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_metadata_uses_local_user_choice_only(self):
        self.store.get.return_value=self.entry
        self.dialog.select.return_value=3
        self.dialog.browseSingle.return_value="/fixture/own.png"
        self.ui.dispatch("offline_metadata",{"id":"record","poster_path":"forged"})
        self.library.set_metadata.assert_called_once_with("record",poster_path="/fixture/own.png")

    def test_space_display_total_used_free(self):
        usage=types.SimpleNamespace(total=2048,used=1024,free=1024)
        with patch("resources.lib.offline_ui.shutil.disk_usage",return_value=usage):
            self.ui.dispatch("offline_space",{})
        text=self.dialog.ok.call_args.args[1]
        self.assertIn("Celkem: 2.0 KiB",text)
        self.assertIn("Obsazeno: 1.0 KiB",text)
        self.assertIn("Volné místo: 1.0 KiB",text)


    def test_export_requires_consent(self):
        self.ui.dialog.yesno.return_value = False
        with patch.object(kodi_export, "export") as call:
            self.ui.dispatch("offline_export", {})
            call.assert_not_called()


class LibraryExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.library = Mock(profile_id="main")
        self.library.metadata.return_value = {"plot":"A & B", "year":2026}
        self.row = dict(id="a"*32, kind="movies", available=True, title="Test <A>", path="/private/file.mp4")

    def export(self, current=lambda:True):
        return kodi_export.export(self.root, [self.row], self.library, current)

    def test_repeat_and_play_route(self):
        self.assertEqual(self.export(), (1,0))
        self.library.metadata.return_value = {"title":"Nový & lepší"}
        self.export()
        links = list(self.root.rglob("*.strm"))
        self.assertEqual(len(links), 1)
        link = urlsplit(links[0].read_text().strip())
        self.assertEqual((link.scheme, link.netloc), ("plugin","plugin.video.hlemistkino"))
        self.assertEqual(parse_qs(link.query), dict(action=["offline_play"],id=["a"*32],_viewer=["main"]))
        self.assertEqual(ET.parse(links[0].with_suffix(".nfo")).findtext("title"),"Nový & lepší")
        self.assertNotIn("private",links[0].read_text())

    def test_series_nfo_and_safe_folder(self):
        self.row.update(kind="series",series_title="../A & B",season=2,episode=3)
        self.export()
        item = next(self.root.rglob("S02E03*.nfo"))
        self.assertEqual(item.parent.parent.name, "Serialy")
        self.assertEqual(ET.parse(item).findtext("episode"),"3")
        self.assertEqual(ET.parse(item.parent/"tvshow.nfo").findtext("title"),"../A & B")

    def test_unplugged_drive_preserves_export(self):
        self.export()
        self.row["available"] = False
        self.assertEqual(self.export(), (0,1))
        self.assertEqual(len(list(self.root.rglob("*.strm"))),1)

    def test_separate_profiles(self):
        self.export()
        self.library.profile_id = "b"*32
        self.export()
        self.assertEqual(len(list(self.root.glob("HK-*/Filmy/*.strm"))),2)

    def test_changed_profile_stops_write(self):
        with self.assertRaises(OfflineError):
            self.export(Mock(side_effect=[True,False]))
        self.assertFalse(list(self.root.rglob("*.strm")))

    def test_foreign_file_preserved(self):
        self.export()
        p = next(self.root.rglob("*.nfo"))
        p.write_text("foreign")
        with self.assertRaises(OfflineError):
            self.export()
        self.assertEqual(p.read_text(),"foreign")

    def test_folder_symlink_refused(self):
        (self.root/"HK-main").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(OfflineError):
            self.export()


class Routing(unittest.TestCase):
    def test_child_cannot_call_offline_routes(self):
        for action in ("offline_menu","offline_auto","offline_export","offline_list","offline_download","offline_play","offline_remove","offline_storage","offline_jobs","offline_job","offline_job_control","offline_metadata"):
            self.assertFalse(parental.child_route(action))
        ns=dict(parental=parental,profiles=profiles,ACTIVE_PROFILE="main",xbmcplugin=xbmcplugin,xbmcgui=xbmcgui,HANDLE=1)
        fn("child_dispatch",ns)({"action":"offline_play","_viewer":"main","id":"forged"})
        self.assertFalse(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_unmatched_and_untagged_viewer_denied(self):
        import os
        ns=dict(_profile_root=lambda:"/fixture",ACTIVE_PROFILE="main",
                profiles=types.SimpleNamespace(load=lambda _:{"active":"main"},is_child=lambda *a:False),
                os=os,xbmcplugin=xbmcplugin,xbmcgui=xbmcgui,xbmc=xbmc,HANDLE=1)
        f=fn("offline_dispatch",ns)
        self.assertFalse(f("offline_download",{"_viewer":"another"}))
        self.assertFalse(f("offline_list",{}))
        self.assertIsNone(f("offline_play",{"_viewer":"another"}))
        self.assertFalse(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_maintenance_check_skipped_for_offline_route(self):
        node=next(n for n in ast.walk(TREE) if isinstance(n,ast.If) and
                  any(isinstance(c,ast.Name) and c.id=="entry_action" for c in ast.walk(n.test)))
        pred=compile(ast.Expression(node.test),"<fixture>","eval")
        paused=Mock(return_value=True)
        for action in ("offline_list","offline_play","offline_menu","offline_auto","offline_export"):
            self.assertFalse(eval(pred,{"entry_action":action,"is_paused":paused}))
        paused.assert_not_called()
        self.assertTrue(eval(pred,{"entry_action":"home","is_paused":paused}))

if __name__=="__main__":
    unittest.main(verbosity=2)
