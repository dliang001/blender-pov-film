"""Continuous anatomical silhouettes with laid, overlapping contour feathers."""
import math as m
import numpy as np
from bl import mesh,obj


def loft(name,parent,profile,mat):
    a=np.array(profile,float);x=np.linspace(a[0,0],a[-1,0],56)
    r=np.column_stack([np.interp(x,a[:,0],a[:,k]) for k in range(1,4)])
    for k in range(3):r[:,k]=np.convolve(np.pad(r[:,k],3,mode='edge'),np.array([1,3,6,7,6,3,1])/27,mode='valid')
    u=np.arange(40)*m.tau/40;M=len(u)
    v=np.stack(np.broadcast_arrays(x[:,None],r[:,0,None]*np.cos(u),r[:,2,None]+r[:,1,None]*np.sin(u)),-1)
    f=[(i*M+j,i*M+(j+1)%M,(i+1)*M+(j+1)%M,(i+1)*M+j) for i in range(len(x)-1) for j in range(M)]
    o=obj(mesh(name,v.reshape(-1,3),f,mat=mat),name);o.parent=parent
    return np.column_stack([x,r])


def plumes(name,profile,parent,palette,rng,count,head=False):
    V=[[] for _ in palette];F=[[] for _ in palette];U=[[] for _ in palette]
    lo,hi=profile[0,0],profile[-1,0];xx=profile[:,0]
    for j in range(count):
        x=rng.uniform(lo+.005,hi-.006);a=(j*2.39996+rng.uniform(-.11,.11))%m.tau
        r,z,c=[np.interp(x,xx,profile[:,k]) for k in (1,2,3)]
        n=np.array([0.,m.cos(a),m.sin(a)])
        if head and x>.010 and abs(n[2])<.68:continue
        base=np.array([x,r*n[1]*.993,c+z*n[2]*.994]);d=np.array([-1.,.075*n[1],.095*n[2]]);d/=np.linalg.norm(d)
        side=np.cross(n,d);side/=np.linalg.norm(side)
        length=rng.uniform(.006,.013) if head else rng.uniform(.011,.022);width=length*rng.uniform(.23,.38)
        k=3 if head and n[2]>.64 and rng.random()<.36 else (2 if n[2]<-.52 else int(rng.integers(0,2)))
        ix=len(V[k]);thin=rng.uniform(.00065,.0017);tilt=rng.uniform(-.18,.18)
        for u in (0.,.2,.48,.73,.91,1.):
            w=.09+.91*max(0,m.sin(m.pi*u**1.28))**.56 if u<1 else .025
            for s in (-1.,0.,1.):
                V[k].append(tuple(base+d*(length*u)+side*(width*(s*w+u*tilt))+n*((.7*u*u+.55*w*(1-s*s))*thin)))
                U[k].append(((s+1)*.5,u))
        for i in range(5):
            for z_ in range(2):
                e=ix+i*3+z_;F[k].append((e,e+3,e+4,e+1))
    for k in range(len(palette)):
        if V[k]:
            o=obj(mesh(f'{name}.{k}',V[k],F[k],U[k],mat=palette[k]),f'{name}.{k}');o.parent=parent


def build(bird,shader):
    body=shader('mantle and breast base',(.30,.176,.123),(.39,.258,.191)); brow=shader('crown and throat base',(.37,.305,.252),(.51,.43,.352))
    a=loft('continuous mantle breast and neck',bird.body,[(-.111,.001,.001,-.010),(-.091,.021,.019,-.010),(-.065,.036,.035,-.011),(-.03,.042,.048,-.007),(0.,.043,.050,-.005),(.028,.038,.045,0),(.054,.031,.035,.010),(.075,.025,.025,.024),(.093,.019,.018,.034),(.106,.006,.007,.039)],body)
    b=loft('continuous crown and throat',bird.head,[(-.031,.002,.005,.001),(-.019,.018,.023,.003),(-.008,.025,.029,.005),(.011,.026,.029,.004),(.027,.022,.020,0),(.040,.012,.011,-.007),(.047,.002,.003,-.009)],brow)
    blend=lambda name,c,q:shader(name,c,q,rough=.75,veins=True)
    rus=blend('fine muted russet contour',(.315,.186,.136),(.39,.24,.176));fawn=blend('fine fawn contour',(.36,.238,.167),(.37,.253,.193));buff=blend('pale buff underside',(.52,.404,.316),(.49,.364,.29))
    gray=blend('slate cream crown',(.49,.395,.308),(.44,.37,.306));ink=blend('black crest shaft',(.091,.068,.052),(.16,.11,.091))
    rng=np.random.default_rng(308);plumes('layered body contour',a,bird.body,[rus,fawn,buff,rus],rng,1190);plumes('fine crown contour',b,bird.head,[gray,gray,buff,ink],rng,620,True)
