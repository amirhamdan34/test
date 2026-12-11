"""Verify the golden 1.7 files, snapshot old settings, package Auto 2.3."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile

source=Path(__file__).resolve().parents[1]
root=source.parent
sha=lambda data:hashlib.sha256(data).hexdigest()
record=json.loads((root/'CALISAN_SURUM_1_7.json').read_text(encoding='utf-8-sig'))
golden=Path(record['archive'])
assert sha(golden.read_bytes())==record['sha256'],'Golden archive changed'
with zipfile.ZipFile(golden) as z:
    entry=next(n for n in z.namelist() if n.endswith('CALISAN_SURUM_KAYDI.json'))
    manifest=json.loads(z.read(entry))
    for name,digest in manifest['files'].items():
        relative=Path(*Path(name).parts[1:])
        assert sha((Path(record['source'])/relative).read_bytes())==digest,name
print('Golden 1.7 unchanged:',len(manifest['files']),'files')

old_record=json.loads((root/'PicoCamera_2_7_KORUMA_KAYDI.json').read_text(encoding='utf-8'))
assert sha(Path(old_record['archive']).read_bytes())==old_record['archive_sha256'],'2.7 archive changed'
with zipfile.ZipFile(old_record['archive']) as z:
    previous=json.loads(z.read('PicoCamera_Auto_V2/SURUM_2_7.json'))
    for entry in previous['files']:
        assert sha((root/entry['path']).read_bytes())==entry['sha256'],entry['path']
print('2.7 source/archive preserved:',len(previous['files']),'files')

archive=root/'PicoCamera_Auto_2_8_1.zip'
files=[]
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
    for p in sorted(source.rglob('*')):
        if not p.is_file() or any(part in ('.venv','__pycache__','.git') for part in p.relative_to(source).parts):continue
        if p.suffix in ('.pyc','.zip'):continue
        name=(Path(source.name)/p.relative_to(source)).as_posix()
        z.write(p,name)
        files.append(dict(path=name,sha256=sha(p.read_bytes())))
    z.writestr(source.name+'/SURUM_2_8_1.json',json.dumps(dict(version='2.8.1',firmware='PicoCamera-2.3-PATH',protocol=5,files=files),ensure_ascii=False,indent=2))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for f in files:assert sha(z.read(f['path']))==f['sha256']
print('Auto 2.8.1 packaged and verified:',len(files),'files;',archive.stat().st_size,'bytes')
