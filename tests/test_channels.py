"""Channel isolation and offline replacement, without launching Kodi."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

PLUGIN_ROOT = Path(sys.argv.pop(1)).resolve()
sys.path[:0] = [str(PLUGIN_ROOT), str(Path(__file__).resolve().parents[1]/"tools")]
import channels as c
from resources.lib import updates


class Channels(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_numeric_order(self):
        self.assertGreater(c.version("0.5.2.10"), c.version("0.5.2.9"))
        self.assertEqual(c.version("0.6.0"), c.version("0.6.0.0"))
        for bad in ("0.5.2.021", "0.5.2.21-beta", "0.5.2.21.1"):
            with self.assertRaises(ValueError):
                c.version(bad)

    def test_stable_guard(self):
        with self.assertRaisesRegex(ValueError, "Test source"):
            c.guard(PLUGIN_ROOT, c.ROOT/"packages")
        _, old = c.stable(c.ROOT/"docs")
        with zipfile.ZipFile(old) as z:
            (self.root/"addon.xml").write_bytes(z.read(c.PLUGIN+"/addon.xml"))
        c.guard(self.root, c.ROOT/"packages")
        with zipfile.ZipFile(self.root/"accident.zip", "w") as z:
            z.write(PLUGIN_ROOT/"addon.xml", c.PLUGIN+"/addon.xml")
        with self.assertRaisesRegex(ValueError, "Unapproved package"):
            c.guard(self.root, self.root)

    def test_beta_rejects_valid_stable_index(self):
        docs = c.ROOT/"docs"
        with patch.object(updates, "_read", side_effect=[(docs/x).read_bytes() for x in ("addons.xml","checksum.txt")]):
            with self.assertRaisesRegex(ValueError, "channel"):
                updates.check_version(c.STABLE)

    def test_beta_and_manual_rollback(self):
        v = ET.parse(PLUGIN_ROOT/"addon.xml").getroot().get("version")
        archive = self.root/(c.PLUGIN+"-"+v+".zip")
        with zipfile.ZipFile(archive, "w") as z:
            for p in PLUGIN_ROOT.rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(PLUGIN_ROOT.parent))
        out = self.root/"staging"
        c.stage(archive, out)
        beta = out/"beta"
        repo_id = c.REPO+".beta"
        nodes = ET.parse(beta/"addons.xml").getroot().findall("addon")
        self.assertEqual([x.get("id") for x in nodes], [c.PLUGIN,repo_id])
        with zipfile.ZipFile(next(beta.glob("*.zip"))) as z:
            repo = ET.fromstring(z.read(repo_id+"/addon.xml"))
        self.assertEqual(repo.get("id"), repo_id)
        self.assertEqual([x.text for x in repo.find("./extension/dir")],
                         [c.BASE+"beta/"+s for s in ("addons.xml","checksum.txt","")])
        self.assertEqual(updates.URL,c.BASE+"beta/addons.xml")
        with patch.object(updates,"_read",side_effect=[(beta/x).read_bytes() for x in ("addons.xml","checksum.txt")]):
            self.assertEqual(updates.check_version(c.MIN_BETA),(v,True))
        profile = self.root/"userdata"/"addon_data"/c.PLUGIN/"mylist.json"
        profile.parent.mkdir(parents=True)
        profile.write_bytes(b'[{"name":"Sample"}]')
        addon = self.root/"addons"/c.PLUGIN
        old = next(out.glob("*.zip"))
        self.assertEqual(c.digest(old), c.ROLLBACK)
        for package, expected in ((old,c.STABLE),(beta/c.PLUGIN/archive.name,v),(old,c.STABLE)):
            if addon.exists():
                shutil.rmtree(addon)
            with zipfile.ZipFile(package) as z:
                z.extractall(addon.parent)
            self.assertEqual(ET.parse(addon/"addon.xml").getroot().get("version"),expected)
            self.assertEqual((addon/"channel.txt").exists(),expected==v)
            self.assertEqual(profile.read_bytes(),b'[{"name":"Sample"}]')


if __name__ == "__main__":
    unittest.main()
