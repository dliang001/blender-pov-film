"""Run with .venv/bin/python -m unittest -v test_weather from a work copy."""
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
sys.path.insert(0,'src')
import weather as w

class PresetTests(unittest.TestCase):
    def test_default_and_overlay(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'weather.json'
            self.assertEqual(w.load(path),w.PRESETS['snow'])
            path.write_text('{"preset":"rain","seed":101}')
            self.assertEqual(w.load(path),replace(w.PRESETS['rain'],seed=101))
            path.write_text('{"preset":"hail"}')
            with self.assertRaises(ValueError): w.load(path)

    def test_invalid(self):
        for key,value in [('fog',float('nan')),('fog',-.01),('seed',-1),('seed',2**32),
                          ('seed',True),('density',5),('wind',7),('wind',float('inf'))]:
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                replace(w.PRESETS['rain'],**{key:value})

    def test_clear_and_fog(self):
        rgb = np.zeros((1,3,3),np.float32)
        args = (rgb,np.array([[.1,3.,15.]],np.float32),np.zeros_like(rgb),[0,0,-1],0)
        self.assertIs(w.atmosphere(*args,w.PRESETS['clear']),rgb)
        fog = w.atmosphere(*args,w.PRESETS['fog'])
        self.assertEqual(fog[0,0].max(),0)
        self.assertTrue(np.all(np.diff(fog,axis=1)>0))

@unittest.skipUnless(Path('build/exr/f0310.exr').is_file(),'run look or compare for integration tests')
class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import post
        cls.post = post

    def test_particle_depth_and_repeatability(self):
        p = self.post
        rgb = np.zeros((p.H,p.W,3),np.float32)
        depth = np.full(rgb.shape[:2],10.,np.float32)
        for name in ('snow','blizzard','wind','rain'):
            with self.subTest(preset=name):
                cfg = w.PRESETS[name]
                a = p.Flurry(cfg).add(rgb,depth,310)
                self.assertGreater(a.max(),0)
                np.testing.assert_array_equal(a,p.Flurry(cfg).add(rgb,depth,310))
                self.assertFalse(np.array_equal(a,p.Flurry(replace(cfg,seed=42)).add(rgb,depth,310)))
                self.assertEqual(p.Flurry(cfg).add(rgb,depth*.0001,310).max(),0)

    def test_heavy_snow(self):
        p=self.post; rgb=np.zeros((p.H,p.W,3),np.float32)
        depth=np.full(rgb.shape[:2],10.,np.float32)
        particles=lambda key: p.Flurry(w.PRESETS[key]).add(rgb,depth,310)
        light,heavy=particles('snow'),particles('blizzard')
        self.assertGreater(heavy.sum(),2.*light.sum())
        self.assertGreater((heavy.max(axis=-1)>.025).sum(),(light.max(axis=-1)>.025).sum())

    def test_real_frame(self):
        p = self.post
        frame = p.prepare('build/exr',310)
        images = []
        for cfg in w.PRESETS.values():
            pic,_ = p.finish('build/exr',310,cfg=cfg,prepared=frame)
            self.assertEqual(pic.shape,(1080,1920,3))
            self.assertGreater(pic.mean(),4.)
            self.assertFalse(any(np.array_equal(pic,other) for other in images))
            images.append(pic)
        np.testing.assert_array_equal(images[0],p.finish('build/exr',310,cfg=w.PRESETS['snow'])[0])

if __name__=='__main__': unittest.main()