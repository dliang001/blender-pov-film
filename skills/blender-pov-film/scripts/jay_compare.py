"""Join two verified silent jay videos, either dual camera or old/new POV."""
import argparse
import json
import subprocess as sp
from pathlib import Path


def read(path):
    s=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=r_frame_rate,duration,nb_frames,width,height','-of','json',path]))['streams'][0]
    return float(s['duration']),s


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('name');p.add_argument('--old',type=Path,help='Optional earlier POV, aligned to the same starting time');a=p.parse_args()
    if not a.name.isascii() or not a.name.isalnum():p.error('Use an alphanumeric work name.')
    base=Path(__file__).resolve().parent/f'ForestJay-{a.name}'
    pov=base.with_name(base.name+'-pov.mp4');side=base.with_name(base.name+'-side.mp4')
    left,right=(a.old,pov) if a.old else (pov,side)
    ta,sa=read(left);tb,sb=read(right)
    if abs(ta-tb)>.001:p.error('Inputs must be the same duration and start at the same shot time.')
    if not a.old and (sa['nb_frames']!=sb['nb_frames'] or sa['r_frame_rate']!=sb['r_frame_rate']):p.error('Dual camera input frames are not aligned.')
    suf='old-vs-new' if a.old else 'dual'; out=base.with_name(f'{base.name}-{suf}.mp4');tmp=out.with_suffix('.part.mp4')
    filt='[0:v]fps=30,scale=864:486:flags=lanczos,setsar=1[a];[1:v]fps=30,scale=864:486:flags=lanczos,setsar=1[b];[a][b]hstack=shortest=1,format=yuv420p'
    sp.run(['ffmpeg','-y','-v','error','-i',left,'-i',right,'-filter_complex',filt,'-an','-c:v','libx264','-crf','17','-movflags','+faststart',tmp],check=True)
    dur,s=read(tmp)
    if (s['width'],s['height'],s['r_frame_rate'],int(s['nb_frames']))!=(1728,486,'30/1',round(tb*30)) or abs(dur-tb)>.001:raise ValueError(f'Invalid comparison output: {s}')
    sp.run(['ffmpeg','-v','error','-xerror','-i',tmp,'-f','null','-'],check=True);tmp.replace(out);print(out.name, s)


if __name__=='__main__':main()
