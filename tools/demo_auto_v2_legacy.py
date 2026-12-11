"""Offline demonstration with provided screenshots. Never opens COM/camera."""
import argparse
from pathlib import Path
import sys
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from auto_flow import AutoFlow
from auto_vision import inspect_flat
from screen_reference import ScreenReferences

parser=argparse.ArgumentParser()
parser.add_argument('--kusur',action='store_true')
args=parser.parse_args()
folder=Path(__file__).resolve().parents[1]/'assets'/'auto_references'
vision=ScreenReferences(folder)
images=dict(vision.images)
for kind in ('black','white'):
    images[kind]=np.array(Image.open(folder/(kind+'.jpeg')).convert('RGB'))
baseline={s:images[s].copy() for s in ('black','white')}
if args.kusur: images['black'][800:810,350:360]=[255,0,0]
actions=[]
now=[0.]
def act(choice):
    actions.append(choice)
    print('SIMULE ISLEM:',choice)
flow=AutoFlow(act,lambda frames,s:inspect_flat(frames,baseline[s],s),print,lambda:now[0])
flow.start()
for stage in ('begin','proximity','black','white','lcd','glass'):
    for _ in range(5):
        now[0]+=.2
        flow.tick(images[stage],now[0],vision.matches,False,True)
print('SONUC:',flow.state,actions,flow.results)
assert flow.state=='DONE'
assert actions[-1]==('no' if args.kusur else 'good')
