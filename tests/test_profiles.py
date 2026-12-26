"""Offline profile and player-storage checks. Run with plugin directory argument."""
import ast
import json
import os
from pathlib import Path
import tempfile
import sys
import types
import unittest

ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import profiles

class Profiles(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name

    def test_existing_primary_data_stays(self):
        path = Path(self.root) / "history.json"
        path.write_text('[{"q":"original"}]')
        self.assertEqual(profiles.active(self.root), profiles.MAIN)
        self.assertEqual(profiles.personal_path(self.root, profiles.MAIN, "history.json"), str(path))
        self.assertEqual(json.loads(path.read_text()), [{"q":"original"}])

    def test_new_profile_empty_and_separate(self):
        a = profiles.create(self.root, "Marek", profiles.MAIN)
        b = profiles.create(self.root, "Markéta", profiles.MAIN)
        for file in profiles.PERSONAL:
            first = Path(profiles.personal_path(self.root, a, file))
            second = Path(profiles.personal_path(self.root, b, file))
            self.assertNotEqual(first, second)
            first.write_text("[]")
            self.assertFalse(second.exists())
        profiles.switch(self.root, a, profiles.MAIN)
        self.assertEqual(profiles.active(self.root), a)

    def test_duplicate_and_invalid_names(self):
        profiles.create(self.root, "Marek", profiles.MAIN)
        for name in ("marek", "", "[COLOR red]", "x"*25, "abc\nxyz"):
            with self.assertRaises(ValueError):
                profiles.create(self.root, name, profiles.MAIN)

    def test_unknown_profile_and_traversal(self):
        for id in ("../", "unknown", "/tmp", ""):
            with self.assertRaises(ValueError):
                profiles.personal_path(self.root, id, "history.json")
        with self.assertRaises(ValueError):
            profiles.personal_path(self.root, profiles.MAIN, "settings.xml")

    def test_stale_switch_denied(self):
        a = profiles.create(self.root, "A", profiles.MAIN)
        profiles.switch(self.root, a, profiles.MAIN)
        with self.assertRaises(ValueError):
            profiles.switch(self.root, profiles.MAIN, profiles.MAIN)
        self.assertEqual(profiles.active(self.root), a)

    def test_profile_state_persistent(self):
        a = profiles.create(self.root, "A", profiles.MAIN)
        profiles.switch(self.root, a, profiles.MAIN)
        self.assertEqual(profiles.load(self.root)["active"], a)

    def test_corrupt_state_not_silently_reset(self):
        p = Path(self.root) / "hk-profiles.json"
        p.write_text("{bad")
        with self.assertRaises(ValueError):
            profiles.active(self.root)
        self.assertEqual(p.read_text(), "{bad")

    def test_stale_routes(self):
        a = profiles.create(self.root, "A", profiles.MAIN)
        for action in ("play","history","mylist_remove","settings","profile_switch"):
            self.assertFalse(profiles.route_allowed(a, profiles.MAIN, action))
            self.assertFalse(profiles.route_allowed(a, None, action))
            self.assertTrue(profiles.route_allowed(a, a, action))
        self.assertTrue(profiles.route_allowed(a, None, "home"))
        self.assertTrue(profiles.route_allowed(profiles.MAIN, None, "search"))

    def test_max_profiles(self):
        for i in range(profiles.MAX_PROFILES-1):
            profiles.create(self.root, "Viewer"+str(i), profiles.MAIN)
        with self.assertRaises(ValueError):
            profiles.create(self.root, "Extra", profiles.MAIN)

    def test_service_writes_to_playback_owner_after_switch(self):
        sys.modules["xbmcgui"] = types.SimpleNamespace()
        from resources.lib import playback
        t = ast.parse((ROOT / "service.py").read_text())
        nodes = [n for n in t.body if isinstance(n, ast.FunctionDef)
                 and n.name in ("load_items","save_items","record_completed")]
        ns = dict(PROFILE=self.root, profiles=profiles, playback=playback,
                  os=os, json=json, time=__import__("time"))
        exec(compile(ast.Module(body=nodes,type_ignores=[]), "service.py", "exec"), ns)
        a = profiles.create(self.root, "A", profiles.MAIN)
        b = profiles.create(self.root, "B", profiles.MAIN)
        profiles.switch(self.root, a, profiles.MAIN)
        ns["save_items"]([{"src":"example","position":10}], a)
        profiles.switch(self.root, b, a)
        ns["save_items"]([{"src":"example","position":30}], a)
        ns["record_completed"]({"src":"example"}, a)
        self.assertEqual(ns["load_items"](a)[0]["position"],30)
        self.assertEqual(ns["load_items"](b),[])
        self.assertFalse(Path(profiles.personal_path(self.root,b,"completed.json")).exists())
        self.assertTrue(Path(profiles.personal_path(self.root,a,"completed.json")).exists())

    def test_playback_ticket_contains_viewer_even_for_movies(self):
        class Win:
            raw = ""
            def setProperty(self, key, value): self.raw = value
            def getProperty(self,key): return self.raw
            def clearProperty(self,key): self.raw = ""
        win=Win()
        sys.modules["xbmcgui"] = types.SimpleNamespace(Window=lambda _:win)
        from resources.lib import playback
        playback.xbmcgui=sys.modules["xbmcgui"]
        a=profiles.create(self.root,"A",profiles.MAIN)
        playback.arm_language_selection("https://example.invalid/video",{"section":"movies"},a)
        ticket=playback.claim_playback("https://example.invalid/video")
        self.assertEqual(ticket["viewer"],a)

if __name__ == "__main__":
    unittest.main()
