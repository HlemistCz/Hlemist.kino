"""Offline diagnostic, cache and shutdown acceptance tests."""
import ast
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import checks, ratings


class Health(unittest.TestCase):
    def test_keys_and_isolation(self):
        settings = dict(tmdb_api_key="first", omdb_api_key="second",
                        show_csfd="false", hellspy_enabled="false")
        with patch.object(checks, "_tmdb_key", return_value="OK") as tm, \
                patch.object(checks, "_omdb", return_value="OK") as om, \
                patch.object(checks, "_cinemeta", side_effect=TimeoutError("secret")), \
                patch.object(checks, "_deezer", return_value="OK"):
            results = checks.run_checks(settings)
        tm.assert_called_once_with("first")
        om.assert_called_once_with("second")
        states = {name: ok for name, ok, _ in results}
        self.assertIsNone(states["WebShare"])
        self.assertTrue(states["Deezer (hudba)"])
        self.assertFalse(states["Cinemeta (IMDb)"])
        report = checks.format_report(results)
        self.assertIn("Síťová", report)
        self.assertNotIn("secret", report)

    def test_separate_failure_categories(self):
        errors = [HTTPError("secret", code, "secret", {}, None) for code in (401, 429, 503)]
        errors.extend([TimeoutError("secret"), RuntimeError("secret")])
        messages = {checks._failure(e) for e in errors}
        self.assertEqual(len(messages), 5)
        self.assertNotIn("secret", str(messages))

    def test_cache_size_age_and_count(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ratings.json"
            now = time.time()
            data = {str(i): {"t": now-i} for i in range(5)}
            data["old"] = {"t": now-ratings.TTL_FOUND-1}
            data["future"] = {"t": now+1000}
            path.write_text(json.dumps(data))
            self.assertEqual(len(ratings._load(path)), 5)
            with patch.object(ratings, "CACHE_LIMIT", 3), patch.object(
                    ratings, "imdb_info", return_value=(8, 77)):
                ratings.enrich([{"name":"Sample"}], "movies", "", "", False, path)
            self.assertEqual(set(json.loads(path.read_text())), {"0", "1", "movies||Sample|"})
            with patch.object(ratings, "CACHE_BYTES", 8):
                self.assertEqual(ratings._load(path), {})

    def test_failed_replace_preserves_previous_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ratings.json"
            path.write_text('{"saved": {}}')
            with patch("os.replace", side_effect=OSError()), patch.object(
                    ratings, "imdb_info", return_value=(8, 77)):
                items = ratings.enrich([{"name":"Sample"}], "movies", "", "", False, path)
            self.assertEqual(items[0]["imdb"], 8)
            self.assertEqual(path.read_text(), '{"saved": {}}')
            self.assertFalse(list(path.parent.glob(".cache-*")))

    def test_abort_during_tick_and_failed_dialog_disposal(self):
        node = next(n for n in ast.parse((ROOT/"service.py").read_bytes()).body
                    if isinstance(n, ast.FunctionDef) and n.name == "run")
        player, kodi, offline, thread = Mock(), Mock(), Mock(), Mock()
        monitor = kodi.Monitor.return_value
        monitor.abortRequested.return_value = False
        player.tick_next_episode.side_effect = lambda: setattr(monitor.abortRequested, "return_value", True)
        player._dispose_intro.side_effect = RuntimeError()
        ns = dict(Player=lambda: player, xbmc=kodi, PROFILE="fixture")
        exec(compile(ast.Module(body=[node], type_ignores=[]), "service.py", "exec"), ns)
        with patch.dict(sys.modules, {"news_service": Mock(),
                "resources.lib.offline_service": Mock(OfflineRuntime=lambda *a: offline)}), \
                patch("threading.Thread", return_value=thread):
            ns["run"]()
        offline.tick.assert_not_called()
        player.retry_pending.assert_not_called()
        offline.close.assert_called_once()
        player._dispose_dialog.assert_called_once()
        player.capture.assert_called_once_with(force=True)
        thread.join.assert_called_once_with(timeout=2)


if __name__ == "__main__":
    unittest.main()
