import os,sys,unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent/'src'))
from jay_grade import Finish,O


class Picture(unittest.TestCase):
    def setUp(self):
        self.loc=Path(os.environ.get('JAY_TEST_EXR',Path(__file__).parent/'build/Remaster/exr'))
        self.frame=int(os.environ.get('JAY_TEST_FRAME','16'))
        if not all((self.loc/v/f'f{self.frame:04d}.exr').is_file() for v in ('pov','side')):self.skipTest('Render both EXR views or set JAY_TEST_EXR and JAY_TEST_FRAME.')

    def test_pov_lens_roundtrip(self):
        for view in ('pov','side'):
            p=Finish(self.loc,view,self.frame);x,y,d=p.project(p.rays)
            np.testing.assert_allclose(x,p.x,atol=.002)
            np.testing.assert_allclose(y,p.y,atol=.002)
            np.testing.assert_allclose(d,1.,atol=3e-6)

    def test_passes_and_exposure(self):
        for view in ('pov','side'):
            p=Finish(self.loc,view,self.frame);im,z=p.source(self.frame);r,q,f=p.camdata(self.frame)
            self.assertEqual(im.shape,(1080,1920,3));self.assertEqual(z.shape,im.shape[:2]);self.assertTrue(np.isfinite(z).all());self.assertGreater(float(z.max()),3.)
            np.testing.assert_allclose(q@q.T,np.eye(3),atol=2e-6)
            self.assertGreater(f,.20);self.assertLess((im.max(-1)==0).mean(),.015)

class Dust(unittest.TestCase):
    def test_depth_occludes_dust(self):
        z=np.ones((30,30),np.float32);im=np.zeros((30,30,3),np.float32);col=np.ones(3,np.float32)
        O.dab(im,z,15.,15.,2.,1.,1.,col);self.assertEqual(im.max(),0.)
        O.dab(im,z,15.,15.,.55,1.,1.,col);self.assertGreater(im.max(),0.)


if __name__=='__main__':unittest.main()
