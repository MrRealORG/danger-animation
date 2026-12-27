# Danger Animation 8.1 · 1080p renderer preview

The target was 10× at equal sampling. The measured CPU result was **1.52×** across all timed work. This is a frame benchmark, not a full movie export. No NVIDIA device was available. Both v7 and v8.1 built for sm_75 using CUDA 13.5, loaded normally and reported zero usable devices. No GPU timing or GPU image comparison is claimed.

## CPU measurements

Reference [v7 d0eb0c9](https://github.com/MrRealORG/danger-animation/commit/d0eb0c976dd6a941dd482f502c68992c680e44f0). AMD EPYC 9V74, four OpenMP threads. Both engines rendered 1920 × 1080 at native scale with the same horizontal reframing of square scenes, two temporal samples and two spatial samples, and adaptive sampling disabled. This tests image generation including scene evaluation and finishing, excluding startup, compilation, disk writes and encoding. No frame cache was used.

| Source frames | v7 median | v8.1 median | Speedup |
|---|---:|---:|---:|
| Wrong Floor 21, 262, 421 | 2833.76 ms | 2055.05 ms | 1.38× |
| Face close-up 14, 50, 106 | 1744.18 ms | 881.11 ms | 1.98× |
| Scale and locks 10, 47, 74 | 1761.10 ms | 1348.27 ms | 1.31× |

Each process warmed the first frame per scene, then rendered each frame twice in alternating order. Total time for 18 measured frames per version was 39.354 s vs 25.904 s. Each first pass was compared channel by channel. The peak absolute RGB difference was 1/255. These small rounding differences mean the outputs are not byte-identical. The sample is small, so repeat for your own scenes before forecasting render time. [Raw measurements](cpu1080.jsonl).

## Changes

The CPU builds a bounding volume hierarchy using binned surface area estimates. It precomputes box bounds, limits split depth, and keeps the original actor indices for texture noise and hit ordering. The CUDA tracer uses the same hierarchy and skips entire subtrees on misses. It also skips voxel walks in empty worlds and reuses unchanged texture bytes between shutter samples. Changed skin bytes invalidate cached uploads even when the source pointer is reused. The CPU and GPU benchmarks use the same production entry points as danger7.py.

## Reproduce

Use the two folders in Danger-1080p-kit.zip or provide a pristine v7 checkout. In the newer directory run the following.

```bash
python -m pip install -r requirements.txt
python bench1080.py ../baseline7
python bench1080.py ../baseline7 --gpu --repeats 4
```

The GPU command requires a CUDA device and nvcc. It enforces hardware ray tracing and fails if tracing falls back. Animation, scene setup and some effects still use CPU time. For Google Colab, open Danger-1080p.ipynb in a GPU runtime and upload the comparison kit when prompted. It saves the measured results as JSON. The GPU and CPU comparison rows each pair two runs on the same device class. Avoid comparing Colab timings to this local CPU as if the hosts were identical.
