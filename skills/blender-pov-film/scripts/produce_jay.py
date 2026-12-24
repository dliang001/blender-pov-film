"""Resumable Cycles EXR -> optical finishing -> MP4, separate from v0.3."""
import argparse,hashlib,json,os,subprocess as sp,sys,time
from pathlib import Path

R=Path(__file__).resolve().parent
sys.path.insert(0,str(R/'src'))
from jay_flight import FRAMES,FPS


def run(a,**kw):return sp.run(a,cwd=R,check=True,**kw)


def signature(scale,spp):
    h=hashlib.sha256(f'{scale}-{spp}'.encode());h.update(sp.check_output(['blender','--version']))
    for p in sorted([*R.glob('src/*.py'),*R.glob('build/geo/*.npz'),*R.glob('build/tex/*.png'),R/'build/agx.npz']):
        if p.name in ('jay_grade.py','jay_optics_mit.py','weather.py','post.py'):continue
        h.update(str(p.relative_to(R)).encode())
        with p.open('rb') as f:h.update(hashlib.file_digest(f,'sha256').digest())
    return h.hexdigest()


def probe(p,frames,scale,width=None):
    x=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',p]));s=x['streams'];assert len(s)==1 and s[0]['codec_type']=='video';s=s[0]
    assert s['width']==(width or int(1920*scale/100)) and s['height']==int(1080*scale/100),(p,s)
    assert s['avg_frame_rate']==f'{FPS}/1' and int(s['nb_frames'])==frames and abs(float(s['duration'])-frames/FPS)<.001,(p,s)
    run(['ffmpeg','-v','error','-xerror','-i',p,'-f','null','-']);return {k:s[k] for k in ('width','height','nb_frames','avg_frame_rate','duration')}


def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('--scale',type=int,default=100);p.add_argument('--spp',type=int,default=14);p.add_argument('--batch',type=int,default=32);p.add_argument('--range',nargs=2,type=int,default=[0,FRAMES-1],dest='bounds');p.add_argument('--views',nargs='+',choices=['pov','side'],default=['pov','side']);a=p.parse_args()
    if not (a.name.isascii() and a.name.isalnum() and 0<=a.bounds[0]<a.bounds[1]<FRAMES and a.scale in (50,75,100) and 1<=a.batch<=48 and 1<=a.spp<=256 and len(a.views)==len(set(a.views))):p.error('Use an alphanumeric name, valid inclusive frame range, scale 50/75/100, batch 1–48, spp 1–256, and distinct views.')
    if not (R/'build/agx.npz').is_file() or not any(R.glob('build/geo/*.npz')) or not any(R.glob('build/tex/*.png')):p.error('Missing shared assets. Run bash run.sh assets first.')
    n=a.bounds[1]-a.bounds[0]+1;frames=list(range(a.bounds[0],a.bounds[1]+1));build=R/'build'/a.name;build.mkdir(exist_ok=True)
    lock=build/'busy';lock.mkdir();t=time.monotonic()
    try:
        flag=build/'linear.sha256';sig=signature(a.scale,a.spp)
        if flag.exists():
            if flag.read_text()!=sig:raise RuntimeError('Scene, scale, assets or renderer changed: use a new work name.')
        else:
            if (build/'exr').exists():raise RuntimeError('Untracked EXRs: use a new work name.')
            flag.write_text(sig)
        picture_id=hashlib.sha256(b''.join((R/'src'/n).read_bytes() for n in ('jay_grade.py','jay_optics_mit.py'))).hexdigest()[:12]
        src=build/'exr';out=build/f'picture-{picture_id}-{frames[0]}-{frames[-1]}';env=dict(os.environ,FILM_SCALE=str(a.scale),CYCLES_METAL_GROW_PERCENT='0',NUMBA_CACHE_DIR=str(R/'build'/'numba'),NUMBA_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1'); log=build/'blender.log'
        for v in a.views:
            for k in range(0,n,a.batch):
                ids=[i for i in frames[k:k+a.batch] if not (src/v/f'f{i:04d}.exr').exists()]
                if not ids:continue
                with log.open('a') as f:
                    run(['blender','-b','--factory-startup','--python-exit-code','1','-P','src/jay_render.py','--',src,','.join(map(str,ids)),str(a.spp),v],env=env,stdout=f,stderr=sp.STDOUT)
                assert all((src/v/f'f{i:04d}.exr').stat().st_size>50000 for i in ids)
                print(f'{v}: {sum((src/v/f"f{i:04d}.exr").exists() for i in frames)}/{n} EXR; elapsed {(time.monotonic()-t)/60:.1f} min',flush=True)
            run([sys.executable,'src/jay_grade.py',src,out,v,'--frames',','.join(map(str,frames))],env=env)
            result=R/f'ForestJay-{a.name}-{v}.mp4';tmp=result.with_name(result.stem+'.part.mp4')
            run(['ffmpeg','-v','error','-y','-framerate',str(FPS),'-start_number',str(frames[0]),'-i',out/v/'p%04d.png','-frames:v',str(n),'-an','-c:v','libx264','-preset','fast','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',tmp]);print(v,probe(tmp,n,a.scale),flush=True);tmp.replace(result)
        (build/'qa.json').write_text(json.dumps({'frames':n,'fps':FPS,'scale':a.scale,'views':a.views,'first':frames[0],'last':frames[-1],'signature':sig},indent=2))
    finally:lock.rmdir()

if __name__=='__main__':main()