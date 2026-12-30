"""Build and verify 0.6.2.7 without altering previous packages or the repository ID."""
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

from regression import package, PLUGIN, ROOT

VERSION='0.6.2.7'
PREVIOUS='0.6.2.6'
ARCHIVE=f'{PLUGIN}-{VERSION}.zip'
DOCS=ROOT/'docs'
SOURCE=ROOT/'source'/PLUGIN


def verify():
    zpath=DOCS/ARCHIVE
    raw=zpath.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    assert (DOCS/f'SHA256-{VERSION}.txt').read_text().split()==[digest,ARCHIVE]
    assert (DOCS/PLUGIN/ARCHIVE).read_bytes()==raw
    assert (ROOT/'packages'/ARCHIVE).read_bytes()==raw
    data=(DOCS/'addons.xml').read_bytes()
    assert hashlib.sha256(data).hexdigest()==(DOCS/'checksum.txt').read_text().strip()
    assert hashlib.md5(data).hexdigest()==(DOCS/'addons.xml.md5').read_text().strip()
    root=ET.fromstring(data)
    assert [(a.get('id'),a.get('version')) for a in root]==[(PLUGIN,VERSION),('repository.hlemistkino','0.1.1')]
    assert root[1].find('.//datadir').text=='https://hlemistcz.github.io/Hlemist.kino/'
    with zipfile.ZipFile(zpath) as z, tempfile.TemporaryDirectory() as temp:
        assert z.testzip() is None
        assert ET.tostring(ET.fromstring(z.read(PLUGIN+'/addon.xml')))==ET.tostring(root[0])
        expected={p.relative_to(SOURCE.parent).as_posix() for p in SOURCE.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.pyo')}
        assert set(z.namelist())==expected
        assert not any('/userdata/' in p or '/addon_data/' in p or p.endswith(('.db','.sqlite','.pyc')) for p in expected)
        for p in expected: assert (ROOT/'source'/p).read_bytes()==z.read(p),p
        z.extractall(temp)
        installed=Path(temp)/PLUGIN
        subprocess.run([sys.executable,'-B',str(ROOT/'tests/test_release_0627.py'),str(installed)],check=True)
        subprocess.run([sys.executable,'-B',str(ROOT/'tests/test_docs_06116.py'),str(installed)],check=True)
        sys.path.insert(0,str(installed))
        from resources.lib import updates
        for version in ('0.6.1.16','0.6.2.4',PREVIOUS,VERSION):
            with patch.object(updates,'_read',side_effect=[data,(DOCS/'checksum.txt').read_bytes()]):
                assert updates.check_version(version)==(VERSION,version!=VERSION)
    print('Verified SHA-256:',digest)


def build():
    old=(DOCS/'addons.xml').read_bytes()
    assert hashlib.sha256(old).hexdigest()==(DOCS/'checksum.txt').read_text().strip()
    assert hashlib.md5(old).hexdigest()==(DOCS/'addons.xml.md5').read_text().strip()
    root=ET.fromstring(old)
    assert [(a.get('id'),a.get('version')) for a in root]==[(PLUGIN,PREVIOUS),('repository.hlemistkino','0.1.1')]
    root[0]=ET.parse(SOURCE/'addon.xml').getroot()
    assert root[0].get('version')==VERSION and root[0].get('id')==PLUGIN
    with tempfile.TemporaryDirectory() as temp:
        archive=package(Path(temp));assert archive.name==ARCHIVE
        digest=hashlib.sha256(archive.read_bytes()).hexdigest()
        for folder in (DOCS,DOCS/PLUGIN,ROOT/'packages'):
            folder.mkdir(parents=True,exist_ok=True)
            target=folder/ARCHIVE
            assert not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest()==digest, 'Version already exists'
            shutil.copyfile(archive,target)
        (DOCS/f'SHA256-{VERSION}.txt').write_text(f'{digest}  {ARCHIVE}\n')
    data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    (DOCS/'addons.xml').write_bytes(data)
    (DOCS/'checksum.txt').write_text(hashlib.sha256(data).hexdigest()+'\n')
    (DOCS/'addons.xml.md5').write_text(hashlib.md5(data).hexdigest())
    p=DOCS/'index.html'
    p.write_text(re.sub(r'(addons\.xml</a>\s+)\d+ B',lambda m:m[1]+str(len(data))+' B',p.read_text()))
    verify()

if __name__=='__main__':
    if sys.argv[1:]==['--verify']: verify()
    elif not sys.argv[1:]: build()
    else: raise SystemExit('Usage: build_0627_release.py [--verify]')
