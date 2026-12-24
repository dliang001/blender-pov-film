"""Regression tests for safe reuse of a work copy. Never mutate the real build."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent

class WorkCopyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        for filename in ('run.sh','audit.py','assets.sh','requirements.txt'):
            shutil.copy2(ROOT/filename,self.path)
        shutil.copytree(ROOT/'src',self.path/'src',ignore=shutil.ignore_patterns('__pycache__'))
        # Link the entire venv: Python discovers site-packages via pyvenv.cfg.
        (self.path/'.venv').symlink_to(sys.prefix, target_is_directory=True)
        self.build = self.path/'build'
        self.build.mkdir()

    def call(self,*args,ok=True):
        proc = subprocess.run(args,cwd=self.path,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,text=True)
        self.assertEqual(proc.returncode==0,ok,proc.stdout)
        return proc.stdout

    def test_block_incomplete_assets(self):
        self.assertIn('Incomplete assets',self.call('bash','run.sh','status',ok=False))

    def test_guard_unknown_build(self):
        (self.build/'exr').mkdir()
        self.assertIn('Untracked build',self.call(sys.executable,'audit.py','guard',ok=False))

    def test_guard_post_only(self):
        self.call(sys.executable,'audit.py','guard')
        for name in ('post','weather','bird_flight','jay_render','scene'):
            with (self.path/'src'/f'{name}.py').open('a') as out:
                print('\n# changed for cache invalidation test',file=out)
            msg = self.call(sys.executable,'audit.py','guard',ok=name!='scene')
        self.assertIn('Scene or toolchain changed',msg)

    def test_active_build_and_invalid_input_preserve_config(self):
        command = ('bash','run.sh','weather')
        self.call(*command,'rain','--seed','42')
        config = self.path/'weather.json'
        chosen = config.read_bytes()
        self.assertEqual(json.loads(chosen)['seed'],42)
        self.call(*command,'snow','--fog','nan',ok=False)
        self.call(*command,'dusk','--wind','2',ok=False)
        self.assertEqual(chosen,config.read_bytes())
        (self.build/'.busy').mkdir()
        self.assertIn('Build busy',self.call(*command,'snow',ok=False))
        self.assertEqual(chosen,config.read_bytes())

if __name__=='__main__': unittest.main()