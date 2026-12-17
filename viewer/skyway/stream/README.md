# A380 Light HTTP inspector

This adapter builds the full Three.js inspector from the offline viewer. It leaves the offline HTML, viewer sources and packaged model untouched. Use Node 22+ with the dependencies in `viewer/node_modules` installed.

## Generate and verify

Run from the repository root. Both scripts accept an edition directory and an output **Atlas** directory as positional arguments. Defaults are shown below.

```bash
node scripts/skyway_stream/build.mjs "output/A380 Light" build/skyway/stream/Atlas
node scripts/skyway_stream/verify.mjs "output/A380 Light" build/skyway/stream/Atlas
```

On the Linux render host use `scripts/rt/run-local node scripts/skyway_stream/build.mjs build/for-m5` and the same prefix for verification. The scripts need the original viewer alongside the edition. Use a fresh destination when changing editions. Verification rejects stale files.

The packer uses the source viewer's camera selection code on all saved views, seats and beds to group mesh levels frequently used together. It preserves the meshopt bitstreams and vertex occlusion, changing only packet order and lossless compression. Unvisited parts are included too. Verification fingerprints both streams for every mesh level, checks animation numbers against the source, compares the JSON metadata (normalizing signed zero), and checks images and the other binary payloads. The printed SHA-256 covers both sets of filenames and bytes.

## Bundle

Import `adaptMain`, `adaptHTML` and `streamPlugin` from `viewer/skyway/stream/plugin.mjs`. Apply both synchronous adapters to the original strings before modifying them. Bundle the adapted main script with esbuild `stdin.resolveDir` pointing at the absolute viewer directory, `bundle:true`, `format:'iife'`, `platform:'browser'`, `write:false`, and `plugins:[streamPlugin()]`. The plugin builds its own worker, sets ATLAS_DECODER, and wraps the single JS output in an asynchronous catalogue loader. Use the resulting output file contents. The adapter leaves the HTML script/style placeholders and Cutaway map intact.

Copy the entire generated `Atlas/stream/` beside the original static directory trees. All paths are relative to the document. Panoramas use the verified identical JPEGs in `Panoramas/`. Navigation and downloads still depend on the original Gallery, 4K, Rest, Sightlines, Atlas/Outside and Atlas/Cutaway assets.

Serve `.bin` as ordinary binary bytes, e.g. application/octet-stream. Some contain deflate data, some have headers, and some contain two independent streams. Never mark them Content-Encoding: deflate. Serve images with standard image types. Use same-origin HTTP(S), persistent connections and HTTP/2 or HTTP/3 where available. Cache static files under a versioned release directory or revalidate via ETag. Deploy the catalogue and its data together, since filenames are stable across releases. Allow same-origin fetch, WebAssembly (meshoptimizer), image loading including blob URLs, and blob workers. Blocked workers fall back to local decode. Browsers without native DecompressionStream fall back to fflate.

## Runtime

Listen for `skyway:stream` on window before loading the bundle. Detail contains a phase, optional view ID, and an error message on bootstrap failure.

- `catalogue` starts metadata loading. `ready` means the main entry initialized.
- `preview` is the first interactive model draw with complete geometry and base lighting. It can be skipped for an already resident light field or a mode with no deferred layers.
- `complete` means the selected view has its full requested lighting. The normal texture and temporal AA callbacks continue. Check the aircraft canvas dataset for `stream`, `view`, `lighting`, and `samples` when comparing settled captures.
- `error` indicates bootstrap failure. Model failures keep the viewer's existing gallery fallback.

The decoder pool transfers ownership after worker startup and retires idle workers. The viewer drops CPU copies of immutable light textures after GPU upload. Set `window.LIGHT_TUNE = {retainCPU:true}` before the script for raw texture diagnostics. Other supported options include `workers:false` and `progressive:false`. Geometry stays readable for picking and section export. Existing mobile thresholds, resolution limits and lighting choices are unchanged.

### Switching the cabin lighting

[relight.js](relight.js) stages a new preset beside the current one. During a walk, the existing light and its visible surfaces continue to follow the camera, including a jump to another deck. At handoff the renderer takes a fresh visibility sample and replaces the light fields together. A superseding request cancels pending fetches and invalidates the previous handoff before an old sky can return.

The cabin keeps the same shader layout across presets. Unused lights have zero intensity. The reflection shader interpolates nearby captures at each surface and shares the parallax correction between the paint and clearcoat. Static lamp strips and cockpit shadow layers can stay in GPU memory across switches. The larger texture transfers are spread across frames. Apple WebKit receives complete texture levels since the first partial transfer can stall the camera.

In a `TEST=1` build, run `viewer/skyway/relight-test.mjs` to hold a lighting field while walking, switching decks and changing the preset again. Set `LATE=1` to interrupt a later handoff, including an exit to the exterior view. Run `viewer/skyway/pages-test.mjs` with `SEATED=1` to compare the scheduled GPU page uploads with the original contact maps.

## Local regression checks

The harness bundles the original UI and routes HTTPS requests to disk with Playwright. It starts no server. The first run records a baseline, the second compares canvas PNG hashes, view/seat/part counts and browser errors. Results go to `qa/skyway/stream/`. Gallery photos use dimensions and resolved URLs. Timings reflect local routing, not real internet bandwidth. WebKit phone mode uses a touch viewport on the workstation.

```bash
BASE=1 COLLECT=1 node viewer/skyway/stream/check.mjs 02-01 25-21 sit/71A bed/10A bed/10A/27-01 walk/1 pano/01-16 photo/02-01 seat/71A
COMPARE=1 COLLECT=1 node viewer/skyway/stream/check.mjs 02-01 25-21 sit/71A bed/10A bed/10A/27-01 walk/1 pano/01-16 photo/02-01 seat/71A
REPORT=driven DRIVE=1 BASE=1 node viewer/skyway/stream/check.mjs 48-01 43-01 44-01 50-01 motion/1 45-01 37-01 39-04 10-01
REPORT=driven DRIVE=1 COMPARE=1 node viewer/skyway/stream/check.mjs 48-01 43-01 44-01 50-01 motion/1 45-01 37-01 39-04 10-01
REPORT=interrupted CANCEL=1 RAPID=1 DELAY=25 node viewer/skyway/stream/check.mjs 10-01
```

Add `WEBKIT=1 MOBILE=1` to both halves of a comparison for the phone layout. `LOCAL=1` disables workers and native decompression. `COLLECT=1` adds Chrome DevTools heap statistics after garbage collection, excluding GPU allocations. Both engines report Three.js geometry and texture counts and the viewer's geometry byte tally.
