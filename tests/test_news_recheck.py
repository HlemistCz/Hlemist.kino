"""Offline regression tests for the Kodi 24-hour discovery list."""
import ast
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "source/plugin.video.hlemistkino"
if __name__ == "__main__" and len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
    ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import news_db as news

config = dict(webshare_enabled="true", hellspy_enabled="true", webshare_user="X")
movie = dict(section="movies", strict="1", q="Demo", name="Title", tmdb_id="1")
web = dict(name="Demo", source="WebShare", url="webshare://abc")
hell = dict(name="Demo", source="HellSpy", url="hellspy://12/abc")
tree = ast.parse((ROOT / "default.py").read_bytes())
tree.body = [f for f in tree.body if getattr(f, "name", "") in
             ("_movie_cache", "available_news", "recheck_news", "_news_path")]


def kodi(folder):
    env = dict(os=os, time=time, ACTIVE_PROFILE="main", _profile_root=lambda: folder,
               profiles=Mock(), add_info=Mock(), add_folder=Mock(), xbmc=Mock(),
               _news_settings=lambda: config, search_all=Mock(return_value=([], [], None)),
               remember_language_news=Mock())
    env["profiles"].active.return_value = "main"
    env["profiles"].directory.return_value = folder
    exec(compile(tree, "default.py", "exec"), env)
    return env


class Recheck(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.env = kodi(tmp.name)
        self.path = Path(self.env["_news_path"]("main"))
        self.now = int(time.time())
        self.old = self.now - 7 * 3600
        news.availability(self.path, config, "movies", movie, [web], [], self.old)

    def update(self, sql, args=()):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(sql, args)

    def read(self):
        return news.availability(self.path, config, "movies")

    def live(self):
        self.assertEqual(self.env["_movie_cache"](movie, config, [web], [], scan=True), [web])

    def test_control_single_old_source(self):
        self.env["recheck_news"]("movies", lambda: False)
        self.env["search_all"].assert_called_once()

    def test_mixed_sources_keep_old_due(self):
        news.availability(self.path, config, "movies", movie, [hell], ["WebShare: down"], self.now-60)
        self.assertEqual(self.read()[0]["stamps"], {"WebShare": self.old, "HellSpy": self.now-60})
        self.env["available_news"]("movies")
        label = self.env["add_folder"].call_args_list[-2].args[0]
        for name, stamp in (("HellSpy", self.now-60), ("WebShare", self.old)):
            self.assertIn(name + " · " + time.strftime("%d.%m. %H:%M", time.localtime(stamp)), label)
        self.env["search_all"].return_value = ([web, hell], [], None)
        self.env["recheck_news"]("movies", lambda: False)
        self.env["recheck_news"]("movies", lambda: False)
        self.env["search_all"].assert_called_once()
        self.assertEqual(set(self.read()[0]["sources"]), {"WebShare", "HellSpy"})
        self.assertGreaterEqual(self.read()[0]["stamp"], self.now)

    def test_episode_expiry_is_independent(self):
        ep = dict(section="series", q="Show S01E01", show_tmdb_id=1, season=1, episode=1)
        news.availability(self.path, config, "series", ep, [web], [], self.old)
        news.availability(self.path, config, "series", ep, [hell], ["WebShare: down"], self.now)
        self.env["search_all"].return_value = ([], ["WebShare: down", "HellSpy: down"], None)
        self.env["recheck_news"]("series", lambda: False)
        self.env["search_all"].assert_called_once()
        hits = news.availability(self.path, config, "series", now=self.old+news.TTL)
        self.assertEqual(hits[0]["stamps"], {"HellSpy": self.now})

    def test_recover_news_after_damage(self):
        profile = self.path.with_name("hk-profile-v1.sqlite")
        profile.write_bytes(b"untouched")
        self.path.write_bytes(b"bad sqlite" * 99)
        self.live()
        self.assertEqual(self.read()[0]["params"], movie)
        command = [sys.executable, "-B", str(Path(__file__).resolve()), str(ROOT),
                   "--restart-check", str(self.path.parent)]
        check = subprocess.run(command, capture_output=True, text=True, timeout=30)
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("1", json.loads(check.stdout))
        self.assertEqual(profile.read_bytes(), b"untouched")

    def test_repair_from_list_and_search(self):
        self.path.write_bytes(b"broken")
        self.assertEqual(self.read(), [])
        self.path.write_bytes(b"broken")
        news.reconcile(self.path, 1, config, [web], [])
        saved = news.reconcile(self.path, 1, config, [], ["WebShare: down"])
        self.assertEqual(saved[0]["url"], web["url"])

    def test_bad_name_uses_query(self):
        news.availability(self.path, config, "movies", dict(movie, tmdb_id="2", name="Healthy"),
                          [web], [], self.old-3600)
        self.update("UPDATE discoveries SET payload=? WHERE title_id='1'", (json.dumps(dict(movie, name=42)),))
        self.env["available_news"]("movies")
        routes = [c for c in self.env["add_folder"].call_args_list if c.kwargs.get("action") == "search"]
        self.assertEqual([c.kwargs["tmdb_id"] for c in routes], ["1", "2"])
        self.assertTrue(routes[0].args[0].startswith("Demo · "))

    def test_invalid_payload_or_timestamp_is_local(self):
        news.availability(self.path, config, "movies", dict(movie, tmdb_id="2"), [web], [], self.now)
        for raw in (json.dumps(dict(movie, q=42)), json.dumps(dict(movie, name=chr(0xd800))),
                    "[" * 1500 + "]" * 1500, b"\xff", "null", "{}"):
            self.update("UPDATE discoveries SET payload=? WHERE title_id='1'", (raw,))
            self.assertEqual([r["params"]["tmdb_id"] for r in self.read()], ["2"])
        self.update("UPDATE discoveries SET first='bad', payload=? WHERE title_id='1'", (json.dumps(movie),))
        self.assertEqual(len(self.read()), 1)
        self.live()
        self.assertEqual(len(self.read()), 2)

    def test_no_repair_on_sql_lock(self):
        before = self.path.read_bytes()
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN EXCLUSIVE")
            self.live()
            self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.read()[0]["stamp"], self.old)

    def test_no_repair_on_full_disk_or_io_error(self):
        before = self.path.read_bytes()
        for message in ("database or disk is full", "disk I/O error"):
            with patch.object(sqlite3, "connect", side_effect=sqlite3.OperationalError(message)), \
                    patch.object(news, "_rebuild") as rebuild:
                self.live()
                rebuild.assert_not_called()
        self.assertEqual(self.path.read_bytes(), before)

    def test_rebuild_failure_preserves_original(self):
        self.path.write_bytes(b"bad")
        with patch.object(os, "replace", side_effect=OSError("disk full")) as replace:
            self.live()
            replace.assert_called_once()
        self.assertEqual(self.path.read_bytes(), b"bad")
        self.live()
        self.assertTrue(self.read())

    def test_newer_version_untouched(self):
        self.update("PRAGMA user_version=9")
        before = self.path.read_bytes()
        self.live()
        self.assertFalse(self.read())
        self.assertEqual(self.path.read_bytes(), before)

    def test_unknown_database_and_sidecars_untouched(self):
        self.path.write_bytes(b"unknown")
        sidecar = Path(str(self.path) + "-shm")
        sidecar.write_bytes(b"busy")
        self.live()
        self.assertEqual(self.path.read_bytes(), b"unknown")
        sidecar.unlink()
        Path(str(self.path) + ".owner").unlink()
        self.live()
        self.assertEqual(self.path.read_bytes(), b"unknown")

    def test_concurrent_recovery(self):
        self.path.write_bytes(b"broken")
        def store(i):
            news.availability(self.path, config, "movies", dict(movie, tmdb_id=str(i)), [web], [], self.now)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(store, range(1, 13)))
        self.assertEqual(len(self.read()), 12)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--restart-check":
        env = kodi(sys.argv[2])
        env["available_news"]("movies")
        print(json.dumps([c.kwargs.get("tmdb_id") for c in env["add_folder"].call_args_list]))
    else:
        unittest.main()
