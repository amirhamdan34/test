"""Real reference images in mixed order. No camera, COM or motor access."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'pc'))
from screen_flow import ScreenFlow
from system_vision import SystemVision

v=SystemVision(Path(__file__).resolve().parents[1]/'assets/system_references')
clock=[0.];actions=[]
flow=ScreenFlow(actions.append,lambda frames,stage:None,lambda text:None,lambda:clock[0])
flow.start()
for stage in ('lcd','flash','begin','camera_rear','proximity','glass','camera_quality',
              'audio_wait','audio_ready','buttons_power','white','vibration','touch'):
    rgb=v.images[stage];d=v.classify(rgb)
    if stage=='camera_quality':d['camera_buttons']=[t['active'] for t in v.camera_targets(rgb)]
    for _ in range(6):
        clock[0]+=.35
        flow.tick_detection(rgb,clock[0],d,False,True,100)
    flow.tick_detection(None,-1,dict(stage='unknown'),False,True)
    clock[0]+=1
expected=['lcd_good','flash_yes','begin','proximity','glass_good','camera_good_all',
          'audio_good','white','vibration_yes','touch']
assert actions==expected,(actions,expected)
assert flow.running
print('MIXED ORDER REFERENCE DEMO: OK')
print('ACTIONS:',', '.join(actions))
print('SERVICE: still watching; no global sequence or auto-finish')
