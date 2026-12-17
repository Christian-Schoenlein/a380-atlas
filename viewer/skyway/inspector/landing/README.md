# Forward landing

This is a non-destructive refit for the web edition. All distances are in metres, with positive X aft and positive Z up. The tread clearance is 1.232 m and the handrail clearance is 1.129 m.

The upper stair opens into the gap between the First washrooms and the literature rack. The recessed rack leaves a minimum 0.667 m turn at each end of the magazine rail, measured at 0.718 m above the floor on the detailed model. The previous width was 0.358 m. These are measurements of the reconstruction. Lufthansa’s [cabin photography](https://www.lufthansa.com/cr/en/100-years/cabin-design) and [509-seat plan](https://www.lufthansa.com/content/dam/lh/documents/discover-lufthansa/lufthansa-fleet/388/202603_A380_8-78-52-371.pdf) establish the arrangement without specifying joinery dimensions.

- `blender.py` and `geometry.js` remap the same five source meshes. The upper treads, cockpit threshold, washrooms and First seats stay fixed. For Blender renders, call `apply()` on a freshly opened master scene before discarding objects. The new side panels use `surround.json`.
- `cabinet.json` holds the four original X breakpoints and the setbacks for the magazine rail and crest. Keep the rear face fixed under the First Class plaque. The end taper starts beyond the six printed covers. Both the day and night rack lights follow the rail.
- `route.py` and `path.js` adjust the original five-field camera poses. In Python, call `pose(position, frame)` with a zero-based source frame. Frame 256 onward and the entire rear staircase are unchanged. Keep the original walk JSON as the input.
- `footing.py` rebuilds the two-centimetre walking mask and minimap overrides against the GLB and the conservative cabinet envelopes.
- `lighting.mjs` looks up the original local irradiance in the new surface coordinates. The original source and baked scenes stay untouched.
- `coverage.js` adds triangle groups exposed by the new stair cheeks and recessed rack. The additional First Class eyes compare identical rays through the original and refitted landing. Unmeasured cells still use full geometry. Scope is limited to the detailed model and walkthrough.
- `survey.mjs` samples both window banks at the upper turn. The two sets of survey results for each affected floor cell are intentional. The offline merge in `survey.py` combines them by cell and primitive.

## Rebuilding the overrides

Ordinary builds already include the JSON data. Re-run these commands from the repository root after changing the geometry or repacking the original GLB. Set `FOLDER` to an isolated copy of the complete static site containing the matching `dawn` and `Atlas/stream` assets. The survey uses the project's local Playwright fixture.

```bash
export FOLDER=build/f6-stair OUT=review-6/landing/rebuild SIZE=672x418
landing=viewer/skyway/inspector/landing
.venv/bin/python -B "$landing/footing.py"
TEST=1 node viewer/skyway/build.mjs
node "$landing/survey.mjs"
HD=1 node "$landing/survey.mjs"
FLOOR=1 node "$landing/survey.mjs"
FLOOR=1 HD=1 node "$landing/survey.mjs"
.venv/bin/python -B "$landing/survey.py"
TEST=1 node viewer/skyway/build.mjs
OUT=review-6/landing/lower SIZE=1240x762 node "$landing/walk-test.mjs"
OUT=review-6/landing/upper SIZE=1240x762 node "$landing/upper-test.mjs"
OUT=review-6/landing/upper-touch MOBILE=1 WEBKIT=1 SIZE=390x844 DPR=2 node "$landing/upper-test.mjs"
OUT=review-6/landing/doorway VIEWS=01-25,01-26,01-19,01-18 SIZE=1240x762 node "$landing/../first-step-test.mjs"
OUT=review-6/landing/doorway-touch VIEWS=01-25,01-26,01-19,01-18 MOBILE=1 WEBKIT=1 SIZE=390x844 DPR=2 node "$landing/../first-step-test.mjs"
```

All four surveys must use the same build. Set `DEST` for `survey.py` to compare regenerated outputs in a separate directory. It only reads the network packets and never writes to the original survey cache. The reserved part number 127 lets the moved pieces occlude other surfaces in the survey while keeping their own geometry fully visible in the viewer.
