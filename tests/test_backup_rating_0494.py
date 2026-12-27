"""Offline regression fixtures for private backup and ČSFD handoff."""
import ast
import hashlib
import json
import pathlib
import sys
import tempfile
import types
import unittest
import urllib.parse
import zipfile
from unittest.mock import Mock, patch

ROOT = pathlib.Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import profiles, parental, profile_backup, rating_offer, lifecycle, qr
SERVICE = ast.parse((ROOT / "service.py").read_text())


def method(name, ns):
    node = next(n for n in ast.walk(SERVICE) if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "service.py", "exec"), ns)
    return ns[name]


class Backups(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)

    def test_all_profiles_and_restore_to_isolated_fixture(self):
        main = profiles.MAIN
        adult = profiles.create(str(self.root), "Adult", main)
        child = profiles.create(str(self.root), "Child", main, child=True, pin="123456")
        profiles.add_approval(str(self.root), main, child, "Fixture", "webshare://fixture", "123456")
        profiles.archive(str(self.root), main, adult, "123456")
        (self.root / "progress.json").write_text('[{"position": 20}]')
        (self.root / "viewers" / adult / "mylist.json").write_text('[{"name":"Film"}]')
        (self.root / "viewers" / child / "intro-markers.json").write_text("{}")
        (self.root / "settings.xml").write_text("PRIVATE PROVIDER SETTINGS")
        (self.root / "viewers" / child / "settings.xml").write_text("PRIVATE")
        (self.root / "kodi.log").write_text("PRIVATE")
        path = profile_backup.create(str(self.root), "0.4.9.4")
        with zipfile.ZipFile(path) as archive, tempfile.TemporaryDirectory() as restored:
            names = archive.namelist()
            self.assertNotIn("settings.xml", names)
            self.assertNotIn("viewers/" + child + "/settings.xml", names)
            self.assertNotIn("kodi.log", names)
            self.assertIn("viewers/" + adult + "/mylist.json", names)
            self.assertIn("viewers/" + child + "/kids-approved.json", names)
            manifest = json.loads(archive.read("snapshot-manifest.json"))
            for name, digest in manifest["files"].items():
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest)
                archive.extract(name, restored)
            self.assertIn("viewers/" + child + "/history.json", manifest["absent"])
            state = profiles.load(restored)
            self.assertEqual(state["archived"][0]["id"], adult)
            self.assertTrue(parental.check_pin(state["parent_pin"], "123456"))
            profiles.switch(restored, child, main)
            approval = profiles.approvals(restored, child)[0]
            self.assertEqual(profiles.approved_play(restored, child, approval["id"])["src"], "webshare://fixture")

    def test_auto_retention_never_removes_manual(self):
        manual = profile_backup.create(str(self.root), "0.4.9.4")
        for _ in range(5):
            profile_backup.create(str(self.root), "0.4.9.4", automatic=True)
        folder = self.root / profile_backup.FOLDER
        self.assertEqual(len(list(folder.glob("auto-*.zip"))), 3)
        self.assertTrue(pathlib.Path(manual).is_file())

    def test_bad_json_does_not_create_backup_or_advance_version(self):
        (self.root / "history.json").write_text("broken")
        with self.assertRaises(ValueError):
            lifecycle.prepare(str(self.root), "0.4.9.4")
        self.assertFalse((self.root / "lifecycle.json").exists())
        self.assertEqual(list(self.root.rglob("*.zip")), [])
        self.assertEqual((self.root / "history.json").read_text(), "broken")

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as other:
            file = pathlib.Path(other)/"outside.json"
            file.write_text('{"private":"outside"}')
            (self.root / "history.json").symlink_to(file)
            with self.assertRaises(ValueError):
                profile_backup.create(str(self.root), "0.4.9.4")
            self.assertEqual(list(self.root.rglob("*.zip")), [])

    def test_version_transition_backups_are_idempotent(self):
        (self.root / "progress.json").write_text("[]")
        self.assertTrue(lifecycle.prepare(str(self.root), "0.4.9.3"))
        self.assertTrue(lifecycle.prepare(str(self.root), "0.4.9.4"))
        self.assertFalse(lifecycle.prepare(str(self.root), "0.4.9.4"))
        self.assertEqual(len(list((self.root / profile_backup.FOLDER).glob("auto-*.zip"))), 2)
        self.assertTrue(lifecycle.notice_pending(str(self.root), "0.4.9.4"))

    def test_unrelated_roster_fields_not_backed_up(self):
        state=profiles.default_state()
        state["unknown"]="not part of schema"
        (self.root / "hk-profiles.json").write_text(json.dumps(state))
        path=profile_backup.create(str(self.root), "0.4.9.4")
        with zipfile.ZipFile(path) as archive:
            roster=json.loads(archive.read("hk-profiles.json"))
        self.assertNotIn("unknown", roster)

    def test_backup_busy_lock_preserves_existing_state(self):
        (self.root / ".profile-change.lock").mkdir()
        self.assertFalse(lifecycle.prepare(str(self.root), "0.4.9.4"))
        self.assertFalse((self.root / "lifecycle.json").exists())


class Rating(unittest.TestCase):
    def setUp(self):
        self.clock = [100.0]
        self.execute = Mock()
        self.confirm = Mock(return_value=True)
        self.visible = set()
        self.ns = dict(ADDON=types.SimpleNamespace(getSetting=lambda k:"true"),
            time=types.SimpleNamespace(monotonic=lambda:self.clock[0]),rating_offer=rating_offer,
            xbmc=types.SimpleNamespace(getCondVisibility=lambda c:c in self.visible,executebuiltin=self.execute),
            xbmcgui=types.SimpleNamespace(Dialog=lambda:types.SimpleNamespace(yesno=self.confirm)))
        self.player=types.SimpleNamespace(session=3,viewer="main",pending_rating=None,viewer_current=lambda:True,
            viewer_is_child=lambda:False,isPlaying=lambda:False,next_launch=None,next_dialog=None)
        self.queue=method("queue_rating",self.ns)
        self.tick=method("tick_rating",self.ns)

    def test_title_query_and_profile_tag(self):
        self.assertEqual(rating_offer.title_query({"section":"movies","q":"Film 2020","name":"video.mkv"}),"Film 2020")
        self.assertEqual(rating_offer.title_query({"section":"series","show_name":"Seriál","q":"Seriál S01E02"}),"Seriál")
        self.assertEqual(rating_offer.title_query({"section":"series","q":"Seriál S01E02"}),"Seriál")
        self.assertEqual(rating_offer.title_query({"section":"kids","q":"Film"}),"")
        self.assertEqual(rating_offer.title_query({"section":"movies","q":"https://example.invalid/path"}),"")
        parsed=urllib.parse.parse_qs(urllib.parse.urlsplit(rating_offer.plugin_url("Seriál","abc")).query)
        self.assertEqual(parsed,{"action":["csfd_qr"],"_viewer":["abc"],"name":["Seriál"]})

    def test_qr_generated_with_long_diacritics(self):
        url=rating_offer.search_url("příliš žluťoučký kůň "*20)
        self.assertLessEqual(len(url),210)
        self.assertTrue(url.startswith("https://www.csfd.cz/hledat/?q="))
        with tempfile.TemporaryDirectory() as d:
            png=pathlib.Path(qr.write_png(url,str(pathlib.Path(d)/"qr.png")))
            self.assertEqual(png.read_bytes()[:8],b"\x89PNG\r\n\x1a\n")

    def test_deferred_once_only_confirmation(self):
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.tick(self.player)
        self.confirm.assert_not_called()
        self.clock[0]+=2
        self.tick(self.player)
        self.tick(self.player)
        self.confirm.assert_called_once()
        self.execute.assert_called_once()
        self.assertIn("action=csfd_qr",self.execute.call_args.args[0])

    def test_skip_never_opens_qr(self):
        self.confirm.return_value=False
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.clock[0]+=2
        self.tick(self.player)
        self.execute.assert_not_called()
        self.assertIsNone(self.player.pending_rating)

    def test_next_episode_has_priority(self):
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.player.next_launch=(1,2,3,{})
        self.clock[0]+=2
        self.tick(self.player)
        self.confirm.assert_not_called()
        self.assertIsNone(self.player.pending_rating)

    def test_child_and_setting_disabled_no_offer(self):
        self.player.viewer_is_child=lambda:True
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.assertIsNone(self.player.pending_rating)
        self.player.viewer_is_child=lambda:False
        self.ns["ADDON"].getSetting=lambda k:"false"
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.assertIsNone(self.player.pending_rating)

    def test_stale_session_and_changed_viewer_cancel(self):
        for changed in ("session","viewer"):
            self.player.session=3
            self.player.viewer="main"
            self.queue(self.player,{"section":"movies","q":"Film"})
            setattr(self.player,changed,4 if changed=="session" else "other")
            self.clock[0]+=2
            self.tick(self.player)
            self.assertIsNone(self.player.pending_rating)
        self.confirm.assert_not_called()

    def test_profile_changes_during_dialog(self):
        def confirm(*args,**kwargs):
            self.player.viewer_current=lambda:False
            return True
        self.confirm.side_effect=confirm
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.clock[0]+=2
        self.tick(self.player)
        self.execute.assert_not_called()

    def test_wait_for_fullscreen_and_other_modal(self):
        self.queue(self.player,{"section":"series","show_name":"Seriál"})
        self.assertIsNone(self.player.pending_rating)
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.clock[0]+=2
        self.visible.add("Window.IsActive(fullscreenvideo)")
        self.tick(self.player)
        self.visible.clear()
        self.visible.add("System.HasModalDialog")
        self.tick(self.player)
        self.confirm.assert_not_called()
        self.visible.clear()
        self.tick(self.player)
        self.confirm.assert_called_once()

    def test_expired_or_new_playback_no_prompt(self):
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.clock[0]+=31
        self.tick(self.player)
        self.queue(self.player,{"section":"movies","q":"Film"})
        self.player.isPlaying=lambda:True
        self.clock[0]+=2
        self.tick(self.player)
        self.confirm.assert_not_called()

    def test_stop_due_to_next_episode_never_queues(self):
        p=types.SimpleNamespace(_dispose_intro=Mock(),_dispose_dialog=Mock(),capture=Mock(return_value={"section":"series","show_name":"Series"}),
                                next_completed_key=(3,"own"),next_launch=(3,1,1,{}),queue_rating=Mock(),
                                retry_item=None,last_owned_sample=None,next_item=None,owned_key="own")
        method("onPlayBackStopped",self.ns)(p)
        p.queue_rating.assert_not_called()
        self.assertIsNone(p.owned_key)

    def test_end_callback_queues_only_completed(self):
        p=types.SimpleNamespace(_dispose_intro=Mock(),_dispose_dialog=Mock(),capture=Mock(return_value={"section":"movies","q":"Film"}),
                                next_completed_key=None,next_launch=None,queue_rating=Mock(),
                                last_owned_sample=None,next_item=None,owned_key="own")
        method("onPlayBackEnded",self.ns)(p)
        p.queue_rating.assert_called_once()
        p.capture.return_value=None
        p.queue_rating.reset_mock()
        method("onPlayBackEnded",self.ns)(p)
        p.queue_rating.assert_not_called()

if __name__=="__main__":
    unittest.main(verbosity=2)
