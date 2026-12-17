"""Deterministic CPU checks in the media environment, independent of model access."""
import unittest
import numpy as np
from temporal import smooth

class MotionTests(unittest.TestCase):
    def test_static(self):
        a=np.random.default_rng(1).integers(0,256,(96,128,3),dtype=np.uint8)
        out=list(smooth([a]*4))
        self.assertEqual(len(out),4)
        for b in out: np.testing.assert_array_equal(a,b)
    def test_cut(self):
        a=np.full((128,192,3),20,np.uint8)
        frames=[a,a,255-a,255-a]
        for before,after in zip(frames,smooth(frames),strict=True):
            np.testing.assert_array_equal(before,after)
    def test_motion(self):
        frames=[]
        for x in range(16,65,4):
            frame=np.zeros((96,128,3),np.uint8)
            frame[30:60,x:x+30]=255
            frames.append(frame)
        for before,after in zip(frames,smooth(frames),strict=True):
            np.testing.assert_array_equal(before>128,after>128)
    def test_brightness(self):
        frames=[np.full((128,128,3),v,np.uint8) for v in (110,120,110,120,110)]
        before=np.array(frames,dtype=float)
        after=np.array(list(smooth(frames)),dtype=float)
        self.assertLess(np.std(after),np.std(before))
    def test_quiet_scene_local_change(self):
        # A low-contrast moving feature should survive a mostly static shot.
        a=np.full((96,128,3),100,np.uint8)
        b=a.copy()
        b[35:55,48:68]=112
        mid=list(smooth([a,b,a]))[1]
        self.assertGreaterEqual(int(mid[45,58,0]),111)

    def test_refuse_resize(self):
        with self.assertRaises(ValueError):
            list(smooth([np.zeros((96,n,3),np.uint8) for n in (64,96)]))

if __name__=="__main__": unittest.main()
