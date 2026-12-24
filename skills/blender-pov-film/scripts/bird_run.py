"""Resume and validate the two-view forest jay clip using the shared forest kit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import cv2
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))
from bird_flight import FRAMES,FPS,contacts

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
B = Path('build')
LOOK = (12,37,74,109,132)
VIEWS = ('pov','side')
FILENAMES = {'pov':'ForestJay-POV.mp4','side':'ForestJay-side.mp4'}
SPP = 12
W,H = 1280,720


def file_set():
    geo='ground moss oakA oakB oakC br0 br1 br2 sprays'.split()
    tex='bark_bump bark_col bark_full bark_micro_h bark_micro_v humus_col humus_h leaf_col leaf_vein'.split()
    return [B/'geo'/f'{p}.npz' for p in geo]+[B/'tex'/f'{p}.png' for p in tex]


def fingerprint(out):
    stamp = out/'shot.sha256'
    h=hashlib.sha256()
    paths = file_set()
    missing=[str(p) for p in paths if not p.is_file() or not p.stat().st_size]
    if missing: raise SystemExit('Missing forest assets. Run bash run.sh assets. First missing: '+str(missing[:4]))
    paths += [Path('src')/key for key in ('bird_scene.py','bird_model.py','bird_flight.py','bl.py','mats.py','stage.py','air.py','world.py','meshlib.py')]
    h.update(sp.check_output(['blender','-v']).splitlines()[0]+f'|{W}x{H}|SPP={SPP}'.encode())
    for p in sorted(paths):
        h.update(str(p).encode()+b'\0')
        with p.open('rb') as f:
            while chunk:=f.read(2**20):h.update(chunk)
    text=h.hexdigest()+'\n'
    if stamp.exists():
        if text != stamp.read_text():raise SystemExit('Bird shot changed. Archive this bird frame directory before rerendering.')
    else:
        if out.exists() and any(out.iterdir()):raise SystemExit('Untracked bird work. Use a fresh bird directory; never mix frames.')
        out.mkdir(parents=True,exist_ok=True);stamp.write_text(text)


def render(out,ids):
    fingerprint(out)
    todo={i for i in ids if not all((out/v/f'{i:04d}.png').is_file() for v in VIEWS)}
    # Bound scene lifetime to keep batches recoverable. No concurrent writers.
    queue=sorted(todo)
    for j in range(0,len(queue),48):
        batch=','.join(map(str,queue[j:j+48]));cmd=['blender','-b','--factory-startup','--python-exit-code','1','-P','src/bird_scene.py','--',str(out.resolve()),batch,str(SPP)]
        sp.run(cmd,check=True,env=dict(os.environ,FILM_SCALE='100',CYCLES_METAL_GROW_PERCENT='0'))
    report=contacts()
    (out/'contacts.json').write_text(json.dumps(report,indent=2))


def sheet(out,ids,file):
    rows=[]
    for i in ids:
        row=[]
        for v in VIEWS:
            pic=cv2.imread(str(out/v/f'{i:04d}.png'))
            if pic is None or pic.shape!=(H,W,3) or pic.mean()<4:raise ValueError(f'Bad test picture {v}/{i}')
            tile=cv2.resize(pic,(512,288),interpolation=cv2.INTER_AREA)
            cv2.putText(tile,f'{v.upper()}   {i/FPS:.2f}s',(12,28),cv2.FONT_HERSHEY_SIMPLEX,.59,(236,240,247),1,cv2.LINE_AA)
            row.append(tile)
        rows.append(np.hstack(row))
    if not cv2.imwrite(str(file),np.vstack(rows),[cv2.IMWRITE_JPEG_QUALITY,93]):raise OSError(str(file))


def qa_file(path,view,ids=range(FRAMES)):
    streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))['streams']
    v=streams[0]; expected=(W,H,f'{FPS}/1',len(ids),'h264')
    actual=(v['width'],v['height'],v['avg_frame_rate'],int(v['nb_frames']),v['codec_name'])
    if len(streams)!=1 or expected!=actual:raise ValueError((view,actual,expected))
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(path),'-f','null','-'],check=True)
    prev=None;diff=[];luma=[];cap=cv2.VideoCapture(str(path))
    try:
        for n in ids:
            ok,p=cap.read()
            if not ok:raise ValueError(f'Unable to decode {view}/{n}')
            p=cv2.resize(p,(256,144),interpolation=cv2.INTER_AREA);luma.append(float(p.mean()))
            diff.append(float(cv2.absdiff(p,prev).mean()) if prev is not None else 0.);prev=p
    finally:cap.release()
    # Static opening/ending poses are intentional; flight must have motion.
    motion=float(np.mean(diff[int(len(ids)*.2):int(len(ids)*.78)]))
    if min(luma)<4 or motion<.6:raise ValueError(f'Dark or frozen clip: {view} {min(luma)} {motion}')
    return dict(frames=len(ids),duration=len(ids)/FPS,min_luma=min(luma),flight_motion=motion)


def encode(out):
    suffix='-building.mp4'
    result={}
    for view,name in FILENAMES.items():
        folder=out/view
        have={int(p.stem) for p in folder.glob('[0-9][0-9][0-9][0-9].png')}
        if have!=set(range(FRAMES)):raise ValueError(f'Missing or extra PNGs for {view}')
        temp=out/(Path(name).stem+suffix)
        sp.run(['ffmpeg','-loglevel','error','-y','-framerate',str(FPS),'-start_number','0','-i',str(folder/'%04d.png'),
                '-an','-c:v','libx264','-preset','medium','-crf','17','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(temp)],check=True)
        result[view]=qa_file(temp,view)
    for view,name in FILENAMES.items():os.replace(out/(Path(name).stem+suffix),Path(name))
    return result


def main():
    parser=argparse.ArgumentParser(description='Forest Jay: paired POV and inspection view')
    parser.add_argument('mode',choices=['look','render','qa'])
    opt=parser.parse_args();out=B/('bird-look' if opt.mode=='look' else 'bird')
    ids=LOOK if opt.mode=='look' else range(FRAMES)
    if opt.mode!='qa':render(out,ids)
    if opt.mode=='look':
        sheet(out,ids,B/'bird-look.jpg');return
    metrics=encode(out) if opt.mode=='render' else {v:qa_file(Path(f),v) for v,f in FILENAMES.items()}
    if opt.mode=='render':sheet(out,(12,37,74,109,117,132),B/'bird-contact.jpg')
    (B/'bird-qa.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print('Bird QA:',json.dumps(metrics),flush=True)

if __name__=='__main__': main()
