from __future__ import annotations
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path('quality_fix_frames')
OUT.mkdir(exist_ok=True)
points = {'first': 0.5, '400s': 400.0, 'last': 914.5}
for name, seconds in points.items():
    path = OUT / f'{name}.png'
    subprocess.run(['/usr/bin/ffmpeg','-hide_banner','-loglevel','error','-y','-ss',str(seconds),'-i','final.mp4','-frames:v','1',str(path)],check=True)
    a = np.asarray(Image.open(path).convert('RGB'))
    assert a.shape == (720, 1280, 3)
    assert float(a.mean()) > 8 and float(a.std()) > 3
    title = a[40:190, 40:1220]
    left_top = a[40:240, 40:640]
    blue_title = ((title[:,:,2] > title[:,:,0]*1.5) & (title[:,:,2] > title[:,:,1]*1.15) & (title[:,:,2] > 90)).mean()
    blue_left = ((left_top[:,:,2] > left_top[:,:,0]*1.5) & (left_top[:,:,2] > left_top[:,:,1]*1.15) & (left_top[:,:,2] > 90)).mean()
    subtitle = a[570:690,100:1180]
    print(name, f'mean={a.mean():.2f}', f'std={a.std():.2f}', f'title_blue={blue_title:.4f}', f'left_top_blue={blue_left:.4f}', f'subtitle_std={subtitle.std():.2f}')
    assert blue_left < 0.08, (name, blue_left)
print('quality_fix_ok')
