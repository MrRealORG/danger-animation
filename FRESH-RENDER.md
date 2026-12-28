# Fresh CPU render experiment on v9.1

The base is MrRealORG/danger-animation at 15d85c2c98e7d04f078684042a503953de6432a9. Run the regular danger9.py commands. CPU compilation occurs automatically. No frame cache is needed.

The Pulse profile sampled a warmed four-thread CPU process during 15 frames. Among samples in the native renderer, voxel traversal and volumetric fog were the two largest functions. The checked-in experiment specializes primary and shadow traversal and bounds ascending rays by the highest populated brick ahead. It also solves the initial empty-terrain light field directly. Actor shading, geometry, sky, camera, motion samples and fog steps remain active. An experimental vector fog path and a lens arithmetic rewrite were discarded after pixel comparisons.

## Reproduce

Use a separate checkout of the base commit. Build both CPU libraries once before benchmarking to exclude compilation. Run from this directory with the v9.1 Python dependencies and g++ installed.

```sh
python -B bench92.py ../base91src --frames 12
```

The test uses two separate workers restricted to the same four logical CPUs. It alternates which runs first and uses native 480×270 Studio settings, two temporal samples and up to three spatial samples. It disables the frame cache and directly evaluates frames 26 to 37, bypassing encoded chunks. Setup and first lighting bake are included, process startup, writing and encoding excluded. Raw times are milliseconds in baseline and candidate order. The original run used the OS affinity mask and requested OpenMP thread placement by topology. libgomp warned about missing topology in the container, so the script now specifies the logical CPUs explicitly.

| Scene | v9.1 | Candidate | Total speedup | After first frame |
|---|---:|---:|---:|---:|
| Face close-up | 3.305 s | 2.370 s | 1.39× | 1.04× |
| Pulse | 6.962 s | 6.801 s | 1.02× | 1.02× |

All 24 RGB arrays matched. Face setup plus first frame took 1.634 vs 0.766 seconds. Gains mainly apply to initializing scenes without terrain. A separate unpinned run showed 1.29× and 0.89× respectively. Small differences are within the variation observed on this shared host. These results do not establish a sustained 2× speedup. See bench92.jsonl and bench92-unbound.jsonl. GPU performance was not tested.
