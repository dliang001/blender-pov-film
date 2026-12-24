"""Compare six built-in looks over one continuous leap, not the active overrides."""
import os
import sys
from pathlib import Path
from multiprocessing import get_context
import subprocess
import json
from functools import lru_cache

# Numba compiles lens constants into the cache. Keep this proxy separate.
os.environ.update(FILM_SCALE='50', POV_COMPARE='1', OPENBLAS_NUM_THREADS='1',
                  VECLIB_MAXIMUM_THREADS='1', NUMBA_CACHE_DIR=str(Path('build/numba-compare').resolve()))
sys.path.insert(0, 'src')
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import post

cv2.setNumThreads(1)
PANELS = [('snow','初雪'), ('rain','阵雨'), ('fog','林雾'),
          ('wind','风起'), ('dawn','晨曦'), ('dusk','黄昏')]
FRAMES = range(282,372)
EXR = 'build/exr'

@lru_cache(maxsize=1)
def template():
    page = Image.new('RGB', (1920,864), '#092e2c')
    draw = ImageDraw.Draw(page)
    path = Path('/System/Library/Fonts/STHeiti Medium.ttc')
    font = ImageFont.truetype(str(path),29) if path.exists() else None
    small = ImageFont.load_default(size=19)
    for k,(name,title) in enumerate(PANELS):
        x,y = k%3*640, k//3*432+396
        draw.text((x+24,y), f'{k+1:02}', anchor='lm', fill='#edb754', font=small)
        draw.line((x+64,y-12,x+64,y+12),fill='#578078',width=1)
        if font:
            draw.text((x+86,y),title,anchor='lm',fill='#fff7eb',font=font)
        draw.text((x+612,y),name.upper(),anchor='rm',fill='#c1dcd5',font=small)
    return np.asarray(page)

def make(i):
    canvas = template().copy()
    frame = post.prepare(EXR,i) if post.LID[i] < .999 else None
    for k,(name,_) in enumerate(PANELS):
        x,y = k%3*640, k//3*432
        rgb,_ = post.finish(EXR,i,cfg=post.weather.PRESETS[name],prepared=frame)
        canvas[y:y+360,x:x+640] = cv2.resize(rgb,(640,360),interpolation=cv2.INTER_AREA)
    return canvas

def verify(path):
    streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json',
                                                 '-show_streams',path]))['streams']
    v = streams[0]
    if len(streams)!=1 or (v['width'],v['height'],v['avg_frame_rate'],int(v['nb_frames']),v['codec_name']) != (1920,864,'30/1',len(FRAMES),'h264'):
        raise ValueError('Unexpected comparison format')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',path,'-f','null','-'],check=True)
    cap = cv2.VideoCapture(path)
    prev, delta, gaps = None, [], []
    for _ in FRAMES:
        ok,frame = cap.read()
        if not ok: raise ValueError('Incomplete comparison')
        # Exclude the fixed label strips from all measurements.
        tiles = np.stack([cv2.resize(frame[y:y+360,x:x+640],(160,90),interpolation=cv2.INTER_AREA)
                          for y in (0,432) for x in (0,640,1280)]).astype(np.float32)
        if prev is not None: delta.append(np.abs(tiles-prev).mean(axis=(1,2,3)))
        gaps.append([np.abs(a-b).mean() for k,a in enumerate(tiles) for b in tiles[k+1:]])
        prev = tiles
    cap.release()
    motion = np.mean(delta,axis=0)
    gap = float(np.min(np.mean(gaps,axis=0)))
    print('Panel motion:',motion.round(2),'minimum mean pair difference:',round(gap,2))
    if min(motion)<.4 or gap<1: raise ValueError('Frozen or duplicate look')


def main():
    still = sys.argv[1:] == ['--still']
    if not still and sys.argv[1:]:
        raise SystemExit('Usage: python compare.py [--still]')
    for i in (range(307,314) if still else range(279,375)):
        if post.LID[i] < .999 and not Path(EXR,f'f{i:04d}.exr').is_file():
            raise SystemExit(f'Missing EXR {i}. Run bash run.sh compare first.')
    Image.fromarray(make(310)).save('build/weather.jpg', quality=94, subsampling=0)
    if still: return
    tmp = 'build/weather.partial.mp4'
    cmd = ['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x864',
           '-r','30','-i','pipe:0','-an','-c:v','libx264','-threads','5','-preset','fast',
           '-crf','16','-pix_fmt','yuv420p','-movflags','+faststart',tmp]
    with get_context('spawn').Pool(5) as pool, subprocess.Popen(cmd,stdin=subprocess.PIPE) as enc:
        for n,frame in enumerate(pool.imap(make,FRAMES,chunksize=2),1):
            enc.stdin.write(frame.tobytes())
            if n%15 == 0: print(f'{n}/{len(FRAMES)}',flush=True)
    if enc.returncode: raise SystemExit('FFmpeg encode failed')
    verify(tmp)
    os.replace(tmp,'build/weather.mp4')

if __name__ == '__main__': main()