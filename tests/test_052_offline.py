"""Offline-only checks using synthetic container headers, not actual media."""
import io
import json
import os
import pathlib
import tempfile
import unittest
from email.message import Message
from unittest.mock import patch
import sys

# Existing HK test runner passes the add-on source directory as its first argument.
if len(sys.argv) > 1 and not sys.argv[1].startswith("-") and pathlib.Path(sys.argv[1]).is_dir():
    sys.path.insert(0, sys.argv.pop(1))
try:
    from resources.lib import offline_store as mod
except ImportError:
    import offline_store as mod

VIDEO = b"\x00\x00\x00\x18ftypisom" + b"\0" * 2048
SRC_URL = "https://example.invalid/video.mp4"


class Response(io.BytesIO):
    def __init__(self, data=VIDEO, size=None, mime="video/mp4", url=SRC_URL, status=200):
        super().__init__(data)
        self.headers = Message()
        self.headers.add_header("Content-Type", mime)
        if size is not False:
            self.headers.add_header("Content-Length", str(len(data) if size is None else size))
        self.url = url
        self.status = status

    def getcode(self):
        return self.status

    def geturl(self):
        return self.url


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.temp.name)
        self.storage = self.root / "storage"
        self.storage.mkdir()
        self.manifest = self.root / "profile" / "offline.json"
        self.source = self.root / "owned.mp4"
        self.source.write_bytes(VIDEO)
        self.store = mod.OfflineStore(self.manifest, self.storage)
        self.free = patch.object(mod, "_disk_free", return_value=2**40)
        self.free.start()
        self.addCleanup(self.free.stop)
        self.addCleanup(self.temp.cleanup)

    def transfer(self, **kw):
        return self.store.download(str(self.source), "Vlastní video", "movies", **kw)

    def mock_http(self, response):
        return patch.object(mod.urllib.request, "build_opener", return_value=type("Opener", (), {"open": lambda *a, **k: response})())

    def managed(self):
        return self.storage / "Hlemist.kino-offline" / self.store.profile_dir

    def test_local_download_and_progress(self):
        events = []
        row = self.transfer(progress=lambda n, t: events.append((n,t)) or True)
        self.assertEqual(self.store.entries("movies"), [row])
        self.assertTrue(row["available"])
        self.assertEqual(row["size"], len(VIDEO))
        self.assertEqual(pathlib.Path(row["path"]).read_bytes(), VIDEO)
        self.assertEqual(events[0], (0, len(VIDEO)))
        self.assertEqual(events[-1], (len(VIDEO), len(VIDEO)))
        self.assertNotIn(str(self.source), self.manifest.read_text())
        self.assertEqual(self.store.entries("series"), [])

    def test_direct_remote_success_no_url_storage(self):
        with self.mock_http(Response()):
            row = self.store.download(SRC_URL, "Test", "series", series_title="Vlastní seriál", season=2, episode=3)
        self.assertEqual((row["series_title"], row["season"], row["episode"]), ("Vlastní seriál", 2, 3))
        self.assertNotIn(SRC_URL, self.manifest.read_text())

    def test_loopback_real_http_transfer_and_cancellation(self):
        import functools
        import http.server
        import threading
        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        handler = functools.partial(Quiet, directory=str(self.root))
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = "http://127.0.0.1:%s/owned.mp4" % server.server_port
                with patch.dict(os.environ, {"NO_PROXY":"127.0.0.1", "no_proxy":"127.0.0.1"}):
                    row = self.store.download(url, "Test HTTP", "movies")
                    self.assertEqual(pathlib.Path(row["path"]).read_bytes(), VIDEO)
                    with self.assertRaises(mod.DownloadCancelled):
                        self.store.download(url, "Zrušeno", "movies", progress=lambda n,t: n==0)
                self.assertEqual(len(self.store.entries()), 1)
                self.assertFalse(any(self.managed().glob("*.part")))
                self.assertNotIn(url, self.manifest.read_text())
            finally:
                server.shutdown()
                thread.join()

    def test_unique_names(self):
        first, second = self.transfer(), self.transfer()
        self.assertNotEqual(first["path"], second["path"])
        self.assertEqual(len(self.store.entries()), 2)

    def test_cancel_before_writing(self):
        with self.assertRaises(mod.DownloadCancelled):
            self.transfer(progress=lambda n, t: False)
        self.assertEqual(self.store.entries(), [])
        self.assertFalse(any(self.managed().glob("*")))

    def test_cancel_after_writing(self):
        with self.assertRaises(mod.DownloadCancelled):
            self.transfer(progress=lambda n, t: n == 0)
        self.assertFalse(any(self.managed().glob("*")))
        self.assertEqual(self.store.entries(), [])

    def test_insufficient_space_before_write(self):
        with patch.object(mod, "_disk_free", return_value=mod.RESERVE_BYTES):
            with self.assertRaises(mod.OfflineError):
                self.transfer()
        self.assertFalse(self.managed().exists())

    def test_space_lost_during_transfer(self):
        with patch.object(mod, "_disk_free", side_effect=[2**40, 0]):
            with self.assertRaises(mod.OfflineError):
                self.transfer()
        self.assertFalse(any(self.managed().glob("*")))

    def test_change_storage_preserves_records(self):
        a = self.transfer()
        other = self.root / "usb"
        other.mkdir()
        self.assertEqual(self.store.set_storage(other), str(other))
        b = self.transfer()
        self.assertTrue(pathlib.Path(a["path"]).is_file())
        self.assertTrue(str(b["path"]).startswith(str(other)))
        self.assertEqual(len(self.store.entries()), 2)

    def test_storage_actual_write_probe_and_permission_error(self):
        target = self.root / "usb"
        target.mkdir()
        self.store.set_storage(self.storage)
        with patch.object(mod.tempfile, "mkstemp", side_effect=PermissionError()):
            with self.assertRaises(mod.OfflineError):
                self.store.set_storage(target)
        self.assertEqual(self.store.storage(), str(self.storage))
        self.assertEqual(list(target.iterdir()), [])
        self.store.set_storage(target)
        self.assertEqual(list(target.iterdir()), [])

    def test_removed_usb_is_not_recreated(self):
        self.store.set_storage(self.storage)
        row = self.transfer()
        self.storage.rename(self.root / "usb-unplugged")
        with self.assertRaises(mod.OfflineError):
            self.store.storage()
        self.assertFalse(self.store.get(row["id"])["available"])
        self.assertFalse(self.store.remove(row["id"]))
        with self.assertRaises(mod.OfflineError):
            self.transfer()
        self.assertFalse(self.storage.exists())

    def test_usb_mountpoint_replaced_is_rejected(self):
        self.store.set_storage(self.storage)
        self.storage.rename(self.root / "usb-unplugged")
        self.storage.mkdir()
        with self.assertRaises(mod.OfflineError):
            self.transfer()
        self.assertFalse((self.storage / "Hlemist.kino-offline").exists())

    def test_missing_storage_refused(self):
        with self.assertRaises(mod.OfflineError):
            self.store.set_storage(self.root / "missing")
        self.assertFalse((self.root / "missing").exists())

    def test_corrupt_manifest_preserved(self):
        self.manifest.parent.mkdir()
        self.manifest.write_bytes(b"{broken")
        with self.assertRaises(mod.OfflineError):
            self.transfer()
        self.assertEqual(self.manifest.read_bytes(), b"{broken")

    def test_tampered_manifest_path_rejected(self):
        row = self.transfer()
        data = json.loads(self.manifest.read_text())
        data["items"][0]["path"] = str(self.source)
        self.manifest.write_text(json.dumps(data))
        with self.assertRaises(mod.OfflineError):
            self.store.remove(row["id"])
        self.assertEqual(self.source.read_bytes(), VIDEO)

    def test_remove_owned_file_only(self):
        row = self.transfer()
        self.assertFalse(self.store.remove("made-up"))
        self.assertTrue(self.store.remove(row["id"]))
        self.assertFalse(pathlib.Path(row["path"]).exists())
        self.assertTrue(self.source.exists())
        self.assertEqual(self.store.entries(), [])

    def test_replace_file_is_not_removed(self):
        row = self.transfer()
        target = pathlib.Path(row["path"])
        target.rename(target.with_name("original-held"))
        target.write_bytes(VIDEO)
        self.assertFalse(self.store.get(row["id"])["available"])
        self.assertFalse(self.store.remove(row["id"]))
        self.assertTrue(target.exists())

    @unittest.skipUnless(hasattr(os, "symlink") and os.name != "nt", "symlink platform")
    def test_symlink_storage_subdir_refused(self):
        external = self.root / "unsafe"
        external.mkdir()
        (self.storage / "Hlemist.kino-offline").symlink_to(external, target_is_directory=True)
        with self.assertRaises(mod.OfflineError):
            self.transfer()
        self.assertEqual(list(external.iterdir()), [])

    @unittest.skipUnless(hasattr(os, "symlink") and os.name != "nt", "symlink platform")
    def test_symlink_destination_not_removed(self):
        row = self.transfer()
        target = pathlib.Path(row["path"])
        target.unlink()
        target.symlink_to(self.source)
        self.assertFalse(self.store.remove(row["id"]))
        self.assertTrue(target.is_symlink())
        self.assertTrue(self.source.exists())

    def test_manifest_symlink_rejected(self):
        if os.name == "nt":
            self.skipTest("symlink privilege")
        self.manifest.parent.mkdir()
        sentinel = self.root / "sentinel"
        sentinel.write_text("NOT A MANIFEST")
        self.manifest.symlink_to(sentinel)
        with self.assertRaises(mod.OfflineError):
            self.transfer()
        self.assertEqual(sentinel.read_text(), "NOT A MANIFEST")

    def test_local_non_video_signature_rejected(self):
        self.source.write_bytes(b"not video")
        with self.assertRaises(mod.OfflineError):
            self.transfer()
        self.assertFalse(any(self.managed().glob("*")))

    def test_remote_non_video_mime_rejected(self):
        with self.mock_http(Response(mime="text/html")):
            with self.assertRaises(mod.OfflineError):
                self.store.download(SRC_URL, "Test", "movies")
        self.assertEqual(self.store.entries(), [])

    def test_remote_missing_length_rejected(self):
        with self.mock_http(Response(size=False)):
            with self.assertRaises(mod.OfflineError):
                self.store.download(SRC_URL, "Test", "movies")

    def test_remote_wrong_length_cleanup(self):
        for size in (len(VIDEO) + 10, len(VIDEO) - 10):
            with self.subTest(size=size), self.mock_http(Response(size=size)):
                with self.assertRaises(mod.OfflineError):
                    self.store.download(SRC_URL, "Test", "movies")
                self.assertFalse(any(self.managed().glob("*")))

    def test_url_credentials_query_playlist_and_non_http_rejected(self):
        bad = ["https://user:pass@example.invalid/x.mp4", SRC_URL + "?token=secret", SRC_URL + "#foo",
               "https://example.invalid/stream.m3u8", "https://example.invalid/list.mpd",
               "file:///tmp/x.mp4", "plugin://xyz/x.mp4", "ftp://example.invalid/x.mp4"]
        for url in bad:
            with self.subTest(url=url), patch.object(mod.urllib.request, "build_opener") as opener:
                with self.assertRaises(mod.OfflineError) as error:
                    self.store.download(url, "Test", "movies")
                opener.assert_not_called()
                self.assertNotIn("secret", str(error.exception))

    def test_redirect_unsupported_and_downgrade(self):
        handler = mod._VideoRedirect()
        req = mod.urllib.request.Request(SRC_URL)
        for url in ("file:///x.mp4", "http://example.invalid/x.mp4", SRC_URL + "?token=x"):
            with self.subTest(url=url), self.assertRaises(mod.OfflineError):
                handler.redirect_request(req, None, 302, "", {}, url)

    def test_reentrant_download_blocked(self):
        with self.store._locked():
            with self.assertRaises(mod.OfflineError):
                self.transfer()

    def test_manifest_save_failure_cleans_completed_file(self):
        with patch.object(self.store, "_save", side_effect=mod.OfflineError("test")):
            with self.assertRaises(mod.OfflineError):
                self.transfer()
        self.assertFalse(any(self.managed().glob("*")))

    def test_invalid_type_and_safe_metadata(self):
        with self.assertRaises(mod.OfflineError):
            self.store.download(str(self.source), "Test", "music")
        with self.assertRaises(mod.OfflineError):
            self.store.download(str(self.source), "Test\nline", "movies")
        self.assertEqual(self.store.entries(), [])

    def test_removal_save_failure_restores_file(self):
        row = self.transfer()
        with patch.object(self.store, "_save", side_effect=mod.OfflineError("test")):
            with self.assertRaises(mod.OfflineError):
                self.store.remove(row["id"])
        self.assertTrue(pathlib.Path(row["path"]).is_file())
        self.assertTrue(self.store.get(row["id"])["available"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
