"""Rebuild reference crops from provided raw PNGs and their pixel annotations."""
from pathlib import Path
import json
import cv2
import numpy as np
from PIL import Image

folder=Path(__file__).resolve().parents[1]/'assets/system_references'
manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
for stage,row in manifest.items():
    raw=np.array(Image.open(folder/row['source']).convert('RGB'))
    matrix=cv2.getPerspectiveTransform(np.float32(row['corners']),np.float32([[0,0],[368,0],[368,799],[0,799]]))
    Image.fromarray(cv2.warpPerspective(raw,matrix,(369,800))).save(folder/row['screen'])
print(len(manifest),'reference crops rebuilt; original screenshots unchanged.')
