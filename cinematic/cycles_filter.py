import numpy as np, oidn, ctypes, os

lin = np.load("samplebuffer.npy")
h, w, _ = lin.shape
output = np.empty_like(lin)
dev = oidn.NewDevice()
oidn.CommitDevice(dev)
filt = oidn.NewFilter(dev, "RT")
oidn.SetSharedFilterImage(filt, "color", lin, oidn.FORMAT_FLOAT3, w, h)
oidn.SetSharedFilterImage(filt, "output", output, oidn.FORMAT_FLOAT3, w, h)
lib = ctypes.CDLL(os.path.dirname(oidn.__file__) + "/lib.linux.x64/libOpenImageDenoise.so.1.4.3")
flag = lib.oidnSetFilter1b
flag.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_bool]
flag.restype = None
flag(filt, b"hdr", True)
oidn.CommitFilter(filt)
oidn.ExecuteFilter(filt)
assert oidn.GetDeviceError(dev) == 0
oidn.ReleaseFilter(filt)
oidn.ReleaseDevice(dev)
np.save("filtered.npy", output)
