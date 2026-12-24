"""Validate the flight solve independently of Blender and video tools."""
import math
import sys
import unittest
import numpy as np
sys.path.insert(0,'src')
from bird_flight import FPS,FRAMES,HOME,AWAY,LIFTOFF,TOUCHDOWN,Phase,feet,sample,contacts

class FlightTests(unittest.TestCase):
    def test_full_motion_and_pose(self):
        data=[sample(i/FPS) for i in range(FRAMES)]
        self.assertEqual({p.phase for p in data},set(Phase))
        self.assertEqual(FRAMES,144)
        for p in data:
            self.assertTrue(np.isfinite(p.p).all())
            np.testing.assert_allclose(p.rotation.T@p.rotation,np.eye(3),atol=1e-12)
            self.assertAlmostEqual(np.linalg.det(p.rotation),1.)
        self.assertGreater(np.ptp([p.flap for p in data if p.phase==Phase.FLAP]),1.12)
        self.assertLess(np.ptp([p.flap for p in data if p.phase==Phase.GLIDE]),.12)
        vel=np.diff([p.p for p in data],axis=0)*FPS
        self.assertLess(np.linalg.norm(vel,axis=1).max(),2.4)
        self.assertGreater(np.linalg.norm(vel,axis=1).max(),1.7)

    def test_contact_locks_rest_and_release(self):
        for side in (-1,1):
            first=feet(sample(.45),side)
            last=feet(sample(5.99),side)
            for p,anchors,b in ((.98,first,HOME),(TOUCHDOWN,last,AWAY),(5.1,last,AWAY)):
                _,_,a,d,grip,perch=feet(sample(p),side)
                self.assertEqual(perch,b);self.assertEqual(grip,1)
                np.testing.assert_array_equal(a,anchors[2]);np.testing.assert_array_equal(d,anchors[3])
            self.assertEqual(feet(sample(LIFTOFF+.2),side)[4],0.)
            self.assertEqual(feet(sample(TOUCHDOWN-.5),side)[4],0.)

    def test_swept_foot_clearance_and_bounded_extension(self):
        for i in range(FRAMES*4):
            p=sample(i/(FPS*4))
            for side in (-1,1):
                h,k,a,d,g,b=feet(p,side)
                self.assertLess(np.linalg.norm(h-a),.17)
                for digit in d:
                    for n,(v,w) in enumerate(zip(digit,digit[1:])):
                        r=(.0038,.0031,.00245,.0017)[n]
                        for bar in (HOME,AWAY):
                            # Interpolate the phalanx axis and subtract radius;
                            # this is a conservative contact proxy, not mesh CCD.
                            for u in (0.,.25,.5,.75,1.):
                                self.assertGreaterEqual(bar.clearance(v*(1-u)+w*u)-r,-.0005)
        q=contacts()
        self.assertEqual(len(q),FRAMES)
        self.assertEqual(q[0]['locked_joints'],40)
        self.assertEqual(q[-1]['locked_joints'],40)
        self.assertIsNone(q[70]['min_surface_gap'])

if __name__=='__main__':unittest.main()
