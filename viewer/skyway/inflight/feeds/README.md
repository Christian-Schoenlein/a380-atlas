# Onboard cameras

Bundle `index.js` with Three, fflate and the GLSL text loader. Copy
`tail.bin` to `air/tail.bin` beside the aircraft viewer. There are no
other runtime assets for the camera feeds.

`createFeed(canvas, {signal, onReady, onError})` returns immediately.
The host owns the 16∶9 CSS box and the controls. The renderer owns the
canvas pixels. Use `select('tail')`, `select('forward')` or `select('down')`
to switch without restarting the shared clock, `suspend(true)` to stop
requesting frames, and `dispose()` or abort to release the scene.
The default is tail. Ready fires once, on the first rendered frame.

## Regeneration

Run from the repository root with the usual viewer dependencies, Chromium,
clang++ and the project Python environment. The bake reads the assembled
Flight packets, lights and sky sectors in build/skyway/air. It runs offline
with Playwright routing. Intermediate images go in qa/skyway/v2-feeds and
the temporary cloud sampler goes in build/v2-feeds.

```bash
node viewer/skyway/inflight/feeds/bake.mjs
```

The fin camera is attached at (66.6, 0, 23.66) metres in aircraft
coordinates. Its projective colour map comes from a 3840×2160 rendering
of the original flight materials and shadows. A separate visibility pass
retains a compact 3D mesh around this fixed lens. Wing flex and lens
vibration happen on the mesh while the sky follows the aircraft bank.
The forward camera shares the bank and horizon. The downward camera
traverses a repeating 20×24 km field of optical depth, sunlight and
altitude sampled from the Flight cloud generator. The views simulate a
cruise flight and do not represent actual geography or live footage.

## Local WebGL checks

```bash
PERF=1 LIFECYCLE=1 WIDTH=1280 TIMES='0 4 9 14 18 24 48 62' node viewer/skyway/inflight/feeds/test.mjs
WEBKIT=1 PERF=1 LIFECYCLE=1 WIDTH=1280 TIMES='0 4 9 14 18 24 48 62' node viewer/skyway/inflight/feeds/test.mjs
```

Use COMPACT=1 with WIDTH=784 for a coarse pointer and smaller textures.
PERF measures GPU readback per frame after warmup. LIFECYCLE checks early
selection, pause, resize, abort, disposal, reuse and fetch failure.
