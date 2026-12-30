"""Build the official Kodi repository package from the checked-in source."""
import ast, hashlib, io, re, sys, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
root=Path.cwd()
plugin='plugin.video.hlemistkino'
version='0.6.2.21'
src=root/'source'/plugin
docs=root/'docs'
archive=f'{plugin}-{version}.zip'
manifest=ET.parse(src/'addon.xml').getroot()
assert manifest.get('id')==plugin and manifest.get('version')==version
files=sorted(p for p in src.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.pyo'))
for p in files:
    assert not any(x in p.parts for x in ('userdata','addon_data'))
    assert p.suffix not in ('.db','.sqlite')
    if p.suffix=='.py': ast.parse(p.read_text(encoding='utf-8-sig'), filename=str(p), feature_version=(3,8))
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for p in files:
        info=zipfile.ZipInfo(p.relative_to(src.parent).as_posix(),(2026,12,30,0,0,0))
        info.compress_type=zipfile.ZIP_DEFLATED
        info.external_attr=0o100644<<16
        z.writestr(info,p.read_bytes(),compresslevel=9)
raw=buf.getvalue()
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    assert z.testzip() is None
    assert z.read(plugin+'/addon.xml')==(src/'addon.xml').read_bytes()
    assert len(z.namelist())==len(files)
digest=hashlib.sha256(raw).hexdigest()
catalog=(docs/'addons.xml').read_bytes()
assert hashlib.sha256(catalog).hexdigest()==(docs/'checksum.txt').read_text().strip()
tree=ET.fromstring(catalog)
assert tree[0].get('id')==plugin
assert tree[0].get('version') in ('0.6.2.7',version)
tree[0]=manifest
for folder in (docs,docs/plugin,root/'packages'):
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/archive
    assert not target.exists() or target.read_bytes()==raw, 'Existing archive differs'
    target.write_bytes(raw)
data=ET.tostring(tree,encoding='utf-8',xml_declaration=True)
(docs/'addons.xml').write_bytes(data)
(docs/'checksum.txt').write_text(hashlib.sha256(data).hexdigest()+'\n')
(docs/'addons.xml.md5').write_text(hashlib.md5(data).hexdigest())
(docs/f'SHA256-{version}.txt').write_text(f'{digest}  {archive}\n')
p=docs/'index.html'
p.write_text(re.sub(r'(addons\.xml</a>\s+)\d+ B',lambda m:m[1]+str(len(data))+' B',p.read_text()))
print(f'Validated {len(files)} source files; ZIP SHA256 {digest}')
