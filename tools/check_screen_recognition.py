"""Offline audit of the 21 user frames. Never opens a camera or serial port."""
from pathlib import Path
import sys,time,json,hashlib
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from system_vision import SystemVision
from auto_vision import screen_crop
folder=Path(__file__).resolve().parents[1]/'assets/system_references'
v=SystemVision(folder)
report=dict(version='2.4',date='2026-11-26',pages=[],begin_orientations=[])
for stage,row in v.manifest.items():
    image=Image.open(folder/row['source']).convert('RGB')
    rgb=screen_crop(image,row['corners'])
    start=time.perf_counter();d=v.classify(rgb)
    print(stage,d['stage'],round(d['score'],3),round(time.perf_counter()-start,3))
    assert d['stage']==stage,(stage,d)
    report['pages'].append(dict(expected=stage,detected=d['stage'],score=float(d['score']),
                               source=row['source'],sha256=hashlib.sha256((folder/row['source']).read_bytes()).hexdigest()))
row=v.manifest['begin'];image=Image.open(folder/row['source']).convert('RGB')
for shift in range(4):
    corners=np.roll(np.array(row['corners']),shift,axis=0).tolist()
    ordered,rgb,d=v.orient_screen(image,corners)
    assert d['stage']=='begin' and d['orientation_verified'],(shift,d)
    target=v.button('begin',rgb)
    from screen_reference import crop_to_raw
    raw=crop_to_raw(target,ordered,rgb.shape)
    assert 780<raw[0]<880 and 270<raw[1]<430,raw
    print('Begin corner rotation',shift,'->',d['stage'],'raw target',raw)
    report['begin_orientations'].append(dict(rotation=shift,stage=d['stage'],target=list(raw)))
(folder/'validation_2_4.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
