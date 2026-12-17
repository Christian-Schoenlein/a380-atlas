# Music for A380 Flight

These are original instrumental scores. Every sound, including the percussion, early reflections and reverb tails, comes from oscillators, envelopes and seeded noise in `studio.py`. The generator reads no recordings, samples, instruments or network resources. The scores are in `scores.py`. Beat positions start at zero. A phrase entry such as `1.5:Eb4:.6:.8` gives the onset in beats, pitch, length in beats and optional relative accent.

| File | Title | Score | Suggested film cue |
| --- | --- | --- | --- |
| track-1.m4a | Cabin Lights | 74 bpm, 4/4, E-flat major. Swing piano, muted plucks, brushed percussion. | Cabin walk from the first downbeat, or start at 0:13 for the groove. |
| track-2.m4a | Over Labrador | 68 bpm, 3/4, D major. Bowed lines and glass harmonics crossing a sustained open fifth. | Wide aircraft shots from 0:21. The highest string response is near 1:09. |
| track-3.m4a | Final Approach | 100 bpm, 4/4, F-sharp minor moving to A major. Syncopated plucks, melodic bass and a pulsing pad. | Departure from 0:00. Mechanical motion from 0:19.2 or the returning theme at 1:16.8. |

Cues are suggestions for editing. All files are complete standalone songs with composed cadences. Allow a short fade when cutting to an earlier end or entering partway through a song.

## Offline build

From the repository root, use the existing environment with NumPy and SciPy, plus FFmpeg and ffprobe on PATH. The reference render used Python 3.12.14, NumPy 2.5.5, SciPy 1.18.1 and FFmpeg 9.0.2 with its native AAC encoder.

```bash
.venv/bin/python -B viewer/skyway/inflight/music/render.py
.venv/bin/python -B viewer/skyway/inflight/music/audit.py
```

Append one or more track numbers to the render command to generate just those scores. Rendering replaces the corresponding files in `build/skyway/entertainment/`. Run it separately from the web build. The generator and audit write local measurements under `qa/skyway/v2-music/`. No Python or synthesis code runs in the browser.

The renderer targets −17 LUFS integrated, 44.1 kHz stereo AAC-LC and 160 kbps with the MP4 index at the beginning. It corrects bitrate drift from the original floating-point mix. The audit decodes the final files, checks headroom, boundaries and mono compatibility, and logs stereo balance, spectrum, per-second level and SHA-256. A different encoder or numerical library can change the hashes.
