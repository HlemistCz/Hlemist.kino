"""Offline staging only. Never publish or write to docs/ or packages/."""
import hashlib
from pathlib import Path
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "plugin.video.hlemistkino"
REPO = "repository.hlemistkino"
BASE = "https://hlemistcz.github.io/Hlemist.kino/"
STABLE = "0.5.2.19"
MIN_BETA = "0.5.2.21"
ROLLBACK = "b79a0745e5fb13f08239e4da89d54d25f7bf5bf00ab8d77c2e53604ad3d0bb99"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def version(value):
    require(re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){1,3}", value), "Invalid version")
    return tuple(map(int, value.split("."))) + (0,) * (3-value.count("."))


def guard(source, packages):
    require(not (source/"channel.txt").exists(), "Test source blocked")
    require(ET.parse(source/"addon.xml").getroot().get("version") == STABLE, "Unapproved source")
    for path in packages.glob("*.zip"):
        with zipfile.ZipFile(path) as z:
            node = ET.fromstring(z.read(PLUGIN+"/addon.xml"))
            require(PLUGIN+"/channel.txt" not in z.namelist(), "Test archive blocked")
            require(version(node.attrib["version"]) <= version(STABLE), "Unapproved package")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stable(docs):
    index = docs/"addons.xml"
    require(digest(index) == (docs/"checksum.txt").read_text().strip(), "Stable index mismatch")
    nodes = ET.parse(index).getroot().findall("addon")
    require([n.get("id") for n in nodes] == [PLUGIN, REPO], "Stable channel collision")
    require(nodes[0].get("version") == STABLE, "Stable version changed")
    path = docs/PLUGIN/(PLUGIN+"-"+STABLE+".zip")
    require(digest(path) == ROLLBACK, "Rollback archive changed")
    with zipfile.ZipFile(path) as z:
        require(not z.testzip() and PLUGIN+"/channel.txt" not in z.namelist(), "Invalid rollback")
        node = ET.fromstring(z.read(PLUGIN+"/addon.xml"))
        require(node.get("id") == PLUGIN and node.get("version") == STABLE, "Wrong rollback target")
    return nodes[1], path


def stage(archive, out):
    repo, rollback = stable(ROOT/"docs")
    with zipfile.ZipFile(archive) as z:
        require(not z.testzip() and z.read(PLUGIN+"/channel.txt").strip() == b"beta", "Invalid beta")
        plugin = ET.fromstring(z.read(PLUGIN+"/addon.xml"))
        v = plugin.attrib["version"]
        require(plugin.get("id") == PLUGIN and archive.name == PLUGIN+"-"+v+".zip", "Wrong package")
        require(version(v) > max(version(STABLE), version(MIN_BETA)), "Beta version collision")
    rid = REPO+".beta"
    repo.attrib.update(id=rid, name="Hlemist.kino BETA", version="0.1.0")
    ext = repo.find("extension[@point='xbmc.addon.repository']")
    ext.set("name", repo.get("name"))
    for tag, suffix in (("info","addons.xml"), ("checksum","checksum.txt"), ("datadir","")):
        ext.find("dir/"+tag).text = BASE+"beta/"+suffix
    repo.find(".//summary").text = "Testovací repozitář Hlemist.kino"
    repo.find(".//description").text = "Pouze pro testery se zálohou profilu."
    index = ET.Element("addons")
    index.extend([plugin, repo])
    require(not out.exists(), "Use a fresh staging directory")
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        target = Path(tmp)/"candidate"
        beta = target/"beta"
        (beta/PLUGIN).mkdir(parents=True)
        (beta/rid).mkdir()
        shutil.copyfile(archive, beta/PLUGIN/archive.name)
        installer = rid+"-0.1.0.zip"
        with zipfile.ZipFile(beta/rid/installer, "w") as z:
            z.writestr(rid+"/addon.xml", ET.tostring(repo, encoding="utf-8", xml_declaration=True))
        shutil.copyfile(beta/rid/installer, beta/installer)
        (beta/"index.html").write_text('<html><body><a href="{0}">{0}</a></body></html>'.format(installer))
        ET.ElementTree(index).write(beta/"addons.xml", encoding="utf-8", xml_declaration=True)
        (beta/"checksum.txt").write_text(digest(beta/"addons.xml")+"\n")
        shutil.copyfile(rollback, target/rollback.name)
        files = sorted(p for p in target.rglob("*") if p.is_file())
        (target/"SHA256.txt").write_text("".join(digest(p)+"  "+p.relative_to(target).as_posix()+"\n" for p in files))
        target.rename(out)


if __name__ == "__main__":
    source = ROOT/"source"/PLUGIN
    if sys.argv[1:] == ["--guard"]:
        guard(source, ROOT/"packages")
    else:
        folder = ROOT/"audit-output"
        current = ET.parse(source/"addon.xml").getroot().attrib["version"]
        stage(folder/(PLUGIN+"-"+current+".zip"), folder/"channels")
