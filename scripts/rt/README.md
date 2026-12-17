# Offline lighting on Linux

The Linux host handles the same world-space ray jobs as the Mac. All geometry,
sky, light, artwork and sample files use the existing little-endian layout.
The offline viewer requires only WebGL 2. Readers never run either tracer.

## Linux build

The reference build uses a GeForce RTX 3080 Ti with the Vulkan loader, driver
ray queries and 32-wide arithmetic and ballot subgroups. The project needs
a C++20 compiler, Vulkan headers, glslangValidator, Python, NumPy, SciPy,
OpenCV and Pillow. The optional spirv-val checker runs when present. A copy
of the distribution's headers and tools under build/local/usr works too.

From the project root, copy these generated inputs from the model build.

- build/web/manifest.json and build/photometry/stages.json
- The four HDR files referenced by the stage records
- build/cabin-light/surfaces.bin and the matching .geo for each seating plan
- The three .json, .access and .raw files per plan in build/cabin-light/surfaces

The surface_light.py command selects the native ray backend. On Linux the
first job compiles the Vulkan host and compute shader. Each geometry build
serves many jobs. The largest dispatch returns after a finite sample batch.
The pack step uses OpenMP on Linux and Grand Central Dispatch on macOS.

```bash
python scripts/surface_light.py --source beds60 --tag berth60 --shots 46,24,25,47 --samples 4096 --direct 384 --bounces 4 --threshold 1
python scripts/surface_pack.py --tag berth60 --shots 46,24,25,47
python scripts/surface_light.py --source boarding60 --tag portal60 --shots 19 --samples 4096 --direct 384 --bounces 4 --threshold 1
python scripts/surface_pack.py --tag portal60 --shots 19
```

Return the packed JS files for each new bank and merge that bank's entry in
build/photometry/surface.json. Each bank has its own projection grid, so
always pair its geometry with the light samples from the same run.
The optional Blender verification passes accept A380_CYCLES_DEVICE=OPTIX.
The main gallery is left alone.

## Reproducing the parity check

See crosscheck.py. Prepare identical .rig files on one machine and copy them
to the other. Run the five jobs on each against the same .geo and surfaces.bin.
Compare visibility, irradiance, direct illumination, the two additional skies,
full-sphere irradiance and glossy radiance. Match the same sensor rectangle
in the real viewer too. Subgroup sums and triangle-edge decisions can differ
across drivers. A partial --zones run also changes the random seed sequence
because it reindexes the selected samples.

## Area lights along the decks

Run `python scripts/rt/luminaires.py` on the same host after the cabin,
beds and boarding geometry exports. It casts 512 stratified rays to each
candidate lamp at a 10 cm grid of positions. Coverage includes the finite
beam spread. A weighted conflict graph assigns overlapping sources to four
texture channels. The runtime integrates each rectangle for the current
view direction. The nearer surface estimates replace their matching IDs.
The index also tracks the different light order after adding the night
reading lamps.

Copy `build/cabin-light/Atlas/cabin-strips-*.js` and
`build/photometry/luminaires.json` before running `scripts/web_light.py`.

## Reflected light in the lighting edition

Keep the default shared backend for a numerical comparison with Metal.
On Linux, set `A380_LIGHT_TRANSPORT=ggx` to include highlights on secondary
surfaces. `A380_LIGHT_TRANSPORT=calibrated` also applies the Cycles response
of each finish along the light path. The lamp shapes contribute through
explicit light samples. They do not appear in the triangle acceleration
structure, so a continued path cannot pick up the same light twice.

Generate the coatings and the material name list before these steps.
The swatch job uses the original Principled settings under a unit white
sky. Each colour channel provides a different pigment measurement.
The second command checks the rendered inclinations, material passes and
energy, and publishes 80 angular samples per finish in a compact table.

```bash
A380_CYCLES_DEVICE=OPTIX CHIP_SAMPLES=512 blender -b --factory-startup --python-exit-code 1 --python scripts/rt/chips.py
python scripts/rt/chips_pack.py
export A380_LIGHT_TRANSPORT=calibrated
python scripts/surface_light.py --source finer60 --tag flightgi --shots 01,24,25 --samples 6144 --bounces 5 --direct 448 --threshold 1
python scripts/surface_pack.py --tag flightgi --shots 01,24,25 --registry flightgi.json --folder build/flightgi/Atlas
python scripts/surface_light.py --source finer60 --tag flightgi --shots 27 --samples 6144 --bounces 5 --direct 448 --threshold 1
python scripts/surface_pack.py --tag flightgi --shots 27 --registry flightgi.json --folder build/flightgi/Atlas
```

For a short trial, pass `--zones 3,4,20,21` on both light commands with
a fresh tag and a matching output folder and registry. The selected
stations cover the forward hold and flight deck. Always repack every sky
of a bank with its own daylight sample set, since daylight determines which
surface contacts are retained. The shader never reads photographs.

## Using a prepared render host

`scripts/rt/run-local` runs one command from the project root and exits. It
finds the local Python environment, optional distribution tools and a local
Blender 5.2.1 directory. If the driver changed on disk while the GPU was
in use, the launcher can use an already prepared set of user libraries
under `build/gpu-libs-<loaded kernel module version>/usr/lib/x86_64-linux-gnu`.
It only looks in the matching version's directory and only for this process.
The launcher makes no system changes and does not install drivers.

A small repeatability check on a host with a prepared cabin is below.
It creates a separate binary and output, leaving the original samples in
place. The source of the check file is `crosscheck.py prepare`. Use the
unmodified shared transport mode for the Metal comparison.

```bash
mkdir build/retest
cp build/cabin-light/check-access.rig build/retest/points.rig
scripts/rt/run-local python -c "from pathlib import Path; from scripts.rt.build import build_rt; build_rt(Path('build/retest'))"
scripts/rt/run-local build/retest/trace-rt build/cabin-light/cabin.geo build/cabin-light/surfaces.bin build/retest/points
```

For the full lighting edition, the main surface jobs are supplemented by
specialised passes. Keep each exported layout in its own work directory.
For example, the night geometry has the screens and reading lights in their
night state. A surface receiver file depends on its matching layout.

| Module | What is traced |
| --- | --- |
| [flight.py](flight.py) | Reflected light from the panels and lamps at the windscreen |
| [diffusers.py](diffusers.py) | Angular output of luminous surfaces |
| [panes.py](panes.py) | Rays through 202 passenger windows from multiple entry points and angles |
| [fittings.py](fittings.py) | Two close reflections at each basin in 19 rooms |
| [studies.py](studies.py) and [worklight.py](worklight.py) | Studio lighting and seven service areas |
| [casing.py](casing.py) and [aperture.py](aperture.py) | The angular extent of openings seen from glossy surfaces |
| [foils.py](foils.py) | Changing directions at the spinning engine stages |
| [travel.py](travel.py) | Receivers attached to the gear through the retraction cycle |
| [pavement.py](pavement.py) | Apron lighting and reflections near the aircraft |
| [scatter.py](scatter.py) | A coarser spatial fallback for small features |

For example, the upright window measurements use 640 samples per direction
and up to six bounces. The additional washroom reflections use 768 samples
per direction with a depth of seven. Give the bed and boarding jobs their
own tags. Run each pack step against the samples from the same tag.

```bash
export A380_LIGHT_TRANSPORT=calibrated
scripts/rt/run-local python scripts/rt/panes.py --part cabin --tag glazing --shots 02,01,24,25,27 --samples 640 --depth 6 --folder build/windows/Atlas
scripts/rt/run-local python scripts/rt/fittings.py --tag vanity --part cabin --shots 01,24,25,27 --samples 768 --depth 7
scripts/rt/run-local python scripts/rt/fittings.py --tag vanity --part cabin --shots 01,24,25,27 --pack
```

The published HTML and its sibling data files run independently of this
machine. See [the Light guide](../../docs/Light.md) for output checks.
