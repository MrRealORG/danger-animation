# Benchmarks

Same machine, scenes, samples and size, warm, median of 6 to 8 frames: Intel Xeon 2.60 GHz, 4 threads, no GPU. The film rows compare against the film's own v5-based engine, the last two against v6.0.
Reproduce with `bench7.py`. Settings: 2 temporal x 2 spatial samples, no adaptive sampling.

| Scene | Size | Old median / p95 | v7 median / p95 | Speed | Peak RAM old / v7 | Largest pixel change |
| --- | --- | --- | --- | --- | --- | --- |
| Film, sofa | 1080² | 4073 / 4484 ms | 1784 / 1860 ms | 2.28x | 229 / 230 MB | 1 of 255 |
| Film, TV creature | 1080² | 5235 / 6266 ms | 2530 / 2935 ms | 2.07x | 229 / 229 MB | 1 of 255 |
| Film, group shot | 1080² | 3984 / 4077 ms | 1770 / 1833 ms | 2.25x | 229 / 229 MB | 1 of 255 |
| Voltage, fast action | 720² | 1746 / 2410 ms | 1395 / 1757 ms | 1.25x | 198 / 198 MB | 3 of 255 |
| Cast show, imported rigs | 720² | 1957 / 2562 ms | 1935 / 2511 ms | 1.01x | 264 / 265 MB | 0 of 255 |

These are engine speedups at equal quality. Draft presets and `--fast` are separate and are not counted here.

## Where the time went
Before, at 720² on six film frames (1.98 s each): ray tracing 1.57 s, bokeh 0.34 s, finishing 0.03 s, pose and geometry 0.01 s. After (1.03 s): tracing 0.93 s, bokeh 0.03 s.
The gain comes from a box hierarchy with near-first traversal, cheaper triangle-node tests, and a bokeh loop that stops where no nearby pixel can contribute. Scenes made mostly of voxels gain little.

## Real renders in this session
The machine was also building the web app and running tests, so these are slower than the idle numbers above.

| Output | Frames | Wall time | Median / p95 frame | Waiting on encoder |
| --- | --- | --- | --- | --- |
| Wrong Floor v7, 1080² 30 fps, 2x2 samples | 809 | 27.2 min | 1885 / 2845 ms | 3.64 s |
| Wrong Floor v7, 240² 60 fps proof, 1x1 | 1618 | 1.5 min | 45 / 110 ms | 0.72 s |
| Impact and flight, 1080², 2x2 | 216 | 5.7 min | 1533 / 2118 ms | 1.55 s |
| Native 2160² sample, 2x2 | 6 | 0.6 min | 5294 / 5769 ms | 0.08 s |

## A 27-second film at 1080², 30 fps
Estimated by `danger7.py budget` from samples measured at half resolution and scaled by pixel count.

| Preset | Seconds per frame | Estimate | Fits 30 min with margin |
| --- | --- | --- | --- |
| draft | 0.96 | 13.0 min | yes |
| balanced | 2.19 | 29.5 min | no |
| high | 4.14 | 55.8 min | no |
| ultra | 8.49 | 114.5 min | no |

VRAM and CUDA timings were not measured. No GPU was available.
