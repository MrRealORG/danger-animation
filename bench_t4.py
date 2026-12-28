"""Compare fresh frames on the same CUDA device, excluding setup and encoding."""
import argparse
import json
import os
import time
import numpy as np
import render7


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", nargs="?", default="scenes/v82/pulse.d7")
    parser.add_argument("--frames", type=int, default=6)
    parser.add_argument("--size", default="1920x1080")
    args = parser.parse_args()
    if args.frames < 1:
        parser.error("Need at least one frame")
    os.environ.update(DANGER_REQUIRE_GPU="1", DANGER_T4="1")
    job = render7.setup(args.scene, size=render7.size_of(args.size), quality="studio",
                        look="studio", cpu=False, frame_cache=0, fps=30)
    render7.open_engine(job)
    import hdr
    if not hdr.device_lens(job["p"]):
        parser.error("Pre-lens effects require CPU processing. Pick another scene.")
    print(job["device"], job["core"], flush=True)

    def run(mode, index):
        os.environ["DANGER_T4"] = str(mode)
        t = time.perf_counter()
        im = render7.frame(job, index)
        return time.perf_counter()-t, np.asarray(im, dtype=np.int16)

    for mode in (0, 1):
        run(mode, 0)
    times = [[], []]
    errors = []
    indices = np.linspace(0, job["frames"]-1, min(args.frames, job["frames"]), dtype=int)
    for j, index in enumerate(indices):
        images = {}
        for mode in (j % 2, 1-j % 2):
            elapsed, images[mode] = run(mode, int(index))
            times[mode].append(elapsed)
        diff = np.abs(images[0]-images[1])
        errors.append((float(diff.mean()), int(diff.max())))
        print(f"Frame {index}: standard {times[0][-1]:.3f}s, T4 {times[1][-1]:.3f}s, "
              f"mean RGB difference {errors[-1][0]:.4f}/255", flush=True)
    baseline, new = map(sum, times)
    print(json.dumps(dict(fresh_frames=len(indices), speedup=round(baseline/new, 3),
                          mean_rgb_error=float(np.mean([e[0] for e in errors])),
                          peak_rgb_error=max(e[1] for e in errors),
                          estimated_minutes_900_frames_excluding_setup_and_encode=
                          round(new/len(indices)*900/60, 2)), indent=2))


if __name__ == "__main__":
    main()
