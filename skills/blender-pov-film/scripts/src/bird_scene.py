"""Forest jay shot. Equal geometry/performance for two cameras.
blender -b --python-exit-code 1 -P src/bird_scene.py -- DIR all|f,f,f SAMPLES
"""
import json
import math as m
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from bl import mesh, obj, device, part, scatter
import stage
import mats
import air
from bird_flight import AWAY, HOME, FPS, FRAMES, contacts, sample, smooth
from bird_model import Bird


def bark_branch(name, centres, radii):
    v=[];f=[];uv=[];a=[]; n=32; L=[0.]
    for j,p in enumerate(centres[1:],1):L.append(L[-1]+float(np.linalg.norm(np.array(p)-centres[j-1])))
    for k,p in enumerate(centres):
        # Keep exact circular profile in the perch zone; branch extensions taper.
        for j in range(n):
            u=j/n; phi=m.tau*u; r=radii[k]
            v.append((p[0]+r*m.sin(phi),p[1],p[2]+r*m.cos(phi)));uv.append((u,L[k]*2.25));a.append(max(0,m.cos(phi))*.25)
        if not k: continue
        for j in range(n):
            r=(k-1)*n; q=(j+1)%n;f.append((r+j,r+q,r+n+q,r+n+j))
    return obj(mesh(name,v,f,uv,dict(c=a),mats.bark(True),seam=True),name)


def forest_set():
    rng=np.random.default_rng(51)
    stage.light(sun=6.7,sky=.29,col=(1.,.83,.61));stage.floor_far()
    obj(part('ground','near',mats.humus()),'leaf litter soil close')
    # First forest layer composed around the flight corridor. Keep the inspection
    # side free of trunks; shift fine foliage toward the sides of the POV.
    for i,(x,y,s) in enumerate([(-.92,1.2,.70),(2.1,1.43,.67),(5.5,1.94,.70),(6.42,-1.49,.61),(8.1,.55,.74),
                               (3.12,3.55,.87),(9.55,3.6,.92),(-2.3,-3.6,.87),(2.1,-4.,.72),(10.4,-3.64,.71),
                               (6.3,6.7,.74),(11.6,.48,.89),(12.8,-1.83,.87)]):
        stage.put_tree(('oakA','oakB','oakC')[i%3],x,y,s,rng.uniform(0,m.tau))
    for i in range(116):
        ang=rng.uniform(-m.pi,m.pi); d=rng.uniform(8.7,50)
        stage.put_tree(('oakA','oakB','oakC')[i%3],3+d*m.cos(ang),d*m.sin(ang),rng.uniform(.65,1.28),rng.uniform(0,m.tau))
    for i in range(26):
        # Break up the low horizon along the take-off and landing gaze.
        x=rng.uniform(11.5,42.0);y=rng.uniform(-9.5,8.5)
        stage.put_tree(('oakA','oakB','oakC')[i%3],x,y,rng.uniform(.75,1.2),rng.uniform(0,m.tau))
    for i,(x,y,z) in enumerate([(1.15,1.15,1.85),(1.85,-1.02,2.05),(2.66,1.53,2.0),(3.93,-1.04,1.91),
                                (4.33,1.41,2.12),(5.6,-1.35,1.8),(6.6,1.82,2.12),(8.16,-1.81,1.54),
                                (7.12,.91,2.5),(-.95,-.76,1.98)]):
        k=f'br{i%3}'
        stage.put_tree(k,x,y,.78+.18*(z-1.5),rng.uniform(0,m.tau))
    for k,b in enumerate((HOME,AWAY)):
        stage.put_tree('oakC',b.x+.105,b.y+1.23,.68,k*.64)
        ys=[-1.65,-1.04,-.55,-.28,-.15,.15,.28,.56,.92,1.28]
        centres=[(b.x+.12*m.sin(y)*(abs(y)>.27),b.y+y,b.z-.64*(max(0,abs(y)-.45)**2)*(.5 if y>0 else 1.)) for y in ys]
        bark_branch(f'perch {k}',centres,[b.radius*r for r in (1.65,1.36,1.13,1.02,1,1,.93,.74,.51,.055)])
        bark_branch(f'twig {k}',[(b.x,b.y+.51,b.z-.004),(b.x-.054,b.y+.58,b.z+.042),
                                (b.x-.099,b.y+.69,b.z+.076),(b.x-.12,b.y+.79,b.z+.12)], [.010,.008,.005,.001])
        # Small moss cap on the perch away from the swept foot/contact envelope.
        ms=[part('moss',f'M{i}',mats.green('perch moss',(.033,.063,.010),(.091,.151,.023),.28,.67,1.1,along=0)) for i in range(5)]
        ps=[]; rot=[]
        for _ in range(240):
            y=rng.choice((1,-1))*rng.uniform(.16,.47);ang=rng.uniform(-.89,.92)
            ps.append((b.x+b.radius*m.sin(ang),b.y+y,b.z+b.radius*m.cos(ang)))
            rot.append((0,ang,rng.uniform(0,m.tau)))
        scatter(f'moss set {k}',ms,ps,rot,rng.uniform(.66,1.08,len(ps)),rng.integers(0,5,len(ps)))
        for j in range(5):
            g=Matrix.Translation((b.x-.06+j*.019,b.y+(.55+j*.058)*(1 if j<4 else -1),b.z-.06+.024*j)) @ Matrix.Rotation(-1.45+j*.83,4,'Z') @ Matrix.Scale(.5,4)
            obj(part('sprays',f'w{j}',mats.bark(False),seam=True),f'branch stem {k}.{j}',g)
            obj(part('sprays',f'l{j}',mats.leaf()),f'branch foliage {k}.{j}',g)
    air.haze(.017,base=(.30,.39,.46),warm=(.88,.61,.32),lobe=(.4,.85))
    # Sun disk used by the fully rendered forest, not a washed-out screen tint.
    air.sun_disc(6.)


def camera(name,focal,fstop):
    data=bpy.data.cameras.new(name); data.lens=focal; data.clip_start=.006; data.clip_end=130
    data.dof.use_dof=True; data.dof.aperture_fstop=fstop; data.dof.aperture_blades=7
    return obj(data,name)


def gaze(o,at,direction,horizon=None):
    d=Vector(direction).normalized(); o.location=Vector(at);o.rotation_mode='QUATERNION'
    if horizon is None: o.rotation_quaternion=d.to_track_quat('-Z','Y');return
    y=Vector(horizon); y=(y-d*y.dot(d)).normalized();x=d.cross(y).normalized()
    o.rotation_quaternion=Matrix((x,y,-d)).transposed().to_quaternion()


def cameras(p,pov,side):
    # Centered virtual eye between the anatomical eyes with a conservative
    # horizontal FOV (~89 deg). The real beak and forewings can enter frame.
    yaw=p.yaw+p.scan*.90
    pitch=.32*p.pitch+p.nod-.13-.16*smooth(4.22,4.8,p.t)*(1-smooth(4.96,5.36,p.t))
    d=np.array([m.cos(yaw)*m.cos(pitch),m.sin(yaw)*m.cos(pitch),m.sin(pitch)])
    eye=p.world(np.array([.084,0,.057]))
    gaze(pov,eye,d,(0,-.42*p.roll,1.))
    pov.data.dof.focus_distance=4.3-3.75*smooth(4.,4.70,p.t)*(1-smooth(4.93,5.50,p.t))
    # A continuous side view follows the same solve without editing the timing.
    air_time=smooth(.86,1.33,p.t)*(1-smooth(4.53,5.21,p.t))
    xo=.27+.12*air_time-.13*smooth(4.,5.,p.t)
    pos=p.p+np.array([xo,-.71-.30*air_time,.122+.055*air_time])
    target=p.p+np.array([.026+.055*air_time,0,-.019+.026*air_time])
    gaze(side,pos,target-pos);side.data.dof.focus_distance=float(np.linalg.norm(target-pos));side.data.lens=50-7*air_time


def main():
    d,indices,spp=sys.argv[sys.argv.index('--')+1:]; out=Path(d);out.mkdir(parents=True,exist_ok=True)
    ids=list(range(FRAMES)) if indices=='all' else [int(f) for f in indices.split(',')]
    if not ids or not all(0<=i<FRAMES for i in ids):raise ValueError('Invalid frame list')
    todo=[(i,v) for i in ids for v in ('pov','side') if not (out/v/f'{i:04d}.png').is_file()]
    if not todo:return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=device(int(spp),w=1280,h=720);sc.render.fps=FPS;sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGB';sc.render.image_settings.compression=16;sc.render.use_file_extension=False
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=.40
    forest_set(); bird=Bird();
    # A broad warm skylight from the open side: lifts the bird's face without
    # removing the contact shadow on the bark or creating a moving fill source.
    fill=bpy.data.lights.new('open sky fill','AREA');fill.energy=380;fill.shape='DISK';fill.size=6.0;fill.color=(1.,.85,.69)
    bounce=obj(fill,'open sky fill');bounce.location=(2.3,-4,6.3);bounce.rotation_euler=(Vector((2.7,.1,2.7))-bounce.location).to_track_quat('-Z','Y').to_euler()
    cams={'pov':camera('eye',14.7,9.),'side':camera('observer',49,5.6)}
    prev=None
    for i,v in todo:
        if i!=prev:
            p=sample(i/FPS);bird.pose(p);cameras(p,*cams.values());prev=i
        path=out/v/f'{i:04d}.png';path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.partial.png')
        sc.camera=cams[v];bird.view(v);sc.render.filepath=str(tmp);bpy.ops.render.render(write_still=True);tmp.replace(path)
        print('bird',v,i,p.phase.value,flush=True)
    (out/'contacts.json').write_text(json.dumps(contacts(),indent=2))

if __name__=='__main__': main()