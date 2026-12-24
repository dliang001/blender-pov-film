"""Forest Jay finishing: linear EXR, depth-aware reprojection, optical print.
Original MIT optics are in jay_optics_mit.py; this adapter uses the jay camera.
"""
import argparse,json,os
from pathlib import Path
import numpy as np
import cv2
from jay_flight import FPS
import jay_optics_mit as O

ROOT=Path(__file__).resolve().parent.parent
cv2.setNumThreads(1)


class Finish:
    def __init__(self,d,view,probe):
        self.d=Path(d);self.view=view;self.cam={int(p.stem):json.loads(p.read_text())[view] for p in (self.d/'camera').glob('[0-9]*.json') if p.stem.isdigit()}
        O.STORE.clear(); O.PSF=None
        c,z=O.load(self.d/view,probe); self.h,self.w=z.shape
        O.H,O.W,O.K=self.h,self.w,2*21/36*self.w
        self.f=44/36*self.w
        self.y,self.x=np.mgrid[:self.h,:self.w].astype(np.float32)
        rr=np.sqrt(((self.x-self.w*.5)/(self.w*.5))**2+((self.y-self.h*.5)/(self.h*.5))**2)
        self.vig=(1-.19*O.ss(.43,1.34,rr))[...,None].astype(np.float32)
        if view=='pov':self.rays=O.rays(self.w,self.h)
        else:
            self.rays=np.stack([(self.x+.5-self.w*.5)/self.f,(self.h*.5-self.y-.5)/self.f,-np.ones_like(self.x)],-1)
            self.rays/=np.linalg.norm(self.rays,axis=-1,keepdims=True)
        self.lut=np.load(ROOT/'build/agx.npz')['mhc'].astype(np.float32)
        g=np.random.default_rng(1902)
        self.p=g.uniform([-.5,-1.65,4.42],[8.4,2.25,7.05],(780,3)); self.v=g.normal([.019,.004,-.012],[.018,.022,.009],(780,3));self.seed=g.uniform(0,6.28,780);self.inten=g.lognormal(-4.8,.54,780)
        self.gr=[cv2.GaussianBlur(g.normal(0,1,(self.h,self.w)).astype(np.float32),(0,0),.61)[...,None] for _ in range(6)]

    def camdata(self,i):
        q=self.cam[i];return np.array(q['eye'],np.float32),np.array(q['rot'],np.float32),float(q['focus'])

    def project(self,c):
        d=np.maximum(np.linalg.norm(c,axis=-1),1e-8)
        if self.view=='pov':
            k=O.K/np.sqrt(np.maximum(2*d*(d-c[...,2]),1e-12))
        else:k=self.f/np.maximum(-c[...,2],1e-8)
        return self.w*.5+k*c[...,0]-.5,self.h*.5-k*c[...,1]-.5,d

    def source(self,i):return O.load(self.d/self.view,i)

    def reprojection(self,i,c,z):
        if self.view!='pov':return c,0
        e,R,_=self.camdata(i);ref=O.squash(c); acc=c.copy();weights=np.ones_like(z);n=0
        for j in (i-1,i+1,i-2,i+2):
            if j not in self.cam:continue
            ej,Rj,_=self.camdata(j);r=Rj.T@R
            if np.degrees(np.arccos(np.clip((np.trace(r)-1)/2,-1,1)))>2.1 or np.linalg.norm(e-ej)>.082:continue
            nxt=self.source(j)
            if nxt is None:continue
            cj,zj=nxt; x,y,d=self.project(((self.rays@r.T)*z[...,None])+Rj.T@(e-ej))
            s=cv2.remap(cj,x,y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=(0,0,0));g=cv2.remap(zj,x,y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
            w=np.exp(-((g-d)/(.04*d+.005))**2-(np.max(np.abs(O.squash(s)-ref),-1)/.038)**2)*(.42-.07*abs(i-j))
            w[(z<.25)|(x<1)|(y<1)|(x>=self.w-2)|(y>=self.h-2)|(z>180)]=0
            acc+=s*w[...,None];weights+=w;n+=1
        return acc/weights[...,None],n

    def dust(self,c,z,i):
        if self.view!='pov':return c
        e,R,focus=self.camdata(i);t=i/FPS;cam=(self.p+self.v*t-e)@R; sun=np.array([.73,.51,.45],np.float32)
        x,y,d=self.project(cam)
        l=self.inten*(.7+.3*np.cos(self.seed+2.1*t))*(.20+1.10*np.maximum(0,(self.p-e)@sun/d)**12)/(d*d+.05)
        r=np.clip(.015/14*O.K*np.abs(1/d-1/focus)+.4,.4,6.);g=(cam[:,2]<-.04)&(d>.11)&(d<4.5)&(x>=-5)&(x<self.w+5)&(y>=-5)&(y<self.h+5)
        lay=np.zeros_like(c);dx=.31*np.cos(self.seed);dy=.37*np.sin(self.seed)
        O.grains(lay,z,np.array([x[g]-dx[g],x[g],x[g]+dx[g]]),np.array([y[g]-dy[g],y[g],y[g]+dy[g]]),np.tile(d[g],(3,1)),np.tile(r[g],(3,1)),np.tile(l[g],(3,1)),np.array([1.0,.80,.56],np.float32))
        return c+lay/(1+lay.max(-1,keepdims=True))

    def frame(self,i,raw=False):
        c,z=self.source(i)
        if not np.isfinite(c).all() or not np.isfinite(z).all() or z.max()<=0:raise RuntimeError(f'Invalid color/depth in {self.view} frame {i}')
        n=0; dark=(c.max(2)<2e-6).mean()
        if dark>.015:raise RuntimeError(f'Black-hole threshold exceeded in {self.view} {i}: {dark:.4f}')
        if not raw:
            c,n=self.reprojection(i,c,z);c=self.dust(c,z,i);c=O.glare(c);c=O.fringe((c*self.vig).astype(np.float32))
        gain=np.float32(2**(.40 if self.view=='pov' else .55));im=O.agx(np.ascontiguousarray(c),self.lut,-14.,8.,gain)
        if not raw:
            im=O.grade(im);g=np.random.default_rng(i);q=self.gr[i%6];q=np.roll(q,(int(g.integers(self.h)),int(g.integers(self.w))),(0,1));l=im.mean(-1,keepdims=True);im=im+q*(.0045+.017*np.sqrt(np.clip(l,0,1)))
        return (np.clip(im,0,1)*255+.5).astype(np.uint8),n

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('exr');ap.add_argument('out');ap.add_argument('view',choices=['pov','side']);ap.add_argument('--frames');ap.add_argument('--raw',action='store_true');a=ap.parse_args()
    source=Path(a.exr);out=Path(a.out)/a.view;out.mkdir(parents=True,exist_ok=True)
    ids=[int(x) for x in a.frames.split(',')] if a.frames else sorted(int(p.stem[1:]) for p in (source/a.view).glob('f[0-9][0-9][0-9][0-9].exr'))
    assert ids
    F=Finish(source,a.view,ids[0]);stats=[]
    for i in ids:
        p=out/f'p{i:04d}.png'
        if p.exists():continue
        im,n=F.frame(i,a.raw);tmp=p.with_suffix('.part.png');assert cv2.imwrite(str(tmp),im[...,::-1],[cv2.IMWRITE_PNG_COMPRESSION,2]);tmp.replace(p);stats.append((i,n))
        if len(stats)%20==0:print(a.view,len(stats),'frames graded',flush=True)
    print(a.view,len(ids),'checked, new',len(stats),'reprojection enabled',sum(n>0 for i,n in stats),flush=True)
