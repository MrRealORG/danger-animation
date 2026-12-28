# LAST SIP • IMITADORA FUNK

GamerGG19, Fuxion and Verity • 385 frames at 30 fps • portrait UHD

## Google Colab
1. Open Danger-v10.ipynb on a GPU runtime with nvcc.
2. Run the setup cell. Pick the intact Danger-v10.1.zip when prompted.
3. Check the small stills and run the movie cell. For sound, supply your local audio as imitadora-edit.wav in the engine folder.
4. The final cell downloads Last-Sip-IMI-4K.mp4. Keep the runtime open. Resume is optional if you interrupt a render and still have the same working directory.

## Linux
Run in the extracted Danger10 directory with Python 3.11 or 3.12, FFmpeg and g++ with OpenMP. For NVIDIA rendering you also need nvcc.

    python -m pip install -r requirements.txt
    python render_last_sip.py --gpu

Omit --gpu to render on CPU. The default is a fresh Studio render at 2160 × 3840, 30 fps. Use --fps 60 for 770 individually sampled frames. The --quality master option increases samples and render time. --resume reuses complete one-second video chunks from a previous render on the same device.

    python render_last_sip.py --still 56 --size 720x1280
    python render_last_sip.py --quality draft --size 720x1280 --out Preview.mp4

## Edit guide

- director_cola.py writes the authored poses and camera paths to cola.json. Running it replaces any direct edits made to that JSON.
- cola_fx.py handles the lounge set, soda can, character expressions and the giant's arm and hand deformation.
- cola_edit.py controls the minimal white skull, impact frames, color and motion lines.
- beat_cola.py retimes animation from the authored timeline to the master audio. Use render_last_sip.py so this mapping is active.
- The private project used an edited stereo excerpt of the supplied IMITADORA FUNK (Slowed) MP3. It starts 8.550 seconds into the recording. No additional sound effects are mixed in. The drop near 17.116 seconds in the recording meets the skull on frame 257 at 30 fps. The excerpt is 616000 samples per channel at 48 kHz.
- Asset credits are in ATTRIBUTION.md and assets/skins/danger/sources.json.

The preview uses the draft sampling preset. The studio and master modes sample the same motion and lights at higher quality. CPU and GPU results can vary slightly.
