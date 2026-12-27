"""Offline UI/profile integration on synthetic Kodi mocks, no network/video."""
import ast
import pathlib
import sys
import types
import unittest
from unittest.mock import Mock, patch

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
from resources.lib import parental, profiles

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
        self.store=Mock()
        self.store.storage.return_value="/fixture"
        self.store.free_bytes.return_value=1024**3
        self.rows=[]
        self.store.entries.side_effect=lambda kind:self.rows.copy()
        self.folders=[]
        self.info=[]
        self.current=Mock(return_value=True)
        self.ui=OfflineUI(1,lambda **q:q,
                 lambda label,**q:self.folders.append((label,q)),
                 lambda *a:self.info.append(a),Mock(),self.store,"/fixture",self.current)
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

    def test_download_progress_and_close(self):
        self.dialog.input.side_effect=["https://example.invalid/fixture.mp4","Můj film"]
        self.dialog.select.return_value=0
        def copy(source,title,kind,progress,**meta):
            self.assertEqual(source,"https://example.invalid/fixture.mp4")
            self.assertEqual(title,"Můj film")
            self.assertEqual(kind,"movies")
            self.assertTrue(progress(1,4))
            self.progress.iscanceled.return_value=True
            self.assertFalse(progress(2,4))
            raise DownloadCancelled()
        self.store.download.side_effect=copy
        self.ui.dispatch("offline_download",{"source":"url","url":"forged"})
        self.progress.update.assert_any_call(25,"Můj film\n1.0 B / 4.0 B")
        self.progress.close.assert_called_once()
        self.dialog.notification.assert_called_once()

    def test_profile_changed_denies_all_commands(self):
        self.current.return_value=False
        self.ui.dispatch("offline_download",{"source":"url"})
        self.store.download.assert_not_called()
        self.ui.dispatch("offline_play",{"id":"record"})
        self.store.get.assert_not_called()
        self.assertFalse(xbmcplugin.setResolvedUrl.call_args.args[1])

    def test_offline_error_is_handled_and_progress_closed(self):
        self.dialog.input.side_effect=["https://example.invalid/fixture.mp4","Můj film"]
        self.dialog.select.return_value=0
        self.store.download.side_effect=OfflineError("Nedostatek místa.")
        self.ui.dispatch("offline_download",{"source":"url"})
        self.progress.close.assert_called_once()
        self.dialog.ok.assert_called_with("Hlemist.kino | Offline","Nedostatek místa.")


class Routing(unittest.TestCase):
    def test_child_cannot_call_offline_routes(self):
        for action in ("offline_menu","offline_list","offline_download","offline_play","offline_remove","offline_storage"):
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
        for action in ("offline_list","offline_play","offline_menu"):
            self.assertFalse(eval(pred,{"entry_action":action,"is_paused":paused}))
        paused.assert_not_called()
        self.assertTrue(eval(pred,{"entry_action":"home","is_paused":paused}))

if __name__=="__main__":
    unittest.main(verbosity=2)
