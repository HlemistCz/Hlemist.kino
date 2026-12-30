import hashlib, pathlib, shutil, stat, sys, zipfile, re
from xml.etree import ElementTree as ET
P=pathlib.Path
staging=P(sys.argv[1])
name='plugin.video.hlemistkino'
version='0.6.2.6'
filename=f'{name}-{version}.zip'
raw=b''.join((staging/f'part{i}').read_bytes() for i in range(3))
digest=hashlib.sha256(raw).hexdigest()
assert digest=='0c85af91dbb87adc10ec49e3d41c3aeb3de193e7f11136119b0eb92548cb5bf4'
for p in (P('packages')/filename,P('docs')/filename,P('docs')/name/filename):
    assert not p.exists(),p
    p.write_bytes(raw)
with zipfile.ZipFile(P('packages')/filename) as z:
    assert z.testzip() is None
    assert len(set(z.namelist()))==len(z.namelist())
    for item in z.infolist():
        path=pathlib.PurePosixPath(item.filename)
        assert not path.is_absolute() and path.parts[0]==name and '..' not in path.parts
        assert not stat.S_ISLNK(item.external_attr >> 16)
    src=P('source')/name
    shutil.rmtree(src)
    z.extractall('source')
    for item in z.infolist():
        if not item.is_dir():
            assert (P('source')/item.filename).read_bytes()==z.read(item)
    addon=ET.fromstring(z.read(name+'/addon.xml'))
assert addon.get('version')==version
catalog=P('docs/addons.xml')
root=ET.parse(catalog).getroot()
old=next(a for a in root if a.get('id')==name)
assert old.get('version')=='0.6.1.16'
index=list(root).index(old)
root.remove(old);root.insert(index,addon)
ET.ElementTree(root).write(catalog, encoding='utf-8',xml_declaration=True)
data=catalog.read_bytes()
P('docs/checksum.txt').write_text(hashlib.sha256(data).hexdigest()+'\n')
P('docs/addons.xml.md5').write_text(hashlib.md5(data).hexdigest())
P(f'docs/SHA256-{version}.txt').write_text(digest+'  '+filename+'\n')
indexfile=P('docs/index.html')
indexfile.write_text(re.sub(r'(addons\.xml</a>\s+)\d+ B',lambda m:m.group(1)+str(len(data))+' B',indexfile.read_text()))
notes='''# Hlemist.kino 0.6.2.6 – komunitní vydání

- Rádio odstraněno, včetně závislosti.
- Relax: krb a šest YouTube scén; návod a instalace YouTube prostřednictvím Kodi podle potřeby.
- Platnost verze 60 dní (do 28. 2. 2027); upozornění je informativní.
- Okno po aktualizaci odkazuje na https://hlemist.cz (Discord a další informace).
- Původní ZIP ověřen SHA-256; 34 lokálních testů (statická kontrola a simulace Kodi), z toho 33 přenositelných do repozitáře. Reálné přehrávání a aktualizace na TV, PC a telefonu zatím nepotvrzeny.
- Předchozí balíčky ponechány pro návrat.
'''
P('docs-dev/RELEASE-0626.md').write_text(notes)
readme=P('README.md')
s=readme.read_text()
needle='**[Stáhnout stabilní verzi 0.6.1.16]'
assert needle in s
s=s.replace(needle,'**[Stáhnout 0.6.2.6 – komunitní vydání](https://raw.githubusercontent.com/HlemistCz/Hlemist.kino/main/docs/'+filename+')** · **[Předchozí stabilní verze 0.6.1.16]',1)
s=s.replace('## Instalace přímo v Kodi','[Změny a omezení 0.6.2.6](docs-dev/RELEASE-0626.md)\n\n## Instalace přímo v Kodi',1)
readme.write_text(s)
ch=P('CHANGELOG.md'); s=ch.read_text(); idx=s.index('## 0.6.1.16'); ch.write_text(s[:idx]+notes.replace('# Hlemist.kino 0.6.2.6','## 0.6.2.6',1)+'\n'+s[idx:])
workflow=P('.github/workflows/build-hk.yml')
s=workflow.read_text(); needle="github.event.head_commit.message != 'HK 0.6.1.16 - verified stable catalog'"
assert needle in s
workflow.write_text(s.replace(needle,needle+" && github.event.head_commit.message != 'HK 0.6.2.6 - verified community catalog'",1))
shutil.copyfile(staging/'test_release_0626.py','tests/test_release_0626.py')
shutil.copyfile(staging/'release-0626.yml','.github/workflows/release-0626.yml')
