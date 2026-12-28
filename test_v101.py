import unittest
from unittest.mock import patch
import numpy as np
import studio10 as s

class MeshTests(unittest.TestCase):
    @unittest.skipUnless(s.native_topology,"requires Blood 10.1")
    def test_stable_fans(self):
        rng=np.random.default_rng(14)
        a=rng.integers(-4,5,(8000,15)).astype(np.float32)
        a[:110]=0
        n=s.normals(a)
        with patch.object(s,'native_topology',False):
            np.testing.assert_array_equal(n,s.normals(a))
    def test_edit(self):
        a=np.array([[0,0,0,1,0,0,0,1,0],[0,0,0,1,0,0,0,1,.4]],np.float32)
        before=s.normals(a)
        a[1,8]=-.4
        self.assertFalse(np.array_equal(before,s.normals(a)))
