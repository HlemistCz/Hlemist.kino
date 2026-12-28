"""Build the normal HK catalog from a tested archive."""
import hashlib
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "plugin.video.hlemistkino"
REPO = "repository.hlemistkino"
BASE = "https://hlemistcz.github.io/Hlemist.kino/"
STABLE = "0.5.2.25"
MIN_BETA = "0.5.2.23"
ROLLBACK = "e7ef8b66709b2708dc9b63d4118a55abcd343cec8241d7018546ffe057a875b4"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def version(value):
    require(re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){1,3}", value), "Invalid version")
    return tuple(map(int, value.split("."))) + (0,) * (3-value.count("."))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def previous():
    path = ROOT/"docs"/PLUGIN/(PLUGIN+"-"+STABLE+".zip")
    require(digest(path) == ROLLBACK, "Rollback archive changed")
    return path


def catalog(archive):
    previous()
    with zipfile.ZipFile(archive) as z:
        require(not z.testzip() and PLUGIN+"/channel.txt" not in z.namelist(), "Invalid channel")
        plugin = ET.fromstring(z.read(PLUGIN+"/addon.xml"))
        v = plugin.attrib["version"]
        require(plugin.get("id") == PLUGIN and archive.name == PLUGIN+"-"+v+".zip", "Wrong package")
        require(version(v) > version(MIN_BETA), "Version collision")
    index = ET.parse(ROOT/"docs"/"addons.xml").getroot()
    require([a.get("id") for a in index] == [PLUGIN, REPO], "Wrong channel")
    require(index[1].find(".//datadir").text == BASE, "Wrong repository")
    index[0] = plugin
    return ET.tostring(index, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    docs = ROOT/"docs"
    archive, = (ROOT/"audit-output").glob(PLUGIN+"-*.zip")
    raw = catalog(archive)
    for folder in (docs, docs/PLUGIN, ROOT/"packages"):
        target = folder/archive.name
        require(not target.exists() or digest(target) == digest(archive), "Version already exists")
        shutil.copyfile(archive, target)
    (docs/"addons.xml").write_bytes(raw)
    (docs/"addons.xml.md5").write_text(hashlib.md5(raw).hexdigest())
    (docs/"checksum.txt").write_text(hashlib.sha256(raw).hexdigest()+"\n")
    index = docs/"index.html"
    index.write_text(re.sub(r'(addons.xml</a> +)\d+', lambda m:m[1]+str(len(raw)), index.read_text()))
