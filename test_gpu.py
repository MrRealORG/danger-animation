import os,unittest
from unittest.mock import patch,Mock
import numpy as np
import hdr

class GPU(unittest.TestCase):
    @patch.dict(os.environ,{'DANGER_REQUIRE_GPU':'1'})
    def test_no_silent_fallback(self):
        with patch.object(hdr,'gpu_library',return_value=None):
            with self.assertRaisesRegex(ValueError,'CUDA unavailable'):hdr.library()
        lib=Mock(gpu=True)
        lib.render_hdr_gpu.return_value=0
        a=np.zeros(12,np.float32)
        with self.assertRaisesRegex(ValueError,'CUDA trace failed'):
            hdr.trace(lib,a,a,None,a,2,2,1,0,a,a,5)
        lib.render_hdr.assert_not_called()

    def test_depth_only_on_central_sample(self):
        lib=Mock(gpu=True)
        a=np.zeros(12,np.float32)
        for flag in [5,4,6,7]:
            hdr.trace(lib,a,a,None,a,2,2,1,0,a,a,flag)
            self.assertEqual(lib.render_hdr_gpu.call_args.args[-2:],(a.ctypes.data if flag&1 else None,flag))

    @patch.dict(os.environ,{'DANGER_REQUIRE_GPU':'0','DANGER_GPU':'1'})
    def test_optional_fallback(self):
        lib=Mock(gpu=True)
        lib.render_hdr_gpu.return_value=0
        a=np.zeros(12,np.float32)
        hdr.trace(lib,a,a,None,a,2,2,1,0,a,a)
        self.assertFalse(lib.gpu)
        lib.render_hdr.assert_called_once()
