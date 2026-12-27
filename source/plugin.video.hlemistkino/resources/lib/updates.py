"""Read-only release check; no installation or credential transmission."""
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
import re
from urllib.request import urlopen, Request

BASE_URL = 'https://hlemistcz.github.io/Hlemist.kino/'
BETA = (Path(__file__).resolve().parents[2] / 'channel.txt').is_file()
if BETA:
    BASE_URL += 'beta/'
URL = BASE_URL + 'addons.xml'
PATTERN = re.compile(r'plugin\.video\.hlemistkino-(\d+(?:\.\d+){1,3})\.zip\Z')

def version_key(value):
    if not re.fullmatch(r'\d+(?:\.\d+){1,3}', value):
        raise ValueError('Invalid version')
    return tuple(int(x) for x in value.split('.')) + (0,) * (4-len(value.split('.')))

def latest_version(entries):
    versions = []
    for item in entries:
        if isinstance(item, dict) and item.get('type') == 'file':
            match = PATTERN.fullmatch(str(item.get('name', '')))
            if match:
                versions.append(match.group(1))
    if not versions:
        raise ValueError('No packages')
    return max(versions, key=version_key)

def _read(url, limit):
    request = Request(url, headers={"User-Agent": "HlemistKino-update-check",
                                    "Cache-Control": "no-cache"})
    with urlopen(request, timeout=8) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Response too large")
    return raw

def check_version(current):
    # Read the same public index as Kodi, not the staging packages directory.
    raw = _read(URL, 2000000)
    checksum = _read(BASE_URL + "checksum.txt", 1024).decode("ascii").strip().lower()
    if not re.fullmatch(r"[a-f0-9]{64}", checksum) or hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError("Repository index checksum mismatch")
    root = ET.fromstring(raw)
    repos = [a.get("id") for a in root.findall("addon")
             if (a.get("id") or "").startswith("repository.")]
    expected = "repository.hlemistkino.beta" if BETA else "repository.hlemistkino"
    if repos != [expected]:
        raise ValueError("Wrong update channel")
    nodes = root.findall("./addon[@id='plugin.video.hlemistkino']")
    if len(nodes) != 1:
        raise ValueError("Invalid repository index")
    latest = nodes[0].attrib["version"]
    return latest, version_key(latest) > version_key(current)
