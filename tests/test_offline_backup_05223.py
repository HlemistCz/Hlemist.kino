"""Private offline snapshot tests, no network or external media."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

ROOT = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(ROOT))
from resources.lib import profile_backup, profiles, offline_store
from resources.lib.offline_queue import OfflineQueue
from resources.lib.offline_library import OfflineLibrary

VIDEO = b"\x00\x00\x00\x18ftypisom" + b"A" * 1024
REMOTE = "https://example.invalid/private-source-key/owned.mp4"


def png():
    def chunk(t, v):
        return struct.pack(">I", len(v)) + t + v + struct.pack(">I", zlib.crc32(t + v) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0\0\0\0")) + chunk(b"IEND", b""))


class OfflineBackups(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.media = self.root / "media"
        self.media.mkdir()
        self.source = self.root / "private-local-source.mp4"
        self.source.write_bytes(VIDEO)
        self.poster = self.root / "private-poster.png"
        self.poster.write_bytes(png())
        self.store, self.queue, self.lib = self.parts("main")
        self.addCleanup(patch.stopall)
        patch.object(offline_store, "_disk_free", return_value=2**40).start()

    def parts(self, identity):
        directory = Path(profiles.directory(str(self.root), identity))
        store = offline_store.OfflineStore(directory / "offline-index.json", self.media)
        queue = OfflineQueue(directory / "offline-queue.json", store)
        library = OfflineLibrary(directory / "offline-library.json", store, profile_id=identity)
        return store, queue, library

    def finished(self, store=None, queue=None, lib=None):
        store, queue, lib = store or self.store, queue or self.queue, lib or self.lib
        job = queue.enqueue(str(self.source), "Synthetic", "movies")
        self.assertTrue(queue.work_once())
        stored = store.get(job["id"])
        self.assertTrue(stored["available"])
        lib.save_position(job["id"], 20, 100)
        lib.set_metadata(job["id"], title="Metadata", poster_path=self.poster)
        return job, stored

    def backup(self):
        path = profile_backup.create(str(self.root), "0.5.2.23")
        self.addCleanup(lambda: Path(path).unlink(missing_ok=True))
        return zipfile.ZipFile(path)

    def test_roundtrip_same_root_without_sources_or_video(self):
        job, item = self.finished()
        self.lib.request_play(job["id"], "main", True)
        pending = self.queue.enqueue(REMOTE, "Pending", "series", season=1, episode=1)
        self.queue.enqueue(str(self.source), "Another", "series", season=2, episode=3)
        prior = Path(self.queue.queue_path).read_bytes()
        (self.root / "settings.xml").write_text("PRIVATE PROVIDER TOKEN")
        with self.backup() as z:
            names = z.namelist()
            for name in profile_backup.OFFLINE_FILES:
                self.assertIn(name, names)
            self.assertTrue(any(name.endswith(".png") for name in names))
            self.assertFalse(any(name.endswith((".mp4", ".part", ".lock", "settings.xml")) for name in names))
            archived = b"".join(z.read(n) for n in names)
            self.assertNotIn(REMOTE.encode(), archived)
            self.assertNotIn(str(self.source).encode(), archived)
            self.assertNotIn(b"PRIVATE PROVIDER TOKEN", archived)
            self.assertEqual(Path(self.queue.queue_path).read_bytes(), prior)
            manifest = json.loads(z.read("snapshot-manifest.json"))
            for name, digest in manifest["files"].items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(), digest)
            self.assertEqual(len(manifest["offline_interrupted"]), 2)
            self.assertEqual(json.loads(z.read("offline-library.json"))["ticket"], None)
            for name in manifest["files"]:
                if name.startswith("offline-"):
                    z.extract(name, self.root)
        self.assertTrue(self.store.get(job["id"])["available"])
        self.assertEqual(Path(item["path"]).read_bytes(), VIDEO)
        self.assertEqual(self.lib.position(job["id"]), (20, 100))
        self.assertTrue(Path(self.lib.metadata(job["id"])["poster"]).is_file())
        jobs = {j["id"]: j for j in self.queue.jobs()}
        self.assertEqual(jobs[job["id"]]["state"], "completed")
        self.assertEqual(jobs[pending["id"]]["state"], "cancelled")
        self.assertFalse(self.queue.resume(pending["id"]))
        self.assertFalse(self.queue.retry(pending["id"]))
        new_job = self.queue.enqueue(REMOTE, "Pending", "series", season=1, episode=1)
        self.assertNotEqual(new_job["id"], pending["id"])

    def test_pending_part_not_removed_by_restored_queue(self):
        pending = self.queue.enqueue(str(self.source), "Pending", "movies")
        # Use the actual staging API to create a private part, then simulate
        # a paused checkpoint without recording synthetic download completion.
        self.queue._transition(pending["id"], ("queued",), "running")
        path, _ = self.queue._stage(self.queue._current(pending["id"]))
        self.queue.pause(pending["id"])
        Path(path).write_bytes(VIDEO[:16])
        with self.backup() as z:
            self.assertIn(pending["id"], [x["id"] for x in json.loads(z.read("snapshot-manifest.json"))["offline_interrupted"]])
            z.extract("offline-queue.json", self.root)
        self.assertFalse(self.queue.work_once())
        self.assertEqual(Path(path).read_bytes(), VIDEO[:16])

    def test_archived_adult_and_child_isolation(self):
        adult = profiles.create(str(self.root), "Adult", "main")
        store, queue, lib = self.parts(adult)
        job, _ = self.finished(store, queue, lib)
        child = profiles.create(str(self.root), "Child", "main", child=True, pin="123456")
        profiles.archive(str(self.root), "main", adult, "123456")
        child_dir = self.root / "viewers" / child
        child_dir.mkdir(parents=True, exist_ok=True)
        (child_dir / "offline-index.json").write_text("should not be exported")
        with self.backup() as z:
            names = z.namelist()
            self.assertTrue(all("viewers/" + adult + "/" + name in names for name in profile_backup.OFFLINE_FILES))
            self.assertFalse(any(name.startswith("viewers/" + child + "/offline-") for name in names))
            adult_meta = json.loads(z.read("viewers/" + adult + "/offline-library.json"))
            self.assertIn(job["id"], adult_meta["rows"])
            self.assertNotIn("offline-library.json", names)

    def test_worker_busy_and_corruption_fail_closed(self):
        self.queue.enqueue(REMOTE, "Pending", "movies")
        with self.queue._worker._locked():
            with self.assertRaises(ValueError):
                profile_backup.create(str(self.root), "0.5.2.23")
        self.assertFalse(list(self.root.rglob("*.zip")))
        path = Path(self.queue.queue_path)
        path.write_text("{bad")
        with self.assertRaises(ValueError):
            profile_backup.create(str(self.root), "0.5.2.23")
        self.assertEqual(path.read_text(), "{bad")
        self.assertFalse(list(self.root.rglob("*.zip")))

    def test_symlink_and_hardlink_rejected(self):
        foreign = self.root / "foreign.json"
        foreign.write_text('{"private":"not for backup"}')
        path = Path(self.store.manifest_path)
        try:
            path.symlink_to(foreign)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink unsupported")
        with self.assertRaises(ValueError):
            profile_backup.create(str(self.root), "0.5.2.23")
        path.unlink()
        import os
        try:
            os.link(foreign, path)
        except OSError:
            self.skipTest("Hard links unsupported")
        with self.assertRaises(ValueError):
            profile_backup.create(str(self.root), "0.5.2.23")
        self.assertEqual(foreign.read_text(), '{"private":"not for backup"}')
        self.assertFalse(list(self.root.rglob("*.zip")))

    def test_missing_poster_clears_only_snapshot_reference(self):
        job, _ = self.finished()
        Path(self.lib.metadata(job["id"])["poster"]).unlink()
        live = Path(self.lib.path).read_bytes()
        with self.backup() as z:
            manifest = json.loads(z.read("snapshot-manifest.json"))
            self.assertEqual(len(manifest["offline_omitted_posters"]), 1)
            row = json.loads(z.read("offline-library.json"))["rows"][job["id"]]
            self.assertEqual((row["poster"], row["poster_hash"]), ("", ""))
            self.assertEqual(row["title"], "Metadata")
        self.assertEqual(Path(self.lib.path).read_bytes(), live)


    def test_corrupt_poster_clears_only_snapshot_reference(self):
        job, _ = self.finished()
        Path(self.lib.metadata(job["id"])["poster"]).write_bytes(b"bad")
        live = Path(self.lib.path).read_bytes()
        with self.backup() as z:
            manifest = json.loads(z.read("snapshot-manifest.json"))
            self.assertEqual(len(manifest["offline_omitted_posters"]), 1)
            row = json.loads(z.read("offline-library.json"))["rows"][job["id"]]
            self.assertEqual((row["poster"], row["poster_hash"]), ("", ""))
            self.assertEqual(row["title"], "Metadata")
        self.assertEqual(Path(self.lib.path).read_bytes(), live)


if __name__ == "__main__":
    unittest.main()
