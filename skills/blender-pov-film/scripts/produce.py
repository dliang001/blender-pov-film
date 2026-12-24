"""Amber Leap | resumable Cycles render, physical snow post, H264 print, decode and motion QA."""
import os,sys,time,subprocess as sp, json
from pathlib import Path
import numpy as np,cv2
if not __debug__: raise RuntimeError('QA requires Python assertions; disable -O')
os.chdir(Path(__file__).resolve().parent)
os.environ.update(CYCLES_METAL_GROW_PERCENT='0',FILM_SCALE='100',VECLIB_MAXIMUM_THREADS='1',OPENBLAS_NUM_THREADS='1',LOT='50')
B=Path('build').resolve(); D=B/'exr'; P=B/'frames'; video=Path('AmberLeap.mp4')
frames=set(range(900)); required=set(np.nonzero(np.load(B/'track.npz')['lid'][:,1]<.999)[0].tolist())
def done():return {int(p.stem[1:]) for p in D.glob('f????.exr') if p.stat().st_size>1000}&required
def render():
    strikes=0;t0=time.monotonic();start=len(done())
    while required-done():
        n=len(done());print('Cycles',n,'/',len(required),flush=True)
        with open(B/'cycles.log','a') as log:
            rc=sp.call(['blender','-b','--factory-startup','--python-exit-code','1','-P','src/render.py','--',str(D),'0','899','1','0'],stdout=log,stderr=sp.STDOUT)
        after=len(done()); strikes=strikes+1 if after<=n else 0
        if rc not in (0,3) or strikes>=2:raise RuntimeError(f'Blender exit {rc}, progress {n}->{after}, see build/cycles.log')
        mins=(time.monotonic()-t0)/60
        print('frames',after,'/',len(required),'elapsed %.1f min, remaining %.1f min'%(mins,mins*(len(required)-after)/max(1,after-start)),flush=True)
    print('EXR complete',len(done()),flush=True)
def finish():
    assert not required-done()
    sp.run([sys.executable,'audit.py','exr'],check=True)
    sp.run([sys.executable,'src/post.py',str(D),str(P),'0','899','1','6'],check=True)
    assert all((P/f'p{i:04d}.png').stat().st_size>1024 for i in frames)
    sp.run(['ffmpeg','-loglevel','error','-y','-framerate','30','-i',str(P/'p%04d.png'),'-an','-frames:v','900','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-threads','10','-crf','17','-preset','medium','-profile:v','high','-movflags','+faststart','build/print.mp4'],check=True)
    os.replace(B/'print.mp4',video)
def inspect():
    info=json.loads(sp.check_output(['ffprobe','-v','error','-of','json','-show_streams','-show_format',str(video)])); v=info['streams'][0]
    assert (v['width'],v['height'],v['avg_frame_rate'],int(v['nb_frames']),float(v['duration']))==(1920,1080,'30/1',900,30.)
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(video),'-f','null','-'],check=True)
    cap=cv2.VideoCapture(str(video)); picks=[38,81,112,145,183,228,254,277,297,327,356,374,402,446,488,524,558,580,610,632,650,675,694,716,745,773,794,817,833,844,857,871]; images=[]; prev=None; delta=[];luma=[]
    for i in range(900):
        ok,p=cap.read();assert ok
        small=cv2.resize(p,(320,180),interpolation=cv2.INTER_AREA);luma.append(round(float(small.mean()),2))
        delta.append(0 if prev is None else float(cv2.absdiff(prev,small).mean()));prev=small
        if i in picks:
            s=cv2.resize(p,(416,234),interpolation=cv2.INTER_AREA);cv2.putText(s,'%.2fs'%(i/30),(7,21),cv2.FONT_HERSHEY_SIMPLEX,.45,(245,245,245),1,cv2.LINE_AA);images.append(s)
    cap.release();cv2.imwrite('contact.jpg',np.vstack([np.hstack(images[k:k+4]) for k in range(0,len(images),4)]),[cv2.IMWRITE_JPEG_QUALITY,93]);cuts=[0,108,240,288,384,519,639,780,846,900];motion=[round(float(np.mean(delta[a+1:b])),3) for a,b in zip(cuts,cuts[1:])]; assert min(motion)>.4
    bad=[i for i in sorted(required) if luma[i]<4 and np.load(B/'track.npz')['lid'][i,1]<.8]
    info.update(motion=motion,dark=bad,luma=luma);(B/'qa.json').write_text(json.dumps(info)); print('duration',v['duration'],'frames',v['nb_frames'],'motion',motion,'unexpected dark',bad,'size',video.stat().st_size,flush=True);assert not bad
if __name__=='__main__':
    if '--qa' not in sys.argv: render();finish()
    inspect()