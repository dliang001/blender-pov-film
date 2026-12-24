"""Forest Jay, adapted from Zambrini's MIT Squirrel View stage, camera and EXR pipeline."""
import sys,os,json,math as m
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Matrix,Vector
from bpy_extras import anim_utils
from bl import device,obj,part
import stage,mats,air
from jay_scout import forest_set as scout_set
from jay_model import Bird
from jay_flight import FPS,FRAMES,HOME,AWAY,sample,smooth,contacts


def animate(block,path,frames,vals):
    ad=block.animation_data or block.animation_data_create()
    if not ad.action:
        act=bpy.data.actions.new(block.name);ad.action=act;ad.action_slot=act.slots.new(id_type=block.id_type,name=block.name)
    bag=anim_utils.action_ensure_channelbag_for_slot(ad.action,ad.action_slot)
    vals=np.asarray(vals,dtype=float).reshape(len(frames),-1)
    for k in range(vals.shape[1]):
        fc=bag.fcurves.new(path,index=k);fc.keyframe_points.add(len(frames))
        fc.keyframe_points.foreach_set('co',np.stack([frames,vals[:,k]],1).ravel());fc.keyframe_points.foreach_set('interpolation',np.full(len(frames),1,np.int32));fc.update()


def forest_set():
    # Read the authored perch geometry only from the earlier set. The original
    # film's forest, light, horizon and understory replace the stripped set.
    old_objs=set(bpy.data.objects);scout_set()
    keep=('perch ','twig ','moss set ','branch stem ','branch foliage ','tr_oakC_')
    for ob in list(set(bpy.data.objects)-old_objs):
        if ob.name.startswith(keep[:-1]):continue
        if ob.name.startswith(keep[-1]) and any(abs(ob.location.x-b.x-.105)<.02 and abs(ob.location.y-b.y-1.23)<.02 for b in (HOME,AWAY)):continue
        bpy.data.objects.remove(ob,do_unlink=True)
    # Remove the discarded scout haze before setting the original look.
    for mat in bpy.data.materials:
        if not mat.node_tree:continue
        tree=mat.node_tree
        for p in list(tree.nodes):
            if p.type=='GROUP' and p.node_tree and p.node_tree.name.startswith('haze') and p.inputs[0].is_linked:
                src=p.inputs[0].links[0].from_socket
                for ln in list(p.outputs[0].links):tree.links.new(src,ln.to_socket)
                tree.nodes.remove(p)
    stage.light(sun=8.6,sky=.20,col=(1.,.81,.57));stage.forest();stage.floor_far();stage.carpet();stage.herbs()
    for j,(x,y,sc,a) in enumerate([(1.41,1.43,.86,.7),(3.46,-2.24,.83,-.92),(7.72,-.64,.88,1.5),(7.61,2.12,.8,2.7),(-1.22,-1.42,.86,1.2)]):
        stage.put_tree(('oakA','oakB','oakC')[j%3],x,y,sc,a)
    for j,(x,y,z,az,el,sc) in enumerate([(1.35,1.43,5.68,-1.53,.17,.74),(3.44,-2.24,7.04,1.16,.20,.76),(3.44,-2.24,5.20,.84,-.20,.55),
        (7.64,-.64,5.34,2.38,.1,.70),(6.05,1.62,5.46,-2.17,.28,.56),(-1.23,-1.41,5.58,.39,.23,.77),(0.09,1.23,6.10,-.64,.23,.58)]):
        d=Vector((m.cos(az)*m.cos(el),m.sin(az)*m.cos(el),m.sin(el)));T=Matrix.Translation((x,y,z)) @ d.to_track_quat('Z','Y').to_matrix().to_4x4() @ Matrix.Rotation(j*.95,4,'Z') @ Matrix.Scale(sc,4)
        kind=f'br{j%3}';obj(part(kind,'fine',mats.bark(False),seam=True),f'canopy branch {j}',T);obj(part(kind,'leaf',mats.leaf()),f'canopy foliage {j}',T)


def gaze(o,at,direction,roll=0.):
    o.location=Vector(at);o.rotation_mode='QUATERNION';o.rotation_quaternion=Vector(direction).to_track_quat('-Z','Y') @ Matrix.Rotation(roll,3,'Z').to_quaternion()


def aim(p,pov,side):
    t=p.t; footing=smooth(.17,.48,t)*(1-smooth(.65,.97,t));eye=p.world(np.array([.105-.025*footing,0,.077]));yaw=.77*p.yaw+p.scan*.95+.095*smooth(1.18,1.78,t)*(1-smooth(2.2,3.,t))
    pitch=.26*p.pitch+.76*p.nod-.112-.79*footing
    d=np.array([m.cos(yaw)*m.cos(pitch),m.sin(yaw)*m.cos(pitch),m.sin(pitch)])
    L=np.array([AWAY.x+.16,AWAY.y-.055,AWAY.z+.02])-eye;distance=np.linalg.norm(L);L/=distance
    w=.83*smooth(3.17,4.39,t)*(1-smooth(4.68,5.14,t));gaze(pov,eye,d*(1-w)+L*w,-.66*p.roll)
    pov.data.dof.focus_distance=float((1-w)*(.81-.50*footing+3.5*smooth(.81,1.47,t))+w*max(distance,.37))
    flying=smooth(.81,1.38,t)*(1-smooth(4.31,5.16,t));s=p.p+np.array([.42-.72*flying,-.82-.62*flying,.18+.43*flying]);target=p.p+np.array([.045+.11*flying,0,-.023+.025*flying])
    gaze(side,s,target-s);side.data.dof.focus_distance=float(np.linalg.norm(target-s))


def bake(bird,cams,ids,track):
    frames=np.unique((np.array(ids)[:,None]+np.array([-.25,0,.25])).ravel())
    movers=[o for o in bpy.data.objects if o.name.startswith(('jay |','toe phalanx','tarsus','feathered thigh')) or o in cams.values() or o.parent is not None]
    rows={o:[] for o in movers};focus={v:[] for v in cams}
    # matrix_basis is local to each parent, so parenting and scale are preserved.
    for f in frames:
        p=sample(f/FPS);bird.pose(p);aim(p,*cams.values());bpy.context.view_layer.update()
        for o in movers:
            l,q,s=o.matrix_basis.decompose();rows[o].append((tuple(l),tuple(q),tuple(s)))
        for v,o in cams.items():focus[v].append(o.data.dof.focus_distance)
        if float(f).is_integer():
            info={v:{'eye':list(o.location),'rot':np.asarray(o.rotation_quaternion.to_matrix()).tolist(),'focus':o.data.dof.focus_distance} for v,o in cams.items()}
            dest=track/f'{int(f):04d}.json';tmp=dest.with_suffix('.partial.json');tmp.write_text(json.dumps(info));tmp.replace(dest)
    for o in bpy.data.objects:o.cycles.use_motion_blur=o in rows
    for o,row in rows.items():
        l,q,s=[np.array(a) for a in zip(*row)];q[1:]*=np.cumprod(np.where(np.sum(q[1:]*q[:-1],1)<0,-1,1))[:,None]
        o.rotation_mode='QUATERNION'
        for n,v in [('location',l),('rotation_quaternion',q),('scale',s)]:animate(o,n,frames,v)
    for v,o in cams.items():animate(o.data,'dof.focus_distance',frames,focus[v])


def main():
    out,sequence,spp,*views=sys.argv[sys.argv.index('--')+1:];out=Path(out);out.mkdir(parents=True,exist_ok=True)
    ids=list(range(FRAMES)) if sequence=='all' else [int(f) for f in sequence.split(',')];views=views or ['pov','side']
    assert ids and all(0<=i<FRAMES for i in ids) and set(views)<={'pov','side'}
    todo=[(i,v) for i in ids for v in views if not (out/v/f'f{i:04d}.exr').is_file()]
    if not todo:return
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=device(int(spp));sc.render.fps=FPS;sc.frame_start=0;sc.frame_end=FRAMES-1
    sc.render.use_motion_blur=True;sc.render.motion_blur_shutter=.42;sc.render.motion_blur_position='CENTER'
    forest_set();bird=Bird()
    bounce=bpy.data.lights.new('north sky through clearing','AREA');bounce.energy=355;bounce.shape='DISK';bounce.size=7.;bounce.color=(.83,.91,1.)
    sky=obj(bounce,'north sky through clearing');sky.location=(3.,-4.2,8.8);sky.rotation_euler=(Vector((3.,0.,5.8))-sky.location).to_track_quat('-Z','Y').to_euler()
    air.haze(.013,base=(.26,.39,.56),warm=(1.,.78,.51));air.sun_disc()
    pov=stage.camera(lens=21.,fstop=14.);pov.name='jay eye | equisolid'
    c=bpy.data.cameras.new('observer');c.lens=44.;c.clip_end=400;c.dof.use_dof=True;c.dof.aperture_fstop=6.3
    cams={'pov':pov,'side':obj(c,'observer | 44 mm')}
    # Match render.py: undisturbed linear beauty plus mist (distance/250m).
    sc.view_layers[0].use_pass_mist=True;w=sc.world.mist_settings;w.start,w.depth,w.falloff=0.,250.,'LINEAR'
    f=sc.render.image_settings;f.media_type='MULTI_LAYER_IMAGE';f.file_format='OPEN_EXR_MULTILAYER';f.color_depth='16';f.exr_codec='DWAA';f.color_mode='RGB';sc.render.use_file_extension=False
    track=out/'camera';track.mkdir(exist_ok=True);bake(bird,cams,sorted({i for i,_ in todo}),track)
    for i,v in todo:
        sc.frame_set(i);sc.camera=cams[v];bird.view(v)
        # As in the original squirrel POV, hide torso and head on camera rays
        # only. Looking steeply down would otherwise see the inside of the mesh.
        bird.bill.visible_camera=(v=='side')
        for o in bird.body.children:
            if o.name.startswith(('continuous mantle','layered body contour')):o.visible_camera=(v=='side')
        path=out/v/f'f{i:04d}.exr';path.parent.mkdir(exist_ok=True)
        tmp=path.with_suffix('.part.exr');sc.render.filepath=str(tmp);bpy.ops.render.render(write_still=True);tmp.replace(path)
        print(f'@@ {v} {i} {sample(i/FPS).phase.value}',flush=True)
    (out/'contacts.json').write_text(json.dumps(contacts(),indent=2))

if __name__=='__main__':main()