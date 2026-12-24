"""Procedural Eurasian-jay-inspired silhouette, individual feathers and gripping feet.
Designed at real scale. Model geometry is shared by the POV and outside camera.
"""
import math as m
import bpy
import numpy as np
from mathutils import Matrix, Vector
from bl import mesh, obj
from bird_flight import feet


def blend(a,b,t): return Vector(a).lerp(Vector(b),t)


def shader(name,c1,c2=None,rough=.72,veins=False):
    mat=bpy.data.materials.new(name); mat.diffuse_color=(*c1,1); mat.use_nodes=True
    t=mat.node_tree; p=t.nodes.get('Principled BSDF'); p.inputs['Roughness'].default_value=rough
    p.inputs['Base Color'].default_value=(*c1,1)
    if not c2: return mat
    coords=t.nodes.new('ShaderNodeTexCoord')
    if veins:
        ramp=t.nodes.new('ShaderNodeValToRGB'); r=ramp.color_ramp
        r.elements[0].position=.06; r.elements[0].color=(*c2,1); r.elements[1].position=.92;r.elements[1].color=(*c1,1)
        # Thin barbs along feather UV, fading through the vanes.
        ax=t.nodes.new('ShaderNodeSeparateXYZ'); t.links.new(coords.outputs['UV'],ax.inputs[0]); t.links.new(ax.outputs['Y'],ramp.inputs[0]); t.links.new(ramp.outputs[0],p.inputs['Base Color'])
        wav=t.nodes.new('ShaderNodeTexWave');wav.bands_direction='Y';wav.inputs['Scale'].default_value=32
        t.links.new(coords.outputs['UV'],wav.inputs['Vector'])
        bump=t.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.21;bump.inputs['Distance'].default_value=.00014
        t.links.new(wav.outputs['Color'],bump.inputs['Height']);t.links.new(bump.outputs[0],p.inputs['Normal'])
        p.inputs['Sheen Weight'].default_value=.25
    else:
        noise=t.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=48.;noise.inputs['Roughness'].default_value=.68
        t.links.new(coords.outputs['Generated'],noise.inputs['Vector']);r=t.nodes.new('ShaderNodeValToRGB')
        r.color_ramp.elements[0].color=(*c1,1);r.color_ramp.elements[1].color=(*c2,1)
        t.links.new(noise.outputs['Fac'],r.inputs[0]);t.links.new(r.outputs[0],p.inputs['Base Color'])
        bump=t.nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.00042;bump.inputs['Strength'].default_value=.38
        t.links.new(noise.outputs['Fac'],bump.inputs['Height']);t.links.new(bump.outputs[0],p.inputs['Normal'])
        p.inputs['Sheen Weight'].default_value=.18
    return mat


def ellipsoid(name,xyz,size,mat,parent=None,angle=0.):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20)
    o=bpy.context.object; o.name=name; o.parent=parent; o.location=xyz; o.scale=size
    o.rotation_euler.y=angle; o.data.materials.append(mat)
    for pp in o.data.polygons: pp.use_smooth=True
    return o


def beak(parent,mat):
    rings=[(.019,.0095,.0075,-.012),(.033,.010,.0071,-.013),(.047,.0065,.0055,-.014),
           (.058,.0034,.0036,-.017),(.064,.0006,.0011,-.020)]
    verts=[]; faces=[]
    for x,ry,rz,z in rings:
        for j in range(16):
            a=j*m.tau/16
            verts.append((x,ry*m.cos(a),z+rz*m.sin(a)*(1.0 if m.sin(a)>0 else .56)))
    for i in range(len(rings)-1):
        for j in range(16): faces.append((i*16+j,i*16+(j+1)%16,(i+1)*16+(j+1)%16,(i+1)*16+j))
    q=obj(mesh('beak',verts,faces,mat=mat),'beak');q.parent=parent
    return q


def feather_mesh(name,mat,band=None,blue=False):
    # Unit length from quill to rounded tip, unit *half* width. Cambered vane.
    n=16; verts=[]; uv=[]; faces=[]; strip=[]
    for j in range(n+1):
        u=j/n; w=.02+.98*m.sin(m.pi*u**.79)**.55
        for k in range(7):
            v=(k-3)/3
            x=v*w*(1 if v>0 else .82)+.24*u*u
            z=.21*(1-abs(v)**1.7)*w-.37*u**2+.12*v*u
            verts.append((u,x,z));uv.append((k/6,u))
    for j in range(n):
        for k in range(6):
            a=j*7+k; faces.append((a,a+7,a+8,a+1)); strip.append((1 if (j//2)%2 else 0) if blue else int(j>=11))
    me=mesh(name,verts,faces,uv,mat=mat)
    if band:
        me.materials.append(band)
        me.polygons.foreach_set('material_index',np.array(strip,np.int32))
    return me


def map_feather(o,root,direction,length,width,up):
    x=Vector(direction).normalized(); y=Vector(up).cross(x).normalized(); z=x.cross(y)
    mat=Matrix((x*length,y*width,z*width)).transposed().to_4x4(); mat.translation=Vector(root)
    o.matrix_basis=mat


def orient_seg(o,a,b,r1):
    q=Vector(b)-Vector(a);o.location=(Vector(a)+Vector(b))*.5
    o.rotation_mode='QUATERNION';o.rotation_quaternion=q.to_track_quat('Z','Y');o.scale=(r1,r1,max(q.length,.0001)*.59)


class Bird:
    def __init__(self):
        self.body=obj(None,'jay | torso');self.head=obj(None,'jay | head');self.head.parent=self.body
        self.head.location=(.066,0,.033)
        chest=shader('dun buff',(0.34,.144,.081),(.49,.26,.154))
        crown=shader('crown feather mottling',(.15,.068,.047),(.49,.30,.195))
        ivory=shader('pale lower breast',(.41,.32,.24),(.72,.59,.46))
        dark=shader('black-brown stripe',(.014,.009,.010),(.038,.024,.020))
        eye=shader('eyes | gloss',(.006,.0035,.003),rough=.23)
        iris=shader('iris',(.095,.062,.039),rough=.35)
        bill=shader('beak graphite',(.024,.029,.027),(.064,.048,.041),rough=.45)
        leg=shader('scaly toes',(.14,.080,.068),(.37,.228,.191),rough=.70)
        main=shader('slate primary',(.039,.044,.046),(.018,.021,.022),veins=True)
        edge=shader('primary umber',(.074,.069,.062),(.044,.040,.036),veins=True)
        warm=shader('russet wing mantle',(.32,.13,.073),(.19,.060,.04),veins=True)
        blue=shader('jay azure covert',(.036,.26,.49),(.011,.068,.159),veins=True)
        black=shader('blue covert | bands',(.013,.023,.040),(.01,.014,.027),veins=True)
        white=shader('cream secondary',(.71,.66,.52),(.31,.26,.19),veins=True)
        ellipsoid('dorsal torso',(-.018,0,0),(.091,.041,.043),chest,self.body,-.12)
        ellipsoid('breast',(.021,0,-.018),(.055,.034,.040),ivory,self.body,.31)
        ellipsoid('nape',(.047,0,.013),(.047,.033,.033),chest,self.body,.45)
        ellipsoid('crown',(.008,0,.008),(.036,.027,.031),crown,self.head,-.12)
        ellipsoid('white throat',(.021,0,-.014),(.026,.023,.019),ivory,self.head)
        self.bill=beak(self.head,bill)
        for s in (-1,1):
            cheek=ellipsoid('face patch',(.017,s*.022,.0),(.023,.010,.018),chest,self.head,.30)
            ellipsoid('malar stripe',(.023,s*.024,-.008),(.022,.009,.006),dark,self.head,-.39)
            ellipsoid('iris',(.023,s*.026,.011),(.0083,.0061,.0083),iris,self.head)
            ellipsoid('pupil',(.0238,s*.030,.0118),(.0053,.0039,.0058),eye,self.head)
            ellipsoid('nostril',(.039,s*.0085,-.0125),(.0023,.0013,.0015),dark,self.head)
        self.me={k:feather_mesh(k,a,b,bar) for k,a,b,bar in (
            ('flight feathers',main,edge,False),('cream secondary',main,white,False),('wing bar',blue,black,True),
            ('wing mantle',warm,None,False),('pale rump',white,None,False))}
        rng=np.random.default_rng(68);self.plumage=[]
        for row in range(4):
            for j in range(19):
                a=j*m.tau/19+row*.26
                x=.052-row*.032; y=.036*m.cos(a); z=.039*m.sin(a)-.007
                if z<-.026 and row<3:continue
                root=(x,y*.96,z*.95)
                feather=obj(self.me['wing mantle' if row<3 else 'pale rump'],'body coverlet');feather.parent=self.body
                map_feather(feather,root,(-1,.18*m.cos(a),.12*m.sin(a)),rng.uniform(.017,.027),rng.uniform(.0035,.0061),(0,m.cos(a),m.sin(a)))
                self.plumage.append(feather)
        # Dark streaks emerging between the fine feathers on the jay's crest.
        self.crest=[]
        for j in range(16):
            y=(j%8-3.5)*.0043; x=.006-(j//8)*.013+abs(y)*.19
            z=.036-.7*abs(y)
            tip=obj(self.me['flight feathers'],'crest pencil');tip.parent=self.head
            map_feather(tip,(x,y,z),(-1.,y*.8,.14),.016+(j//8)*.007,.0024,(0,0,1))
            self.crest.append(tip)
        self.tail=[]
        for k in range(10):
            f=obj(self.me['flight feathers'],'rectrix.%02d'%k);f.parent=self.body;self.tail.append(f)
        self.wings=[];self.legs=[]
        for s in (-1,1):
            wing=obj(None,'wing.L' if s==-1 else 'wing.R');wing.parent=self.body;wing.location=(.021,s*.023,.013)
            f=[]
            for name,n in (('flight feathers',10),('cream secondary',10),('wing bar',9),('wing mantle',10)):
                sub=[]
                for k in range(n):
                    o=obj(self.me[name],f'{name}.{s}.{k:02}');o.parent=wing;sub.append(o)
                f.append(sub)
            self.wings.append((s,wing,f))
            thigh=[ellipsoid('feathered thigh',(0,0,0),(1,1,1),chest),ellipsoid('tarsus',(0,0,0),(1,1,1),leg)]
            digits=[]
            for j in range(4):
                digits.append([ellipsoid('toe phalanx',(0,0,0),(1,1,1),leg if k<3 else bill) for k in range(4)])
            self.legs.append((s,thigh,digits))

    def view(self,view):
        # The virtual center eye is inside the bird's head. The skull/eyes
        # are hidden from camera rays only; retain the actual bill and shadows.
        for o in self.head.children:
            if o != self.bill:o.visible_camera=(view!='pov')

    def pose(self,p):
        q=Matrix(p.rotation.tolist()).to_4x4(); q.translation=p.p;self.body.matrix_world=q
        self.head.rotation_euler=(0,-p.nod,p.scan)
        for k,o in enumerate(self.tail):
            u=(k-4.5)/4.5; fan=.22+.63*p.fan
            map_feather(o,(-.074,u*.010,-.007+abs(u)*.002),(-1,u*fan,-.16+.36*p.fan),.133-abs(u)*.021,.012,(0,0,1))
        for s,wing,(prim,sec,cover,inner) in self.wings:
            wing.rotation_euler=(s*p.flap,.10*p.fan,-s*(1-p.spread)*.36)
            for k,o in enumerate(prim):
                u=k/9; root=(.004-.066*u,s*(.099-.030*u),-.006+u*.008)
                r=blend((-.051-u*.020,s*.024,-.010+u*.007),root,p.spread)
                tip=blend((-1,s*.010,-.32),(-.28-.71*u,s*(.96-.41*u),-.035-.16*u),p.spread)
                map_feather(o,r,tip,.164-.029*u,.014+.007*u,(0,0,1))
            for k,o in enumerate(sec):
                u=k/9; r=blend((-.030-u*.035,s*.027,.013-u*.008),(-.004-.040*u,s*(.089-.078*u),.003+u*.006),p.spread)
                tip=blend((-1,s*.020,-.38),(-.91,s*(.40-.30*u),-.16),p.spread)
                map_feather(o,r,tip,.121-.027*u,.0155,(0,0,1))
            for row,seq in enumerate((cover,inner)):
                for k,o in enumerate(seq):
                    u=k/(len(seq)-1);r=blend((-.021-u*.056,s*(.028+row*.002),.017-row*.002),(-.011+.027*row,s*(.134*u+.006),.009+row*.007),p.spread)
                    tip=blend((-1,s*.025,-.27),(-.85,s*.50,-.14),p.spread)
                    map_feather(o,r,tip,.064-.012*row,.012 if row else .015,(0,0,1))
        for s,limb,drawing in self.legs:
            hip,knee,ankle,digits,grip,bar=feet(p,s)
            orient_seg(limb[0],hip,knee,.0095);orient_seg(limb[1],knee,ankle,.0046)
            for line,parts in zip(digits,drawing):
                for k,o in enumerate(parts): orient_seg(o,line[k],line[k+1],(.0038,.0031,.00245,.0017)[k])