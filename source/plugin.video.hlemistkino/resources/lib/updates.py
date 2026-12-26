"""Read-only release check; no installation or credential transmission."""
import json
import re
from urllib.request import urlopen, Request

URL = 'https://api.github.com/repos/HlemistCz/Hlemist.kino/contents/packages?ref=main'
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

def check_version(current):
    request = Request(URL, headers={'User-Agent':'HlemistKino-update-check', 'Accept':'application/vnd.github+json'})
    with urlopen(request, timeout=8) as response:
        raw = response.read(2000001)
    if len(raw) > 2000000:
        raise ValueError('Response too large')
    entries = json.loads(raw)
    if not isinstance(entries, list):
        raise ValueError('Invalid package listing')
    latest = latest_version(entries)
    return latest, version_key(latest) > version_key(current)
