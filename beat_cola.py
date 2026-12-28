"""Sync from the supplied master. Positions below are seconds in the uploaded recording."""
import numpy as np
START=8.550
marks=[START,9.625,9.892,10.695,10.963,11.758,12.828,13.901,14.438,14.972,16.577,16.839,17.116,17.651,18.183,18.72,19.25,20.86,21.38333333]
source=[0,34,42,72,80,95,123,157,168,184,229,239,269,277,285,300,310,346,360]
def at_frame(t,fps=30):
    times=np.rint((np.array(marks)-START)*fps)
    return float(np.interp(t,times,source))
def install(job):
    import danger
    from cola_edit import edit
    fps=job['fps'];job['frames']=round((marks[-1]-START)*fps)
    def timed(p,pixels,e,i):
        t=at_frame(i,fps)
        im=danger.render_base(p,pixels,e,at_frame(i+.5,fps)*fps/30-.5)
        return edit(im,t)
    danger.evaluate=timed
