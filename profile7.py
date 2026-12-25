"""Stage timing for any scene. Wraps the pipeline from outside, so the renderer itself is unchanged."""
import time, json, sys, os
import numpy as np
def attach(engine):
    import animations, hdr, camera7, fx7, cast_rigs, particles
    T = {}
    def wrap(mod, name, key):
        fn = getattr(mod, name)
        def w(*a, **k):
            t = time.perf_counter()
            try: return fn(*a, **k)
            finally: T[key] = T.get(key, 0) + time.perf_counter() - t
        setattr(mod, name, w)
    wrap(animations, "stage", "pose + geometry"); wrap(hdr, "trace", "ray tracing"); wrap(hdr, "camera", "camera"); wrap(fx7, "composite", "graphic composite"); wrap(cast_rigs, "bind", "cast geometry")
    lib = engine.lib
    class Lib:  # time native calls
        def __getattr__(s, k):
            f = getattr(lib, k)
            if k in ("finish", "bokeh_v6", "splat", "bake"):
                def g(*a):
                    t = time.perf_counter(); r = f(*a); T[k] = T.get(k, 0) + time.perf_counter() - t; return r
                return g
            return f
        def __setattr__(s, k, v): setattr(lib, k, v)
    engine.lib = Lib(); return T
