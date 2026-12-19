# A380 Atlas

[![A Lufthansa A380 climbing over clouds in the evening light](docs/images/flight.jpg)](https://a380.christianschoenlein.de/)

**[Explore in 3D](https://a380.christianschoenlein.de/)**  ·  [Watch the 45-second trailer](https://a380.christianschoenlein.de/behind-the-build#trailer)  ·  [Behind the build](https://a380.christianschoenlein.de/behind-the-build)  ·  [Walk the cabin](https://a380.christianschoenlein.de/#walk/1)  ·  [Browse the gallery](https://a380.christianschoenlein.de/#gallery)

[English](https://a380.christianschoenlein.de/?lang=en) · [Deutsch](https://a380.christianschoenlein.de/?lang=de) &nbsp; | &nbsp; [Legal notice](https://a380.christianschoenlein.de/legal) · [Privacy](https://a380.christianschoenlein.de/privacy) · [Impressum](https://a380.christianschoenlein.de/impressum) · [Datenschutz](https://a380.christianschoenlein.de/datenschutz)

A380 Atlas is an editable reconstruction of Lufthansa’s Airbus A380-841 **D-AIMK**. Python builds the aircraft in Blender, from the wing spars down to the buckles on all 509 seats. The Three.js viewer lets you peel back the fuselage in flight, step onto either passenger deck and look out the window from a seat you choose.

Try [seat 71A](https://a380.christianschoenlein.de/#sit/71A), then [slice through the aircraft at the same seat](https://a380.christianschoenlein.de/#scan/71A). Both views use the same underlying geometry.

Explore the [forward cargo hold](https://a380.christianschoenlein.de/#model/01-61). Press **W** or choose **Walk here**. **Unload** clears the roller deck so you can walk its full length. Switch bays to explore the aft hold and the baggage compartment.

Watch the A380 [break through the clouds at sunset](https://a380.christianschoenlein.de/#flight/sunset/clouds). Tap a cabin window to see the same sky from inside, or go straight to the [upper deck above the wing](https://a380.christianschoenlein.de/#window/sunset).

[Choose a sky](docs/Flight.md#choose-a-sky) or press play beside the clock in **Sky** to run a full day in 72 seconds. Fly over [New York Harbor at night](https://a380.christianschoenlein.de/#flight/night) or tilt the camera down to see the [ground in daylight](https://a380.christianschoenlein.de/#flight/day). Try [sunrise](https://a380.christianschoenlein.de/#flight/sunrise) or [polar night](https://a380.christianschoenlein.de/#flight/night/polar). In a [thunderstorm](https://a380.christianschoenlein.de/#flight/night/storm), tap the speaker to hear the thunder.

Catch the last light on [Mont Blanc](https://a380.christianschoenlein.de/#flight/alpenglow) or watch a [rainbow through the raindrops](https://a380.christianschoenlein.de/#window/sunshower/w167). During the [total solar eclipse](https://a380.christianschoenlein.de/#flight/eclipse), drag the slider in **Sky** to hold the moment the last sliver of sunlight disappears.

[Start the engines](https://a380.christianschoenlein.de/#cockpit). Follow the illuminated switches from a dark flight deck to four running engines, then try the thrust levers in free play. This is a simplified, time-compressed simulation at the gate.

[Make a virtual boarding pass](https://a380.christianschoenlein.de/#pass). Pick any of the 509 seats and share the view with a friend. The link and QR code include the name you enter, so a nickname works too.

| [Flight deck](https://a380.christianschoenlein.de/#model/25-15) | [First Class · 1A](https://a380.christianschoenlein.de/#bed/1A/27-01) |
|:---:|:---:|
| [![Flight deck from the observer seat](docs/images/cockpit.jpg)](https://a380.christianschoenlein.de/#model/25-15) | [![First Class suite and window-side console](docs/images/suite.jpg)](https://a380.christianschoenlein.de/#bed/1A/27-01) |
| **[Inside the nacelle](https://a380.christianschoenlein.de/#model/48-07)** | **[Exploded assembly](https://a380.christianschoenlein.de/#assembly)** |
| [![Trent 970 with its cowling open](docs/images/engine.jpg)](https://a380.christianschoenlein.de/#model/48-07) | [![Airframe, engines and cabin decks separated](docs/images/assembly.jpg)](https://a380.christianschoenlein.de/#assembly) |

## Build the aircraft

With Blender 5.2.1 on your PATH, run these commands from the repository root. The parked aircraft builds from the included assets without downloading the web edition.

```bash
mkdir -p build
blender --background --factory-startup --python-exit-code 1 --python build.py -- --save build/aircraft.blend
```

Open `build/aircraft.blend` in Blender. For the flight rig, motion studies and cross sections, see the [studio build guide](STUDIO.md#rebuild-the-blender-file).

## Run the web viewer

Use Python 3.11 or later, Node.js 26 and Bun. The first run downloads **about 4.6 GB** of model data, rendered lighting and media. It checks each file against the [Flight 7 checksums](docs/Flight7.sha256) and reuses verified files after an interruption.

```bash
bun install --cwd viewer --frozen-lockfile
python3 scripts/flight7.py --download
python3 scripts/skyway/serve.py 8080 build/flight7
```

Open [localhost:8080](http://127.0.0.1:8080/) in a WebGL 2 browser. After editing the viewer, run this in another terminal and refresh.

```bash
python3 scripts/flight7.py --code-only
```

Already have a current Flight 7 site with matching checksums? Replace the download command with this one, pointing to the folder containing `index.html`.

```bash
python3 scripts/flight7.py --from-folder "/path/to/A380 Flight 7"
```

### Publishing a viewer

The viewer follows the browser language, with English as the fallback. The EN/DE switch in the menu saves your choice on this device. Both languages work in the menu search. The privacy links above cover the viewer. [GitHub’s privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) explains how GitHub processes visits to this repository.

Local builds link to the original site's public notices. For a deployment, review [the English and German notices](viewer/skyway/legal.mjs) for your hosting and data practices. Set `A380_OPERATOR_FILE` to an absolute path outside the repository containing a JSON object with string fields `name`, `business`, `street`, `city`, `country`, `email` and `vat`. The build puts these details in four public HTML pages. Keep the input file outside the upload directory. Check the [artwork terms](NOTICE.md) before publishing media.

## Where to start in the code

| To change | Start here |
|---|---|
| Fuselage shape and wing profiles | [Cross sections](src/section.py) and [airfoils](src/foils.py) |
| Seat geometry and layout | [Seats](src/seats.py) |
| Guided engine start and free play | [Interactive cockpit](viewer/skyway/cockpit/README.md) |
| Camera moves and Zero G separation | [Tour director](viewer/skyway/flight/director.js) and [separation](viewer/skyway/flight/separation.js) |
| Sky and window views | [Sky controls](viewer/skyway/skylight.js), [lighting](viewer/skyway/flight/climate.js), [atmosphere](viewer/skyway/flight/solar.glsl) and [window](viewer/skyway/flight/window.js) |
| Cloud bank and northern lights | [Volume rendering](viewer/skyway/flight/cloud-bank.js) and [aurora](viewer/skyway/flight/aurora.glsl) |
| New York Harbor | [Ground layers](viewer/skyway/flight/coast.glsl), [buildings](viewer/skyway/flight/skyline.js) and [source processing](scripts/skyway/coast.py) |
| Alpenglow, Sunshower and Total eclipse | [Scenes](viewer/skyway/flight/sky-scenes.js), [Mont Blanc](viewer/skyway/flight/alps.js), [rain on the glass](viewer/skyway/flight/raindrops.glsl) and [corona](viewer/skyway/flight/eclipse.glsl) |
| Streaming and baked lighting | [Geometry streaming](viewer/skyway/stream/README.md) and [lighting transfer](viewer/skyway/transfer/README.md) |
| Seatback cameras and music | [Camera feeds](viewer/skyway/inflight/feeds/README.md) and [sound synthesis](viewer/skyway/inflight/music/README.md) |

The [production workflow](viewer/skyway/README.md) describes the intermediate caches needed to regenerate web assets. The finished Blender files, private production history, render caches and external reference files are excluded from this repository. See [hosting and controls](docs/Flight.md) for deep links and deployment details.

## Accuracy and licensing

This independent visual study draws on [public drawings, seat plans and photographs](SOURCES.md). Hidden equipment, routing, finishes and motion are partly inferred. Do not use the model for engineering, maintenance or flight training.

The original source code is [MIT licensed](LICENSE). The license excludes the artwork, model data and branding. See [attribution and asset terms](NOTICE.md) for details.
