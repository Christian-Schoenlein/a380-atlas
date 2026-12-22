# A380 Flight development

[Hosting and controls](../../docs/Flight.md) · [Light edition](../../docs/Light.md) · [Source register](../../SOURCES.md)

Run the commands below from the repository root. The web edition ships as static files. It uses the geometry and lighting from the Light edition, a separate resolution budget for the airborne sequence and a progressive loader for the detailed inspector. Previous editions remain separate.

## Flight lighting

[Sky](skylight.js) loads four base panoramas when first opened or when following a sky link. The homepage and intro keep their original lighting. The [clock](flight/climate.js) drives the [sky shader](flight/solar.glsl), aircraft lighting, moving shadows, reflections and cabin lighting. [Storm cells](flight/lightning.js) choose a bearing at the start of each discharge. In Window the sightline also has to clear the pressure panes. The optional [cloud depth field](../../scripts/skyway/storm.cpp) places the two contacts inside the cloud volume. It shares a sampler with Cloud break. The optional [sound](flight/thunder.js) is synthesized in the browser.

Low sunlight passing between clouds colours the light shafts and the reflection on the aircraft. The [night sky](flight/solar.glsl) rotates two stereographic star charts with the flight clock. A separate strip carries the Milky Way. The [Moon](../../scripts/skyway/sky_stars.py) and the sky charts share one texture unit with the lightning map. The scene keeps a procedural sky if the optional chart cannot load. See [source credits](../../docs/Terrain.txt).

The [coast](flight/coast.glsl) combines a regional chart and an independent cloud layer with [instanced buildings](flight/skyline.js) over New York Harbor. The [waterfront](flight/river.js) projects those same buildings along the sun direction and below the waterline for shadows and reflections. [Ferries](flight/ferries.js) sample the same paths for the hull and the trailing wake. Their schedules are fictional. [New Jersey buildings](flight/boroughs.js) use 400 m cells to keep small roofs outside the camera out of the draw. The local aerial detail and street lights share a texture slot at opposite ends of twilight. [Traffic](flight/traffic.js) follows 222 mapped roads, with another 853 access ramps in the [pavement mesh](flight/carriageway.glsl). [Alpenglow](flight/alps.js) uses a separate elevation mesh, satellite cover and a higher-resolution aerial layer under [Chamonix buildings](flight/alps-chalets.js). At dusk, [valley lights](flight/arve.js) follow surveyed streets and the same ground mesh as the houses. The viewer loads only the layers it needs. It presents them together on arrival, with a panoramic fallback when maps are unavailable or slow. See [terrain sources and credits](../../docs/Terrain.txt).

At close range the [upper wing cover](flight/upper-cover.glsl) resolves the ten caps and the seams of the airborne wing. The latch shapes, staggered fasteners and surface wear are illustrative. No separate texture is required. In Window, a [two-mode bend](flight/gust.glsl) adds motion to the already flexed wing. Each engine follows a rigid tangent. The wingtip lamps follow the skin under the same playback clock. This is a visual approximation of gust response. Reduced Motion disables the bend and the passenger-view flashes.

The two Window panes reflect a small light field from the [four cabin interiors](flight/acrylic-capture.mjs). Only a passenger window requests the image. To regenerate it, run `FOLDER=build/flight7 SIZE=448x448 OUT=acrylic node viewer/skyway/flight/acrylic-capture.mjs` against a local test build and copy `qa/skyway/acrylic/cabin-glass.webp` into `viewer/skyway/flight/terrain/`. The seat lighting is a representative sample for each class.

The [public installer](../../README.md#run-the-web-viewer) restores the released panoramas. The remaining terrain assets are in [flight/terrain](flight/terrain). To regenerate the panoramas under `build/flight7/air/`, use a C++17 compiler and Python with NumPy, Pillow and OpenCV.

```sh
python3 scripts/skyway/daylight.py
python3 scripts/skyway/night.py
python3 scripts/skyway/storm.py
```

Rebuilding terrain is optional. Run the following in a Python 3.11+ virtual environment with curl and a C++17 compiler installed. These scripts cache source data under `build/` and overwrite the derived files in `flight/terrain/`. Checksums guard the raster and road archives. The two building services update in place, so a new survey may change the building count. If one fails, inspect the upstream change before updating its digest.

```sh
python3 -m pip install numpy pillow opencv-python-headless rasterio pyproj 'pyshp>=3' 'shapely>=2.1' 'OpenEXR>=3.3'
python3 scripts/sky_terrain.py
python3 scripts/sky_alpine.py
python3 scripts/sky_valley.py
python3 scripts/skyway/sky_chalets.py
python3 scripts/skyway/arve.py
python3 scripts/skyway/coast.py
python3 scripts/skyway/coast_quays.py
python3 scripts/skyway/coast_traffic.py
python3 scripts/skyway/coast_streets.py
python3 scripts/skyway/coast_yards.py
python3 scripts/skyway/sky_stars.py
python3 scripts/skyway/storm.py --cells
```

After installing the web viewer, test the terrain against a diagnostic build. Rebuild without `TEST` for the public site.

```sh
export FOLDER=build/flight7
FLIGHT7_ASSETS=1 TEST=1 node viewer/skyway/build.mjs
node viewer/skyway/flight/upper-cover-test.mjs
node viewer/skyway/flight/gust-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/gust-test.mjs
node viewer/skyway/flight/acrylic-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/acrylic-test.mjs
node viewer/skyway/flight/alpine-survey-test.mjs
node viewer/skyway/flight/terrain-alpha-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/terrain-alpha-test.mjs
node viewer/skyway/flight/celestial-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/celestial-test.mjs
node viewer/skyway/flight/storm-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/storm-test.mjs
node viewer/skyway/flight/arrival-test.mjs
FOLDER=build/skyway node viewer/skyway/details/cabin-test.mjs
FOLDER=build/skyway node viewer/skyway/flight/intro-detail-test.mjs
FOLDER=build/skyway WEBKIT=1 MOBILE=1 SIZE=390x844 DPR=2 node viewer/skyway/flight/intro-detail-test.mjs
node viewer/skyway/flight/course-test.mjs
node viewer/skyway/flight/terrain-test.mjs
node viewer/skyway/flight/alps-test.mjs
node viewer/skyway/flight/traffic-test.mjs
node viewer/skyway/flight/streets-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/streets-test.mjs
node viewer/skyway/flight/harbour-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/harbour-test.mjs
node viewer/skyway/cockpit/airfield-test.mjs
node viewer/skyway/inspector/landing/contact-test.mjs
node viewer/skyway/inspector/aft-stair-test.mjs
node viewer/skyway/inspector/cabin-detail-test.mjs
node viewer/mirror-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/inspector/cabin-detail-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/mirror-test.mjs
node viewer/skyway/inspector/carafes-test.mjs
node viewer/skyway/inspector/freight-test.mjs
node viewer/skyway/flight/landscape-test.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 node viewer/skyway/flight/landscape-test.mjs
FLIGHT7_ASSETS=1 node viewer/skyway/build.mjs
node viewer/skyway/inflight/settings-test.mjs
node viewer/skyway/inspector/entry-release.mjs
node viewer/skyway/inspector/freight-release.mjs
WEBKIT=1 MOBILE=1 SIZE=430x716 DPR=3 GERMAN=1 node viewer/skyway/inspector/freight-release.mjs
node viewer/skyway/flight/sky-test.mjs
WEBKIT=1 MOBILE=1 DPR=2 GERMAN=1 node viewer/skyway/flight/sky-test.mjs
```

## Virtual boarding passes

[The seat picker](passes/picker.js) uses the occupied columns compiled from `Atlas/stream/catalogue.bin` by [roster.mjs](passes/roster.mjs). Opening the editor alone does not load the 3D catalogue. [The link codec](passes/link.js) carries the seat, a UTF-8 name encoded as base64url and the design in the URL fragment. Treat it as readable by anyone who receives it. The viewer replaces it with a normal seated view before opening the model. The QR encoder runs locally.

Run these checks against a built copy. The browser tests intercept the share sheet and clipboard.

```bash
FOLDER=build/flight7 node viewer/skyway/passes/links-test.mjs
FOLDER=build/flight7 node viewer/skyway/passes/test.mjs
FOLDER=build/flight7 WEBKIT=1 MOBILE=1 LANGUAGE=de node viewer/skyway/passes/test.mjs
```

## Film and article

The [public installer](../../README.md#run-the-web-viewer) restores the media under `build/flight7/story/`. The [article](story/index.html) and its [viewer integration](story/trailer.js) share the same two film files and WebVTT tracks. The article imports Three.js and the section packet only near the interactive figure. To regenerate that packet from the 267 installed sections with NumPy, run `python3 scripts/skyway/story.py`.

After a build, run the browser checks with the Playwright browsers installed.

```sh
FOLDER=build/flight7 node viewer/skyway/story/test.mjs
FOLDER=build/flight7 MOBILE=1 WEBKIT=1 node viewer/skyway/story/test.mjs
FOLDER=build/flight7 node viewer/skyway/cinema/test.mjs
```

## Make another release

Use Node 26 and the dependencies pinned in `viewer/bun.lock`. Run `bun install --frozen-lockfile` in `viewer` if needed. The content build also needs the local Light deliverable in `output/A380 Light` and the generated asset cache in `build/skyway`. The multi-gigabyte inputs are outside Git. Keep these alongside the repository. If you only need to host the existing version, use the ZIP directly.

```sh
cp -R build/flight7/story/. build/skyway/story/
cp build/flight7/covers/cockpit.webp build/skyway/covers/
cp build/flight7/air/flight-deck-fcd7263482.flac build/skyway/air/
cp build/flight7/air/{sky,clouds,midnight,storm}.webp build/skyway/air/
node viewer/skyway/package.mjs build/flight-next
.venv/bin/python scripts/skyway/export.py build/flight-next --media --zip build/flight-next.zip
```

Choose fresh output names on each run. Packaging copies the approved assets, uses independent files, verifies required content, compiles the browser code without test hooks, checks for private build paths and writes a sorted SHA-256 manifest beside the site. The Python step verifies the complete tree, decodes the stills for comparison, then checks every ZIP entry against the manifest. Omit `--media` for the transport-only check with stock Python. The archive opens directly at `index.html`.

For code changes, `TEST=1 node viewer/skyway/build.mjs` rebuilds the working copy from the cache. That copy includes working links and test hooks. Only deploy the result of `package.mjs`. The release manifest and verification logs belong outside the site.

## Where the content comes from

- [assets.mjs](assets.mjs) lists each directory and file brought over from the Light edition. The compressor in [press.mjs](press.mjs) rewrites the picture links in both viewer catalogues. [prints.py](../../scripts/skyway/prints.py) and [dense.py](../../scripts/skyway/dense.py) prepare the verified print and binary replacements under `press/`.
- [launch.js](flight/launch.js) maps the 40-second Explore edit onto the original camera path. [section.js](flight/section.js) uses the article’s compressed geometry to move through the plane to 71A. [score.js](flight/score.js) loads **Rotation** on the first tap. [phrases.js](flight/phrases.js) follows the Web Audio clock. If geometry runs late, it extends a shot and crossfades at a musical cue, keeping the score at 128 BPM. Slow connections can start with `story/rotation-opening.m4a` while the full mix downloads. Both recordings are listed in the [asset manifest](../../docs/Flight7.sha256). Browsers without Web Audio use the full mix in the HTML player. No video loads for Explore. The closing shot becomes the live orbit camera. Only the standalone 45-second film has a title card.
- [flight/director.js](flight/director.js) choreographs the original 52.19-second sequence used in the seatback film. [separation.js](flight/separation.js) releases each assembly with a short impulse and a single settle. The engines ride with their pylons until their own release. The manual control keeps its original travel. The approach matches the position and velocity of the engine orbit so the camera stays in motion at the join. [passage.js](flight/passage.js) arcs around the spinning fan and exposed core, then banks around the nose into the cockpit as the airframe closes. [itinerary.js](flight/itinerary.js) maps playback to the original camera path and sets cut and buffer times for the nine close-ups. The camera accelerates into the cockpit. [dissolve.js](flight/dissolve.js) uses the movement of the lens to blur just the fast passes and keeps inspection frames sharp. [player.js](flight/player.js) and [pacing.js](flight/pacing.js) adjust camera speed to the connection while retaining the sky and rotor clocks. [aircraft.py](../../scripts/skyway/aircraft.py) makes the compact aircraft, [air-worker.js](flight/air-worker.js) expands each mesh and the flight shaders draw illumination, markings, glass, vapour and the moving section. The [close-ups](details/README.md) and [cabin decks](../../scripts/skyway_decks/bake.sh) are separate 3D assets.
- [navigation.js](navigation.js) manages hash routes, the menu and history. [app.js](app.js) disposes inactive panels and coordinates the flight, inspection, drawing and media views. A focused model page lives in a same-origin frame. Its [bridge](inspector/bridge.js) sends navigation and caption changes back to the parent. [inspector/build.mjs](inspector/build.mjs) adapts the offline viewer source during bundling.
- [Model streaming](stream/README.md) and [lighting transfer](transfer/README.md) describe the source buffers and tests. The release uses both `compact/Atlas/stream` and `transfer/Atlas/transfer`. The `dawn` data covers visibility, illumination and the assets needed in motion. [studies.py](../../scripts/skyway/studies.py) produces the silhouette previews under `line`. These take the camera's place only during detailed view loading.
- [Cutaway](../../scripts/skyway_plate.py), [section data](../../scripts/skyway_sections.py) and [cinema](../../scripts/skyway_cinema/build.py) extract the remaining material. The [gallery](cinema/index.js) is also reachable if the browser cannot create a WebGL 2 context. The hero itself is WebGL, including the moving aircraft.
- The [seat ID pass](../../scripts/skyway/seat_pass.py) and [contour converter](../../scripts/skyway/seat_paths.py) make the selection shapes for the shaded section views. Keep them separate from the exact slice geometry used by measurement and export.
- [Passenger screens](inflight/References.md) use the actual monitor geometry for taps, keep cabin audio and video in a single media element, and redraw the selected view on the original glass when closed. [Catalogue](inflight/catalogue.js) draws the selected list on each seat monitor. Only screens in use retain a still, with a limit of ten live textures. The seat menu also works via Tools when the passenger is looking away. The compact [camera feeds](inflight/feeds/README.md) render from live geometry. The separate flight short in the media library comes from a clean capture of Explore.

## Compare opening animations

Open `takes.html` to see the original separation and ten takes from the active model. The two comparison panes share a renderer, camera clock and aircraft. They draw into separate regions of the canvas. Drag on the picture or use the timeline to stop at the same instant in each take. Select a pane before replacing its take. Use 1 through 9 and 0 for takes 1 through 10, C for Compare, R to replay and Space to play or pause.

- Flight 7 defaults to **10 · Zero G** in the live tour, picker and film captures. **Use** saves a preference in `a380.opening` on this origin. Original is stored as `0`. Choosing **Use 10** clears the override. A shared `?take=0#tour` plays Original on that page only. The player reads the choice once when starting a tour.
- Send `takes.html?take=3&with=4&focus=1` to compare Butterfly with Engine drop and select the second pane. `mode=film` forces the 60 fps H.264 fallback. These files are loaded only when the live picker cannot run or film mode was explicitly requested.
- [choices.js](flight/choices.js) keeps the stable IDs and 4.2 second viewing interval. [variations.js](flight/variations.js) moves each part around a local pivot and applies the parent joints to it. All variants meet at the same position and orientation for the engine close-up. The free assembly slider continues to use its original linear path.

Run the following from the repository root with a populated asset cache. The test site must contain the updated compact decks. Use new destinations when recapturing. Keep the 11 verified MP4s together in `build/skyway/takes/` for the release, without debug files.

```sh
(
export FOLDER=build/flight-test
TEST=1 node viewer/skyway/build.mjs
node viewer/skyway/takes/paths.mjs
OUT=takes-tour node viewer/skyway/takes/tour.mjs
OUT=takes-desk SIZE=1350x840 node viewer/skyway/takes/check.mjs
OUT=takes-mobile WEBKIT=1 MOBILE=1 SIZE=390x844 DPR=2 node viewer/skyway/takes/check.mjs
OUT=takes-recovery SIZE=1350x840 node viewer/skyway/takes/recovery.mjs
OUT=takes-repeat WEBKIT=1 MOBILE=1 SIZE=390x844 DPR=2 node viewer/skyway/takes/repeat.mjs
OUT=takes-storage NO_STORAGE=1 QUICK=1 SIZE=320x568 MOBILE=1 node viewer/skyway/takes/check.mjs
RUSHES=1 node viewer/skyway/build.mjs
DEST=build/takes-new OUT=takes-record SIZE=1920x1080 node viewer/skyway/takes/record.mjs
)
```

For a packaged release, point `FOLDER` at that release and run `takes/check.mjs` with `RELEASE=1`. Repeat with `MODE=film` to test seeking and comparisons in the fallback.

## Rebuild the entrance

The [landing correction](inspector/landing/README.md) keeps the cockpit threshold and upper stair in place. Flight 6 recesses the magazine cabinet and widens both upper turns. The live model, compact decks, stills, panoramas and the cabin walk share the same dimensions. The measurements describe the reconstruction. [landing.py](../../scripts/skyway/landing.py) applies the changes in Blender memory and leaves the master untouched.

Keep the earlier lower landing assets in `build/skyway/landing/`, including the walk reels and `site/` tree. Use a fresh `build/skyway/landing-6/` directory on the render machine. Provide the original Atlas master and original `build/walk_path.json`. Partial rendering jobs can resume.

```sh
PANO=Saloon,Stairs,Welcome SAMPLES=56 OUT=build/skyway/landing-6/spheres scripts/blender 'output/A380 Atlas/A380.blend' -P scripts/skyway/landing.py
WIDTH=1920 SHOTS=41/2,01/17,01/19,01/20,03/2,03/3,03/5,04/2,04/3,04/4,05/1,05/2,05/7,27/12,27/14,27/25,41/4,41/6,41/7 scripts/blender 'output/A380 Atlas/A380.blend' -P scripts/skyway/landing.py
WIDTH=3840 SHOTS=01/21,03/1,03/4,04/1,05/3,41/1,41/3 scripts/blender 'output/A380 Atlas/A380.blend' -P scripts/skyway/landing.py
FRAMES=1-288 OUT=build/skyway/landing-6/walk scripts/blender 'output/A380 Atlas/A380.blend' -P scripts/skyway/landing.py
```

Bring back the spheres, raw stills and walk frames to the same directories. The media step verifies all 2,301 timestamps and reuses the compressed pictures after frame 288. Draw the loading previews with the test build. Set `FOLDER` to an isolated, complete test site if you are working outside the main cache.

```sh
.venv/bin/python -B scripts/skyway/landing_media.py panorama gallery walk
.venv/bin/python -B scripts/skyway/entertainment.py --walk
.venv/bin/python -B scripts/skyway_decks/build.py --landing
TEST=1 node viewer/skyway/build.mjs
OUT=upper-lines DEST=build/skyway/landing-6/lines LIST=01-17,01-19,01-20,01-21,03-01,03-02,03-03,03-04,03-05,04-01,04-02,04-03,04-04,05-01,05-02,05-03,05-07,27-12,27-14,27-25,41-01,41-02,41-03,41-04,41-06,41-07 node viewer/skyway/bake-lines.mjs
OUT=upper-eye DEST=build/skyway/landing-6/lines EYES=1 LIST=walk-0 node viewer/skyway/bake-lines.mjs
.venv/bin/python -B scripts/skyway/studies.py --base build/skyway/landing-6/lines --output build/skyway/landing-6/site/line --jobs 3
.venv/bin/python -B scripts/skyway/studies.py --base build/skyway/landing-6/lines --output build/skyway/landing-6/site/line/through --boarding --jobs 1
```

The packager applies `build/skyway/landing/site` first and `build/skyway/landing-6/site` second. This preserves the lower doorway views, uses the revised 26 photographs and replaces the three compact deck assets. The development cache still links to the original Light media. Use a packaged release for comparisons.

The deck step reads the compact meshes in `build/pocket` and finds their original vertices in the GLB. To compute lighting separately, run the deck step with `--landing --geometry-only`, copy `qa/skyway/landing-6/decks/rays.in` to the render host and run `bash scripts/skyway_decks/bake.sh qa/skyway/landing-6/decks` there. Bring the resulting `probes.raw` back to that directory, verify both transfers by checksum and repeat the deck step with `--landing --import-probes`.

## Rebuild the cabin walk

The web edition keeps detailed seat and cabinet meshes throughout a walk. A spherical visibility pass omits hidden groups of 32 triangles. It leaves the original geometry intact for picking. The forward entrance uses a fitted return between the cockpit floor and the main-deck lining. The dimensions come from the fuselage section. This detail belongs to the web edition.

The two surveys have distinct jobs. The guided tour downloads a compact set of meshes. For free movement the renderer loads normal geometry, then applies an optional table of visible surfaces in 1 m by 90 cm cells on each deck. Unmeasured eyes, open washrooms and missing tables retain the full draws. Rebuild both surveys if the layout, mesh order, seat assignment or walk route changes.

On the Vulkan render host use the same Web catalogue and compressed geometry as the site. [freewalk.py](../../scripts/skyway/freewalk.py) needs the project Vulkan headers, glslangValidator and a device with ray queries. The sample and complete passes write to `build/skyway/tmp/freewalk`. Keep `freewalk.bin` from the complete pass for the site's `build/skyway/dawn` directory. A sample covers only a few cells.

```sh
scripts/rt/run-local python -u scripts/skyway/freewalk.py --geometry --test --side 512 --passes 3
scripts/rt/run-local python -u scripts/skyway/freewalk.py --side 1536 --passes 24 --duty .42
```

In the browser build workspace start with a populated asset cache. Use a fresh directory for the candidate tour. The roster and raster surveys use the same device, poses and source mesh numbers as the renderer. The four protected levels retain thin trim and window details identified in the full-draw comparisons.

```sh
TEST=1 node viewer/skyway/build.mjs
OUT=walk-selections STRIDE=8 SIZE=1280x812 node viewer/skyway/walk-roster.mjs
OUT=walk-all-around SPHERE=1 WIDTH=760 HEIGHT=760 FRAME=32 MARGIN=3 STEP=5 TRI=32 SIZE=1280x812 node viewer/skyway/bake-walk.mjs
OUT=walk-forward WIDTH=1280 HEIGHT=1520 FRAME=30 MARGIN=2 STEP=3 TRI=32 SIZE=1280x812 node viewer/skyway/bake-walk.mjs
node viewer/skyway/walk-index.mjs qa/skyway/walk-selections/walk.json
.venv/bin/python -B scripts/skyway/corridor.py --usage qa/skyway/walk-selections/walk.json --survey qa/skyway/walk-all-around/walk.bin --survey qa/skyway/walk-forward/walk.bin --dest build/skyway/tmp/walk-candidate --jobs 4 --guard 3 --protect '1305h 28h 253h 39l'
```

Keep the previous `dawn/corridor` outside `dawn` while checking the new directory in its place. [floor-test.mjs](floor-test.mjs) compares the same live camera before and after each refresh, then compares it to a full draw without visibility filtering. Change the side, direction and lighting as needed. Set `NOFLOOR=missing` or `NOFLOOR=corrupt` to test the fallback. The entry tests cover keyboard, saved room links, touch and low-data mode.

```sh
OUT=check-main SIZE=1280x812 ANGLES=3 VERIFY=2500 node viewer/skyway/floor-test.mjs
OUT=check-upper SIZE=1280x812 ANGLES=3 UP=1 END=11.2 VERIFY=2500 node viewer/skyway/floor-test.mjs
OUT=check-night SIZE=1280x812 ANGLES=3 SKY=27-01 VERIFY=2500 node viewer/skyway/floor-test.mjs
OUT=check-tour SIZE=900x584 ANGLES=3 STEP=10 node viewer/skyway/corridor-test.mjs
OUT=check-exit CHECK=1 INPUT=keyboard node viewer/skyway/corridor-exit.mjs
OUT=check-rooms node viewer/skyway/inspector/first-step-test.mjs
OUT=check-saver STALL=240 SAVER=1 VIEWS=01-25,01-35 node viewer/skyway/inspector/first-step-test.mjs
OUT=check-reflections SIZE=1912x1148 node viewer/skyway/gloss-continuity-test.mjs
OUT=check-relight SIZE=1350x840 node viewer/skyway/relight-test.mjs
OUT=check-relight-late LATE=1 SIZE=1200x720 node viewer/skyway/relight-test.mjs
OUT=check-relight-pages SEATED=1 SIZE=1200x720 node viewer/skyway/pages-test.mjs
OUT=check-relight-touch SIZE=390x844 MOBILE=1 WEBKIT=1 DPR=2 node viewer/skyway/relight-test.mjs
OUT=check-touch SIZE=390x844 WEBKIT=1 MOBILE=1 DPR=2 VIEWS=01-25,01-35 node viewer/skyway/inspector/first-step-test.mjs
```

## Rebuild passenger media

The generated music, short films and posters live under `build/skyway/entertainment`. With a populated asset cache, run these steps only to regenerate the collection. Use a fresh capture directory or move the existing clean capture first. The rendering and encoding scripts require FFmpeg, the project Python environment and a working GPU browser.

```sh
capture_dir=build/skyway-capture
mkdir "$capture_dir"
ln -s "$PWD/build/skyway/Atlas" "$capture_dir/Atlas"
cp -R build/skyway/air build/skyway/details build/skyway/decks "$capture_dir/"
cp build/skyway/landing-6/site/decks/* "$capture_dir/decks/"
FOLDER="$capture_dir" TEST=1 node viewer/skyway/build.mjs
FOLDER="$capture_dir" CLEAN=1 SIZE=1600x900 PRE=0 POST=0 FPS=30 WIDTH=1280 CRF=15 OUT=review-7/seat-movie node viewer/skyway/capture.mjs
.venv/bin/python -B viewer/skyway/inflight/music/render.py
.venv/bin/python -B viewer/skyway/inflight/music/audit.py
.venv/bin/python -B scripts/skyway/entertainment.py
node viewer/skyway/inflight/posters.mjs
```

When only the opening flight has changed, make the clean capture, then use `.venv/bin/python -B scripts/skyway/entertainment.py --flight` to replace the film on the cabin displays. The website itself runs the sequence in WebGL.

## Verify the result

The local tests use Playwright request interception. No listener or hosted page is required. Install Playwright's matching Chromium and WebKit builds. The output directories below are relative to `qa/skyway`.

```sh
FOLDER=build/flight-next node viewer/skyway/flight/timing-test.mjs
FOLDER=build/flight-next node viewer/skyway/flight/launch-test.mjs
FOLDER=build/flight-next node viewer/skyway/flight/airframe-test.mjs
FOLDER=build/flight-next node viewer/skyway/flight/wake-test.mjs
FOLDER=build/flight-next WEBKIT=1 MOBILE=1 node viewer/skyway/flight/wake-test.mjs
FOLDER=build/flight-next node viewer/skyway/flight/airframe-tour-test.mjs
FOLDER=build/flight-next WEBKIT=1 MOBILE=1 node viewer/skyway/flight/airframe-test.mjs
FOLDER=build/flight-next WEBKIT=1 MOBILE=1 node viewer/skyway/flight/airframe-tour-test.mjs
node viewer/skyway/flight/pacing-test.mjs
FOLDER=build/flight-next OUT=resize node viewer/skyway/flight/resize-test.mjs
FOLDER=build/flight-next OUT=phone-resize WEBKIT=1 MOBILE=1 node viewer/skyway/flight/resize-test.mjs
FOLDER=build/flight-next OUT=explore node viewer/skyway/flight/explore-test.mjs
FOLDER=build/flight-next OUT=phone-explore WEBKIT=1 MOBILE=1 node viewer/skyway/flight/explore-test.mjs
FOLDER=build/flight-next OUT=score node viewer/skyway/flight/score-test.mjs
FOLDER=build/flight-next OUT=phone-score WEBKIT=1 MOBILE=1 node viewer/skyway/flight/score-test.mjs
FOLDER=build/flight-next OUT=native-score NATIVE=1 node viewer/skyway/flight/explore-test.mjs
FOLDER=build/flight-next OUT=behind-the-build node viewer/skyway/story/test.mjs
FOLDER=build/flight-next OUT=desktop-links node viewer/skyway/published.mjs
FOLDER=build/flight-next OUT=phone-links WEBKIT=1 MOBILE=1 SIZE=390x844 node viewer/skyway/published.mjs
FOLDER=build/flight-next OUT=recovery node viewer/skyway/resilience.mjs
FOLDER=build/flight-next OUT=no-js NOSCRIPT=1 node viewer/skyway/resilience.mjs
FOLDER=build/flight-next OUT=seatback RELEASE=1 ALL=1 SIZE=1440x880 node viewer/skyway/inflight/test.mjs
FOLDER=build/flight-next OUT=seat-menus RELEASE=1 SIZE=1536x944 node viewer/skyway/inflight/catalogue-test.mjs
FOLDER=build/flight-next OUT=walk-entry node viewer/skyway/inspector/entry-release.mjs
FOLDER=build/flight-next OUT=directory node viewer/skyway/directory-test.mjs
```

In the debug build only, `FULL=1 OUT=glass node viewer/skyway/inflight/occlusion-test.mjs` visits 509 upright seats and 86 beds. It checks access through Tools and compares targets against the full geometry at visible displays. Without `FULL` the test checks a smaller set of seats, oblique clicks and independent screens. The full run also assigns a different still to every seat, visits a distant cabin and checks the first display again. Run that check by itself with `LIST=sit/10A/25-01 CAPACITY=1`.

For the deployed checks set `REMOTE` to the directory URL ending in a slash. The journey uses public controls and waits for each rendered view. Set `ONLY=landing` to visit Library → Panoramas → Main door, enter the cabin walk, return to the panorama, then open the forward stairs. The extra history test checks Back, Forward, replay and reduced motion. The performance test measures browser frame callbacks, the playhead time through the bank, initial load and any buffering. The pacing test replays measured request schedules at 30, 60 and 120 Hz. Use an otherwise idle machine for timing runs.

```sh
export REMOTE=https://example.org/flight/
python3 scripts/skyway/delivery.py build/flight-next "$REMOTE"
OUT=desktop RELEASE=1 RECORD=1 REALTIME=1 node viewer/skyway/journey.mjs
OUT=phone RELEASE=1 RECORD=1 MOBILE=1 WEBKIT=1 SIZE=390x844 node viewer/skyway/journey.mjs
OUT=history ONLY=history node viewer/skyway/resilience.mjs
OUT=slow MOBILE=1 SIZE=440x796 DPR=3 CPU=4 RATE=5 RTT=100 THINK=480 node viewer/skyway/performance.mjs
```

The last command applies Chromium's 4× CPU throttle, 5 Mbps download and 100 ms latency. It does not emulate a phone GPU. [device-meter.mjs](device-meter.mjs) can prepare a temporary timing page in a separate QA copy for Safari. [capture.mjs](capture.mjs) steps through the live scene at a fixed frame interval to generate review films. Use the timing data to assess speed, since the capture step can take longer than playback.

The deck reveal and the later separation have separate frame timings. On an idle 60 Hz display, set `REVEAL_MS=34` to fail a run if any frame interval during the cutaway exceeds 34 ms. Run once through Explore and again with `ENTER=tour` for direct links. Use a fresh browser for each run. To reproduce a cold 6 Mbps connection in WebKit, limit the network outside the browser.
