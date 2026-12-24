"""A reusable flight track with analytically described perches and toe contacts.
Metres, seconds and radians. Bird model: +X forward, +Z up. No bpy dependency.
"""
from dataclasses import dataclass
from enum import Enum
import math as m
import numpy as np

FPS = 30
ALTITUDE = 2.6
SECONDS = 6
FRAMES = FPS*SECONDS


def smooth(a,b,t):
    u = np.clip((t-a)/(b-a),0,1)
    return float(u*u*(3-2*u))


def curve(keys,t):
    """Cubic Hermite path with authored speeds; clamp outside the track."""
    for (a,p,v),(b,q,w) in zip(keys,keys[1:]):
        if t<=b:
            u = float(np.clip((t-a)/(b-a),0,1)); u2=u*u; u3=u2*u
            return (2*u3-3*u2+1)*p+(u3-2*u2+u)*(b-a)*v+(-2*u3+3*u2)*q+(u3-u2)*(b-a)*w
    return keys[-1][1]


@dataclass(frozen=True)
class Perch:
    x: float
    z: float
    radius: float
    y: float

    def surface(self, angle, side):
        return np.array([self.x+self.radius*m.sin(angle),self.y+side,self.z+self.radius*m.cos(angle)])

    def clearance(self,p):
        return m.hypot(p[0]-self.x,p[2]-self.z)-self.radius


HOME = Perch(0.,2.78+ALTITUDE,.042,0.)
AWAY = Perch(5.95,2.52+ALTITUDE,.039,.40)
LIFTOFF, TOUCHDOWN = 1.025, 4.875
# Hip motion stays gentle on the perch. Contact is independent of the torso.
KEYS = tuple((t,np.array(p,dtype=float)+[0,0,ALTITUDE],np.array(v,dtype=float)) for t,p,v in (
    (0.,(-.006,0.,2.919),(0.,0.,0.)), (.55,(-.006,0.,2.919),(0.,0.,0.)),
    (.84,(-.047,0.,2.882),(.025,0.,0.)), (LIFTOFF,(.038,0.,3.011),(1.57,.05,.79)),
    (1.6,(1.18,.09,3.46),(1.9,.28,.37)), (2.48,(2.72,.45,3.55),(1.56,.36,-.20)),
    (3.42,(4.07,.69,3.24),(1.42,.04,-.40)), (4.25,(5.17,.56,2.863),(1.34,-.22,-.35)),
    (4.66,(5.72,.433,2.756),(1.04,-.16,-.22)), (TOUCHDOWN,(5.963,.4,2.71),(.46,0.,-.28)),
    (5.07,(6.002,.4,2.649),(0.,0.,-.04)),(5.46,(5.946,.4,2.662),(0.,0.,0.)),
    (6.,(5.946,.4,2.662),(0.,0.,0.))))


class Phase(str,Enum):
    READY='perch'; PUSH='push'; FLAP='flap'; GLIDE='glide'; BRAKE='brake'; SETTLE='settle'


@dataclass(frozen=True)
class Pose:
    t: float
    p: np.ndarray
    yaw: float
    pitch: float
    roll: float
    flap: float
    spread: float
    fan: float
    scan: float
    nod: float
    phase: Phase

    @property
    def rotation(self):
        a,b,c=self.yaw,-self.pitch,self.roll
        ca,sa,cb,sb,cc,sc=m.cos(a),m.sin(a),m.cos(b),m.sin(b),m.cos(c),m.sin(c)
        return np.array([[ca*cb,ca*sb*sc-sa*cc,ca*sb*cc+sa*sc],
                         [sa*cb,sa*sb*sc+ca*cc,sa*sb*cc-ca*sc],[-sb,cb*sc,cb*cc]])

    def world(self,p):
        return self.p+self.rotation@p


def sample(t):
    spread = smooth(.82,1.13,t)*(1-smooth(4.95,5.30,t))
    throttle = (smooth(.91,1.10,t)*(1-smooth(1.93,2.18,t)) + .73*smooth(3.88,4.13,t)*(1-smooth(4.82,5.05,t)))
    flap = .71*throttle*m.sin(2*m.pi*(3.28*(t-1.025)+.17))+.10*spread
    fan = max(.22*spread, smooth(3.85,4.75,t)*(1-smooth(4.96,5.25,t)))
    yaw = .25*smooth(1.,1.95,t)-.40*smooth(2.22,3.55,t)+.15*smooth(4.36,4.88,t)
    pitch = (-.135*smooth(.63,.93,t)+.55*smooth(.96,1.27,t)-.54*smooth(1.40,2.03,t)
             -.05*smooth(2.22,3.30,t)+.62*smooth(3.94,4.79,t)-.42*smooth(4.9,5.24,t))
    roll = (.20*smooth(1.1,1.58,t)-.35*smooth(2.10,2.8,t)+.15*smooth(3.14,3.72,t))*spread
    scan = -.20*smooth(.04,.29,t)+.25*smooth(.3,.58,t)-.05*smooth(.60,.87,t)
    scan += .25*smooth(5.22,5.65,t)-.15*smooth(5.68,6.0,t)
    nod = .12*smooth(.16,.42,t)-.15*smooth(.48,.79,t)-.31*smooth(3.98,4.73,t)+.34*smooth(4.90,5.23,t)
    phase = next(x for end,x in ((.74,Phase.READY),(LIFTOFF,Phase.PUSH),(2.15,Phase.FLAP),
                (3.94,Phase.GLIDE),(TOUCHDOWN,Phase.BRAKE),(m.inf,Phase.SETTLE)) if t<end)
    return Pose(t,curve(KEYS,t),yaw,pitch,roll,flap,spread,fan,scan,nod,phase)


TOES = ((1.14,-.013),(1.41,0.),(1.16,.014),(-1.02,-.005))


def feet(pose,side):
    """Hip, knee, ankle and four jointed toe centerlines, with surface locking.

    Control IK matches the hip to the ankle; foot/branch contact is an explicit
    constraint. Digits have four joints plus a hooked claw tip outside the bark.
    """
    t=pose.t
    sole=.0050
    hip=pose.world(np.array([-.020,side*.022,-.030]))
    airborne=pose.world(np.array([-.046,side*.029,-.046]))
    reach=smooth(3.97,4.78,t)
    airborne=airborne*(1-reach)+pose.world(np.array([.041,side*.033,-.103]))*reach
    take=1-smooth(LIFTOFF,LIFTOFF+.102,t)
    arrive=smooth(4.68,TOUCHDOWN,t)
    sign=1 if side>0 else -1
    perch=HOME if t<2.5 else AWAY
    grip=take if t<2.5 else arrive
    rooted=perch.surface(0,side*.038)+[0,0,sole+.007]
    ankle=airborne*(1-grip)+rooted*grip
    # The knee pole stays ahead of the hip, as in a flexed avian leg.
    v=ankle-hip; length=np.linalg.norm(v); axis=v/max(length,1e-9)
    pole=pose.rotation@np.array([1.,side*.08,0.]); pole-=np.dot(pole,axis)*axis
    knee=hip+.45*v+pole/max(np.linalg.norm(pole),1e-9)*(.014+.021*(1-grip))
    digits=[]
    for angle,fork in TOES:
        moving=[]
        for u in (0.,.24,.52,.78,1.):
            # Every joint sits outside the *same* cylinder used by the mesh.
            a=angle*u
            surf=np.array([m.sin(a),0,m.cos(a)])
            q=perch.surface(a,side*.038+fork*sign*u)+surf*(sole+.007*(1-u)**2)
            c=.045*m.sin(a) if angle>0 else -.028*m.sin(abs(a))
            stretch=.018*reach*(1-arrive)
            off=np.array([(c+stretch*u)*u, fork*sign*u*.75, -.008*u-.013*u*u])
            xyz=airborne+pose.rotation@off
            p=xyz*(1-grip)+q*grip
            # A blending chord can cut the cylindrical branch even when the
            # two endpoints are outside. Project back onto the clearance shell.
            for bar in (HOME,AWAY):
                if abs(p[1]-bar.y)>.24:continue
                xz=p[[0,2]]-[bar.x,bar.z]
                rr=np.linalg.norm(xz)
                if rr<bar.radius+sole:
                    p[[0,2]]=np.array([bar.x,bar.z])+xz/max(1e-8,rr)*(bar.radius+sole)
            moving.append(p)
        digits.append(np.array(moving))
    return hip,knee,ankle,digits,grip,perch


def contacts():
    data=[]
    for i in range(FRAMES):
        p=sample(i/FPS)
        distances=[]
        for side in (-1,1):
            _,_,_,digits,grip,bar=feet(p,side)
            distances.extend([bar.clearance(j) for d in digits for j in d] if grip==1. else [])
        data.append(dict(frame=i,t=p.t,phase=p.phase.value,position=p.p.tolist(),
                         locked_joints=len(distances),min_surface_gap=min(distances) if distances else None))
    return data