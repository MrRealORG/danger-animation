# Danger Animation 7.0 • Build selection

Use the engine in this folder for the next Wrong Floor edit. [START_HERE.md](START_HERE.md) has the one-command render. Open [comparison/index.html](comparison/index.html) locally for the two builds side by side. The accompanying JSON contains raw measurements.

## Choice

I picked the engine from implement-danger-v7-prompt.zip (A) after recovering its missing assets. The Filebin release Danger-Animation-v7.0.zip (B) has a more convenient standalone editor and came with the media required for the film. Both versions have their own scene language. Keep A's .d7 files and its renderer together.

A used less CPU render time on the opening and TV shots. B was slightly quicker on the group reveal. The renders matched pixel for pixel on the sampled 1080-square TV and group shots. At the sofa, B lowers the can earlier and exposes the mouth sooner. A holds the can higher during the reaction. Both rigs passed their can contact and camera lock tests.

| Wrong Floor frame | A mean, ms | B mean, ms |
| --- | ---: | ---: |
| 21 · Sofa | 687 | 848 |
| 262 · TV | 1,213 | 1,844 |
| 421 · Group | 1,362 | 1,311 |
| Mean of all six observations per build | 1,087 | 1,334 |

The six observations cover three frames twice at 1080 × 1080. A took 18.5% less time on average for this sample. The test used four CPU threads, one temporal and one spatial sample, adaptive sampling disabled, and a warm-up render before each run. The two passes reversed run order. This measures frame evaluation. Compilation, encoding and cold startup are outside the timings. These settings differ from the bundled balanced presets, which use different spatial sample counts. Results on a full movie or GPU can vary.

## Packaging

The two input hashes are recorded here for identification.

- A  ba51c0ceb5ba0c2afa1ea81d3d6b1fe77462afc260f5fde398ea6b08c0e93aa9
- B  34e8fdb8954d2c86f25c2b8903924ecbc2c448ca621b6c73514a8d14413cc222

I restored missing binary assets from the original v6 engine and Wrong-Floor-GamerGG19.zip. RESTORED-ASSETS.json lists the source and SHA-256 of each. All 57 checksums in the original film fixture passed. The first A audio test failed while Aftershock-FX.opus was missing. It passed after restoration.

The engine and shot code are unchanged. The shell launcher now accepts flags before a scene is specified, uses installed dependencies when available and preserves the default soundtrack. Run it from this folder using Bash. The optional-studio folder contains A's separate browser editor source and six restored preview skins. The original site demo videos and hosted archive are absent. See optional-studio/README.md for database requirements. The browser app was not tested or deployed.

Both renderers exported a short 12-frame 240 × 240 H.264 sample at 60 fps with stereo AAC across a chunk boundary. This comparison did not run CUDA, NVENC, Colab or a complete UHD movie. STATUS.md and BENCHMARKS.md describe the original author's tests. The measurements in comparison/ are from this comparison.

## Regression results

After recovery, Python unittest discovery completed with 105 passes and one skip for A, and 116 passes and one skip for B. The suites contain different tests. Both skipped the optional NightTape check that depends on a local ZIP. Neither reported failures. CPU fallback mocks do not exercise a real CUDA device.
