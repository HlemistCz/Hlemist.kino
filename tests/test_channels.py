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

    def package(self, marked=False):
        archive = self.root/(c.PLUGIN+"-0.6.2.13.zip")
        with zipfile.ZipFile(archive, "w") as z:
            for p in PLUGIN_ROOT.rglob("*"):
                if p.is_file():
                    z.write(p, p.relative_to(PLUGIN_ROOT.parent))
            if marked:
                z.writestr(c.PLUGIN+"/channel.txt", "beta")
        return archive

    def test_stable_guard(self):
        with self.assertRaisesRegex(ValueError, "Invalid channel"):
            c.catalog(self.package(True))

    def test_rejects_other_channel(self):
        import hashlib
        raw = c.catalog(self.package()).replace(b'repository.hlemistkino',b'repository.hlemistkino.beta')
        with patch.object(updates,"_read",side_effect=[raw, hashlib.sha256(raw).hexdigest().encode()]):
            with self.assertRaisesRegex(ValueError, "channel"):
                updates.check_version(c.STABLE)

    def test_public_update_and_manual_rollback(self):
        import hashlib
        archive = self.package()
        raw = c.catalog(archive)
        self.assertEqual(updates.URL,c.BASE+"addons.xml")
        for installed in (c.STABLE, c.MIN_BETA, "0.5.2.26", "0.6.0", "0.6.0.1", "0.6.1", "0.6.1.1", "0.6.1.2", "0.6.1.3", "0.6.1.4", "0.6.1.5", "0.6.1.6", "0.6.1.7", "0.6.1.8", "0.6.1.9", "0.6.1.10", "0.6.1.11", "0.6.1.12", "0.6.1.13", "0.6.1.14", "0.6.1.15", "0.6.1.16", "0.6.2.7", "0.6.2.8", "0.6.2.9", "0.6.2.10", "0.6.2.11", "0.6.2.12", "0.6.2.13"):
            with patch.object(updates, "_read", side_effect=[raw,hashlib.sha256(raw).hexdigest().encode()]):
                self.assertEqual(updates.check_version(installed), ("0.6.2.13",installed!="0.6.2.13"))
        profile = self.root/"userdata"/"addon_data"/c.PLUGIN/"mylist.json"
        profile.parent.mkdir(parents=True)
        profile.write_bytes(b'[{"name":"Sample"}]')
        addon = self.root/"addons"/c.PLUGIN
        old = c.previous()
        for package, expected in ((old,c.STABLE),(archive,"0.6.2.13"),(old,c.STABLE)):
            if addon.exists():
                shutil.rmtree(addon)
            with zipfile.ZipFile(package) as z:
                z.extractall(addon.parent)
            self.assertEqual(ET.parse(addon/"addon.xml").getroot().get("version"),expected)
            self.assertFalse((addon/"channel.txt").exists())
            self.assertEqual(profile.read_bytes(),b'[{"name":"Sample"}]')


if __name__ == "__main__":
    unittest.main()
