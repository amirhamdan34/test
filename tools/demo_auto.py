"""Offline full-table demonstration. No COM port or camera is opened."""
import argparse
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from guided_flow import GuidedFlow
from system_vision import SystemVision,BUTTON_STAGES,CAPTURE_STAGES

parser=argparse.ArgumentParser()
parser.add_argument('--sabit-parlaklik',action='store_true')
args=parser.parse_args()
vision=SystemVision(Path(__file__).resolve().parents[1]/'assets/system_references')
clock=[0.];actions=[]
def act(choice):
    actions.append(choice);print('SIMULE HAREKET:',choice)
flow=GuidedFlow(act,lambda frames,s:print(s,'kalite degerlendirmesi YAPILMADI'),print,lambda:clock[0])
flow.start(brightness_seconds=3,audio_count=3)
def feed(stage,count=5,factor=1.):
    rgb=np.clip(vision.images[stage].astype(float)*factor,0,255).astype(np.uint8)
    detection=vision.classify(rgb)
    for _ in range(count):
        clock[0]+=.25
        flow.tick_detection(rgb,clock[0],detection,False,True,100)
for stage in ('begin','proximity','black','white','lcd','glass'):feed(stage)
series=[1.]*18 if args.sabit_parlaklik else [.6,.6,.75,.85,1.,1.,.9,.8,.7,.6,.6,.6,.6,.6,.6,.6,.6,.6]
for value in series:feed('brightness',1,value)
for stage in BUTTON_STAGES:feed(stage)
feed('vibration')
for stage in CAPTURE_STAGES:feed(stage)
for _ in range(3):feed('camera_quality')
for stage in ('flash','touch','audio_earpiece'):feed(stage)
for _ in range(3):feed('audio_wait');feed('audio_ready')
clock[0]+=.25
flow.tick_detection(None,clock[0],dict(stage='unknown'),False,True)
print('SONUC:',flow.state)
print('KALITE DEGERLENDIRMESI:',flow.results.get('black'))
assert flow.state=='DONE',flow.state
assert ('brightness_no' if args.sabit_parlaklik else 'brightness_good') in actions
assert 'lcd_good' in actions and 'glass_good' in actions
assert actions.count('camera_good_all')==1
assert actions.count('audio_good')==3
