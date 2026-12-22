# Service close-ups

The two shots use the detailed Light edition meshes from views 01-27
and 01-25. The galley camera tracks across GU11 and turns towards GU12.
The washroom camera follows the U1R dressing bench, then moves along the
basin to the bouquet. Both use aircraft metres and the same lens convention
as the rest of the film.

## Rebuild

From the repository root, with the viewer dependencies, the Python venv,
the prepared Light edition and the RTX host available:

```bash
node viewer/skyway/details/service/bake.mjs galley washroom
DETAIL_SAMPLES=4 bash scripts/skyway_details/service/contact.sh galley
DETAIL_SAMPLES=256 bash scripts/skyway_details/service/contact.sh galley washroom
node viewer/skyway/details/service/pack.mjs galley washroom
```

The extraction pass uses the original lighting on Metal, captures a union
of visible primitives with overscan, and keeps unseen geometry as shadow
casters. The Vulkan pass samples four ambient ranges and six finite light
sources. The final pass packs the lit geometry and the required placards
into the existing detail format. This produces the lighting input and
per-item source runs. Follow the [shared build steps](../README.md#rebuilding-from-the-light-edition)
to refresh the map and generate the playback files.

The site build replaces the old petal grids with Walk's bouquet and
assembles both coffee stations from their complete Atlas primitives.
The galley gets the close-up carafes and baked contact shadows. The aisle
uses the far-view profiles from the same generator. All intermediate
service files live under qa/skyway/v4-service on each machine.

The main mirror uses two material groups shared with a reflected instance
of the room. Three windows in the glass are cut in the shader. The linked
meshes share all GPU buffers and textures. Chrome highlights and the small
magnifier use an approximation to the reflected lighting. No scene colour
buffer or additional camera render is required.

## QA

```bash
node viewer/skyway/details/service/clearance.mjs
SCRUB=1 COVERAGE=1 PERF=1 SIZES='390x844 1584x720 1920x1080' TIMES='0 .25 .5 .75 1' node viewer/skyway/details/service/test.mjs galley washroom
WEBKIT=1 SCRUB=1 COVERAGE=1 PERF=1 SIZES='390x844 1584x720 1920x1080' TIMES='0 .25 .5 .75 1' node viewer/skyway/details/service/test.mjs galley washroom
```

These tests render the shared detail loader and shader without a web
server. The clearance test decodes the deployed meshes and checks the
camera at 300 Hz, including the extreme pointer offsets. SCRUB revisits
frames in a non-linear order and compares pixel hashes. COVERAGE counts
transparent pixels and separately checks how much of the dark space
outside the liner can be seen. PERF includes a synchronous GPU readback
at the last resolution. Run it on a quiet machine for comparable results.
