# Skyway close-ups

The 40-second Explore intro moves around engine 2, enters the flight deck
and cuts to a section through the aircraft. From there it visits Economy,
the upper galley, the forward freight hold and crew rest, then the First
Class washroom and seat 1A. A view over the port wing leads back outside.
The longer seatback film uses a different shot order.

The cockpit uses the interactive instruments to draw one simulated
moment at 33,000 feet. That sheet loads during Explore. If the drawing
module is late or unavailable, the original panel artwork takes its place.
The cabin decoder shares its fabric and roses with the inspector. Both
window panes use the upper-deck cabin reflection when available. The wing
and its lights follow the playhead, including after a backward seek.

The engine is mounted in aircraft coordinates using the number two engine
axis. The moving section plane cuts only the presentation shells. The
three shafts retain the study's slow display rates. All interiors keep a
small margin around the camera path for
parallax and different screen shapes. They are intended for these paths
and the optional pointer offsets only.

The flight deck also includes the approach through the port side. The
pressure liner, window frames and wipers travel with the port shell. Run
`node viewer/skyway/details/clearance.mjs` to sample distances to the
decoded surfaces at 300 Hz. Run the separate `passage-test.mjs` against a
RUSHES build to render every frame, compare the handoffs and seek out of order.

## Rebuilding from the Light edition

Run from the root with the existing viewer dependencies, Node 26 and
Python environment. The first step opens a local fixture of the original
viewer on Metal. It samples the flight lighting on the actual mesh vertices
and records original UV artwork separately. The second runs the isolated
contact solver against those same meshes on the prepared RTX machine.
If you have the samples in qa/skyway/details already, only the last step
is needed for repacking or refreshing the worker.

```bash
mkdir -p qa/skyway/details build/skyway/details
node viewer/skyway/details/bake.mjs 25-17 25-15 37-01 01-61 01-59
bash scripts/skyway_details/contact.sh cabin cockpit engine cargo crew
node viewer/skyway/details/pack.mjs engine cabin cockpit cargo crew
```

For just the two lower-deck shots use 01-61 and 01-59 in the first
command and cargo and crew in the next two. SKIP_DECODER=1 on the pack command
keeps an existing decoder. The solver uses 256 samples per vertex by default. To check a new machine first, use DETAIL_SAMPLES=4
on the contact command, then rerun at full quality before packing.
The lower-deck packer also reads the original assets/holds/placards atlas
and crops the individual labels at source resolution. The dark cavity
outside each compartment closes small gaps at seams behind the liners.

The Economy aisle, galley and washroom use separate visibility and lighting
passes. The [service notes](service/README.md) cover the mirror and shared
mesh format. The [passenger window](../flight/window.js) uses the airborne
wing and a procedural lining, with no second aircraft download.

```bash
node viewer/skyway/details/aisle/bake.mjs
DETAIL_SAMPLES=4 bash scripts/skyway_details/aisle/contact.sh
DETAIL_SAMPLES=512 bash scripts/skyway_details/aisle/contact.sh
node viewer/skyway/details/aisle/pack.mjs
node viewer/skyway/details/aisle/clearance.mjs
COVERAGE=112 PERF=1 node viewer/skyway/details/aisle/test.mjs
node viewer/skyway/details/service/bake.mjs galley washroom
DETAIL_SAMPLES=4 bash scripts/skyway_details/service/contact.sh galley
DETAIL_SAMPLES=256 bash scripts/skyway_details/service/contact.sh galley washroom
node viewer/skyway/details/service/pack.mjs galley washroom
```

All runtime data for these close-ups lives in build/skyway/details. Serve the whole directory
same origin with the film. The worker expects decoder.js with a JavaScript
MIME type and each .mesh as an opaque binary file. The deflate stream
belongs to the file, so leave the HTTP content encoding unset for those
bytes. WebGL decodes coordinates in the vertex shader.

## Testing

The QA runner uses local Playwright routing. SKY requires the primary
flight build's environment under build/skyway/air. PERF forces a single
pixel readback per draw to include GPU completion and reports the median
and 95th percentile at the last size in the list. The harness also tests
cancellation and reusing a camera with a previous view offset. COVERAGE=1
checks both lower-deck paths without the sky behind them. Each path gets
41 samples with pointer motion at each of five aspect ratios. An uncovered
pixel fails the run.

```bash
SKY=1 PERF=1 SIZES='390x844 1584x720 1920x1080' TIMES='0 .3 .5 .7 1' node viewer/skyway/details/test.mjs engine cabin cockpit cargo crew
WEBKIT=1 SKY=1 PERF=1 SIZES='390x844 1584x720 1920x1080' TIMES='0 .3 .5 .7 1' node viewer/skyway/details/test.mjs engine cabin cockpit cargo crew
```
