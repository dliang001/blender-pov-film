"""Check build compatibility and shot coverage. Never delete frames."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

B = Path('build')

def guard():
    # Post-only revisions reuse the same linear frames.
    digest = hashlib.sha256()
    for path in sorted(Path('src').glob('*.py')) + [Path('assets.sh'), Path('requirements.txt')]:
        if path.name not in ('post.py','weather.py') and not path.name.startswith(('bird_','jay_')):
            digest.update(str(path).encode() + b'\0' + path.read_bytes())
    digest.update(subprocess.check_output(['blender', '-v']).splitlines()[0])
    stamp = B / 'scene.sha256'
    if stamp.exists():
        if stamp.read_text().strip() != digest.hexdigest():
            raise SystemExit('Scene or toolchain changed. Use a fresh work directory.')
    elif any(p.name != '.busy' for p in B.iterdir()):
        raise SystemExit('Untracked build. Use a fresh work directory; do not mix EXRs.')
    else:
        stamp.write_text(digest.hexdigest() + '\n')


def status(mode):
    files = ['track.npz','sunmap.exr','sunmap_axes.npz','agx.npz']
    files += ['geo/'+key+'.npz' for key in 'acorn br0 br1 br2 carpet cavity crumbs fern ground land limb litter moss nest oakA oakB oakC paw shroom sorrel sprays trunk twigs under under2'.split()]
    files += ['tex/'+key+'.png' for key in 'bark_bump bark_col bark_full bark_micro_h bark_micro_v humus_col humus_h leaf_col leaf_vein'.split()]
    missing_assets = [name for name in files if not (B/name).is_file() or not (B/name).stat().st_size]
    if missing_assets:
        raise SystemExit(f'Incomplete assets ({len(missing_assets)}), e.g. {missing_assets[:3]}. Restore the matching set or rebuild in a new directory.')
    with np.load(B/'track.npz') as tr:
        if tr['lid'].shape != (900, 3) or not all(np.isfinite(tr[k]).all() for k in tr.files):
            raise SystemExit('Invalid camera/limb track')
        need = set(np.flatnonzero(tr['lid'][:,1] < .999).tolist())
    done = set()
    for p in sorted((B/'exr').glob('f[0-9][0-9][0-9][0-9].exr')):
        i = int(p.stem[1:])
        if p.stat().st_size <= 1000:
            raise SystemExit(f'Suspicious EXR: {p}; move aside before resume')
        if mode=='exr' or (mode=='proof' and i<=83) or (mode=='compare' and 279<=i<=374):
            import OpenEXR
            parts = {q.name().split('.')[-1]:next(iter(q.channels.values())).pixels for q in OpenEXR.File(str(p)).parts}
            if not all(k in parts and parts[k].shape[:2]==(1080,1920) and np.isfinite(parts[k]).all() for k in ('Combined','Mist')):
                raise SystemExit(f'Bad EXR: {p}; move aside before resume')
        done.add(i)
    missing = need - done
    print(f'EXR {len(done & need)}/{len(need)}; lid closures {900-len(need)}; first missing {sorted(missing)[:6]}; PNG {len(list((B/"frames").glob("p????.png")))}/900')
    if mode == 'compare' and missing.intersection(range(279,375)):
        raise SystemExit('Continuous leap still needs more EXRs')
    if mode == 'proof' and missing.intersection(range(84)):
        raise SystemExit('Contiguous proof still needs more EXRs')


def clip():
    path = str(B/'proof.mp4')
    v = json.loads(subprocess.check_output(['ffprobe','-v','error','-of','json','-show_streams',path]))['streams'][0]
    if (int(v['nb_frames']),v['avg_frame_rate'],v['width'],v['height']) != (81,'30/1',1920,1080):
        raise SystemExit('Wrong proof length or dimensions')
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',path,'-f','null','-'],check=True)
    print('Proof: 81 frames decoded')

if __name__ == '__main__':
    mode=sys.argv[1]
    if mode=='guard': guard()
    elif mode=='clip': clip()
    elif mode in ('status','proof','exr','compare'): status(mode)
    else: raise SystemExit('Expected guard, status, proof, compare, exr or clip')