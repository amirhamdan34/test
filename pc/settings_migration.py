"""One-way copy of 2.7 settings. Existing files and original files stay intact."""
from pathlib import Path
import shutil
import os


def migrate_settings(base=None):
    base=Path(base or os.environ.get('LOCALAPPDATA',str(Path.home())))
    source=base/'PicoCameraAuto_V2';dest=base/'PicoCameraAuto_2_8'
    copied=[]
    for name in ('settings.json','auto_config.json','fixture_calibration.json','path_filter.json',
                 'black_camera.png','white_camera.png'):
        old,new=source/name,dest/name
        if old.is_file() and not new.exists():
            dest.mkdir(parents=True,exist_ok=True)
            shutil.copy2(old,new);copied.append(name)
    return copied
