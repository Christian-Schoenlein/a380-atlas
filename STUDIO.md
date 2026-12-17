# A380 Atlas · Studio guide

The following sections describe related deliverables and their original build process.

## A380 Light offline

Extract **A380 Light.zip** and open **Start here.html**. It links to the local viewer, films, technical plates and editable files. No server, sign-in or network connection is needed. The smaller **A380 Light Explorer.zip** contains the browser edition.

- **[Lighting and verification](docs/Light.md)** explains how the live 3D view uses the aircraft's geometry, lights and materials, what the checks measure and which data you need to change the lighting.
- **A380.blend** is the self-contained original. It opens without add-ons. The scene selector gives access to all 50 scenes. In the Text Editor, open **00   START HERE** for the embedded guide and **01   CAMERA INDEX** for the camera marks.
- On macOS with Blender 5.2, **Open A380.command** optionally loads the **A380** sidebar for one session. It needs the **Tools** folder beside the model. Press N in a 3D View. In an open Blender session the same panel can be loaded by running **Tools/A380_Inspector.py** from the Text Editor.
- **Explore A380.html** runs from disk in a WebGL 2 browser. Keep the adjacent media folders. **Inside A380.html** is a smaller stand-alone gallery with 11 sliding cutaways.
- **Portable/Orbit.html** is a compact, single-file 3D viewer with 12 photographs. Both portable HTML editions use simpler shading and a reduced model.
- **A380 Pocket.html** is the single-file edition. It contains the same 36 photographs as the gallery plus a reduced 3D assembly with a parts menu. Select any of 60 groups. For 24 of them the file includes higher-detail close-ups. The gallery stays available on browsers without WebGL 2.
- **A380 Drawings.html** works as a standalone file. Compare the three model projections with their outlines, find a seat or scan all 267 cross sections. Each cut can be saved as a full-size, layered DXF in millimetres or printed as an A3 SVG at its marked scale.
- **A380 Sections.blend** offers the same 267 positions and a freely adjustable camera. Keep it beside **A380.blend**, which provides the geometry and materials.
- **A380.glb** carries the parked airframe with 19 animation clips. Play one clip at a time. **A380 Atlas.glb** carries the assembly animation. **Portable/Departure.glb** has the 24-second flight sequence. The exported materials approximate Cycles. The three USDZ models in **Quick Look** use reduced geometry for portable viewing.
- **pdf/A380 Atlas.pdf** contains four A2 sheets with plan, elevation, section and seating details. **pdf/A380 Cutaway.pdf** is an A0 poster with 40 clickable details. Print at actual size for the marked scales.

The [Blender guide](docs/Studio.txt) and [browser guide](docs/Explorer.txt) describe the controls. The source archive contains code and generation assets. The finished models, renders and films are distributed separately.

## Choose a scene

| Scenes | Subject |
|---|---|
| 01–02 | Parked and studio aircraft |
| 03–07 | Longitudinal section, lifted decks and individual cabins |
| 08–18 | Pressure shell, wing interiors, engines, wheel assemblies, systems, flight deck and crew spaces |
| 19–23 | Boarding, cargo loading, cross sections, three-view drawings, extended flaps and catering |
| 24–27 | Day flight, twilight, stowed undercarriage and night lighting |
| 28 | 55-second demonstration and manual articulation |
| 29–32 | 509 passenger cameras in each of four lighting conditions |
| 33–36 | A continuous two-deck walk with four lighting options |
| 37–40 | Running Trent 970, compressor and turbine sections, removable cases and three shafts |
| 41–44 | Nose-to-tail cutaway, fitted engines and retraction of all 22 wheels |
| 45 | 60-group exploded assembly |
| 46–47 | 86 full-length beds with daytime and nighttime views from each pillow |
| 48–49 | Engine and service panels, then the combined 69-control aircraft |
| 50 | Departure, with linked landing gear, 12 driven engine shafts and a flexible wing |

Use the timeline for still-view markers, Space for animations and F12 for a Cycles render. Most studies share mesh data with the master. Make a part single-user before sculpting an independent variation. The origin is at the nose station at ground level. X runs aft, Y runs to starboard and Z points up. The parked passenger floors are at 5.15 m and 7.90 m.

## Inspect the geometry

In **A380 Drawings.html**, drag the divider to compare the shaded aircraft with outlines generated from the same model. **Cabins** and **Systems** open up the side elevation. The **Decks** tab locates any seat. Try **71A**, then **See section**. In **Scan**, enter a seat code, a frame such as **FR 42**, or metres from the nose. The closest sampled position is displayed. The square bracket keys move one cut at a time.

**Model** shows a 2.30 m slab looking aft, with the aircraft's port side on the right. **Cut lines** traces precisely where the front plane of that slab crosses the model. Select a line or an item in the parts list. Press E or use the download arrow to save the complete cut or just that item. DXF layers correspond to assembly groups. In the DXF and SVG, horizontal position is −Y and vertical position is Z. Zero height is the runway. The DXF stores the source part ID and station in its A380_ATLAS extended data. An SVG should be printed on A3 without rescaling.

**Measure** or M enables a two-point ruler. Hold Shift to constrain the second point to a horizontal or vertical axis. Pick both points on the same projection. The m or ft control changes units. Use 0 to fit the view and Escape to leave the tool.

For a position between stops, open **A380 Sections.blend**. Select **A380   |   Section**, open Object Properties and expand Custom Properties. Set **Timeline** to 0 and edit **Station (m)**. **Depth (m)** changes the slab thickness. **Width (m)** changes the field of view, while **Height (m)** and **Offset (m)** move the camera vertically and laterally. Set **Backing** to 0 for an open slice. Use F12 for a render. This companion keeps a relative link to the original master and leaves every mesh intact.

## Rebuild the Blender file

The reference build used Blender 5.2.1, CPython 3.12 and a C++17 compiler on Apple silicon. Use a fresh output directory and leave extra room for intermediate Blender files and geometry checks. Python runs the orchestration. The Blender scripts run in Blender's own interpreter. All stages needed for the Blender build use the included assets.

From this directory with uv, Blender and clang++ available, run

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python scripts/rebuild.py --work build/Replica
```

The builder also checks the standard macOS Blender application path. Set BLENDER to a different executable if needed. CXX selects the C++17 compiler. The result is **build/Replica/output/A380.blend**, with geometry reports under **output/Checks** inside the replica. The adjacent **A380 Sections.blend** links to that rebuilt master. The builder keeps per-stage logs under **qa**. It creates the procedural flight skies locally and does not download the original drawings.

A completed stage can be reused after interruption when the input files, Blender version and check settings match.

```bash
.venv/bin/python scripts/rebuild.py --work build/Replica --resume
```

Use a new directory after changing inputs. The optional --quick flag shortens validation. It leaves the model detail unchanged. Rebuilding the Blender project does not rerender the media catalogue.

The standard 35-stage run includes the independent edge test. It builds 267 compressed line records in **build/native-cuts** within the replica. [scripts/stations.py](scripts/stations.py) intersects the 50,214,903 triangles in scene 01. [scripts/scan_edges.py](scripts/scan_edges.py) independently samples the original polygon edges through the linked camera file. [scripts/station_match.py](scripts/station_match.py) matches the resulting crossings by source mesh, with a rounding step of 0.01 mm and an exclusion of 0.008 mm for grazing endpoints. Those figures describe agreement with the digital geometry. The real aircraft is known to much lower precision.

For build verification, [scripts/fingerprint.py](scripts/fingerprint.py) records original vertices, edge and face connectivity, UVs, material assignments, shape keys, packed images, scene markers, the optics of all 2,036 seated views and parked object placement. [scripts/compare_builds.py](scripts/compare_builds.py) compares independent runs. **Checks/Reproduction.json** in the full package names the data included in that comparison. Blender container metadata can vary between saves.

[scripts/seat_optics.py](scripts/seat_optics.py) checks each seated camera against its chair and can render a set of seat IDs under all four skies. Set SEAT_IDS to a comma-separated list. At a close partition the starting direction turns towards the aisle or the cabin artwork. The eye stays in the seat. [scripts/reference_seats.py](scripts/reference_seats.py) reads Lufthansa’s seat symbols from the source PDF, then checks the row order, deck and cabin in each of the three full-aircraft GLBs. It takes the PDF path, the edition folder and an output JSON path.

## Source layout

- [build.py](build.py) builds the main airframe from the modules in **src**. [package.py](package.py) constructs the initial inspection scenes. [scripts/rebuild.py](scripts/rebuild.py) then builds the motion studies, removes external dependencies, adds the later scenes and reopens the result for verification.
- [src/section.py](src/section.py) defines the lofted aircraft sections. [src/foils.py](src/foils.py) defines the lifting surfaces. Cabin, airframe and systems modules use the same coordinates.
- [src/airliner.py](src/airliner.py) combines the parked controls. [src/formation.py](src/formation.py) defines the flight rig. [src/airflex.py](src/airflex.py) drives the structural and control-surface shape keys.
- [scripts/verify_atlas.py](scripts/verify_atlas.py), [scripts/airclear.py](scripts/airclear.py) and [scripts/cove_fit.py](scripts/cove_fit.py) check the actual saved geometry. The inspector, export and browser tests live alongside their implementations.
- [viewer/main.js](viewer/main.js) is the offline 3D interface. The browser build uses a generated geometry catalogue and Cycles stills. With a complete copy of the Light edition in **output**, use Bun's frozen lockfile option in **viewer** and run its build script to rebuild the interface. The media preparation, print artwork and CAD comparison scripts also support studio-only inputs. These include the original drawings listed in the reference register.
- [scripts/check_delivery.py](scripts/check_delivery.py) checks images, panoramas, cutaway tiles and model counts. [scripts/distribute.py](scripts/distribute.py) packages completed render sets, then reads each file back and verifies it against its SHA-256 digest.

## Verify the viewer cameras

The catalogue records the Blender camera axes. The viewer preserves camera roll during departure and aligns overhead plans to the screen, keeping both wingtips between the header and the filmstrip. The camera test reads the matrices actually sent to WebGL and compares them with the stored transforms. It also projects the tips and fuselage ends into the free space on the page.

Use the commands below from the extracted source directory, with a copy of the complete edition beside it. The build writes **Explore A380.html** in the selected directory. Each test uses a new results directory. The test scripts use Node and Playwright with the corresponding browser binaries installed.

```bash
bun install --cwd viewer --frozen-lockfile
ATLAS_DIR="../A380 Light" node viewer/build.mjs
EXPLORER="../A380 Light" OUT=qa/cameras node viewer/camera-test.mjs
EXPLORER="../A380 Light" WEBKIT=1 MOBILE=1 OUT=qa/cameras-mobile node viewer/camera-test.mjs
```

## Fidelity

Airbus three-view CAD and airport dimensions constrain the silhouette. The model measures 72.730 m long, 79.752 m across the wings and 24.100 m high. The parked aircraft contains 50,214,903 triangles after reuse of linked geometry. The complete service rig adds movable interiors and hinge parts. Display stages and alternate scenes are excluded from the parked count.

The cabin uses 8 First, 78 Business, 52 Premium Economy and 371 Economy places. Lufthansa leaves the three final upper-deck positions unlettered on the reference plan. The model uses 99D, 99E and 99G. Exact row stations, hidden components, material finishes, switches, fastener patterns and service routes involve visual estimates. The full-length sleeping studies use 2.07 m First and 1.98 m Business layouts. The animated recliners use shorter cushions to stay inside the fixed shells.

The flight rig uses an illustrative 2.25 m tip displacement at full load. Speeds, door sequences, travel limits, bedding motion and other control relationships are for viewing. No simulation of aerodynamic forces or real aircraft control laws is implied. Collision checks cover documented parts and samples. This project is unsuitable for engineering, maintenance, flight planning or operational training.

Airbus, Lufthansa and Rolls-Royce names and marks identify the subject. This is an independent visual study. Third-party attributions are listed in [SOURCES.md](SOURCES.md). The web bundle carries the relevant JavaScript library notices.
