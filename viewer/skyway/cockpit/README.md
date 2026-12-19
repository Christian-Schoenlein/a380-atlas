# Interactive flight deck

[Open the cockpit](https://a380.christianschoenlein.de/#cockpit) or choose **Start engines** from the existing Flight deck view. Tap the illuminated control or the arrow in the prompt. After the last step the camera returns to the observer seat and you have direct control.

The top menu switches modes and lets you reset. The sound button mutes the cockpit. In free play, choose a panel at the bottom, or tap a circle in the overview to move closer. Drag to look around and pinch or scroll to zoom. The target button toggles the markers.

- On the console, drag a thrust lever or use the slider. **All** links the four levers. Tap the fan speeds to see the engine display.
- Tap a dial to advance it. Drag, use the wheel over it or adjust the slider for finer changes.
- Select a system on the ECAM panel and tap the confirmation to see it. Tap the system display itself to cycle pages.
- On the radio, choose a row with a right line key. Enter six digits, then use a left key to swap the active and standby windows.
- Under **Overhead**, try either landing light or the windscreen washer. Tap the arrow in the confirmation to look through the windscreen. The right wiper dial also has a shortcut to its window.
- Under **Flight deck → Navigation controls**, try **WX** for weather or **TERR** for terrain. Follow the arrow to the map. The two large selectors change its mode and range. **VV** toggles the vertical profile.
- Tap the tabs on the **Electronic flight bag**. From **Airport**, follow the arrow to the airport display and tap **Stand** to zoom in.

The controls are local to the current view. Leaving it restores the original inspection model. The link always opens a fresh session. The airport is fictional, the radios are offline and the aircraft stays parked. The sequence, interlocks, equipment placement, readouts, sound and timings are illustrative. This exhibit is unsuitable for flight training or aircraft operation.

## Implementation

- [Systems](systems.js) advances a shared simulation clock. The guide reads that state after every action, so it can recover after a shutdown or a detour in free play.
- [Layout](layout.js) uses the millimetre coordinates from [the Blender model](../../../src/cockpit.py). [Hardware](hardware.js) animates the switches, dial geometry and levers in place. [Targets](targets.js) projects the same positions for touch, pointer and keyboard input.
- [Glass](glass.js) remaps the existing instrument faces using [the original UV atlas](../../../assets/cockpit/avionics.json). [Displays](displays.js), [flight instruments](avionics-flight.js) and [engine indications](avionics-engines.js) paint the live textures.
- [Instrument glass](cover.js) reflects the flight deck. When the camera settles, active displays update against the retained scene depth without restarting antialiasing on every clock tick. The [weather and terrain](radar.js) are simulated locally.
- [Airfield](airfield.js) adds a stand to the existing sky and responds to exterior lighting. The [wipers](windshield.js) clear droplets on the curved window panes. [Panel lighting](panel-light.js) follows switches and dimmers.
- [Audio](audio.js) mixes the switches, ventilation and four engines in stereo. Engine position sets the pan. Simulated shaft speeds control pitch and volume, and each ignition triggers a single burst.
- [The sample loader](sounds.js) fetches one 924 KB FLAC when you enter the interactive cockpit. It contains twelve short cues and eight loops edited from ElevenLabs Sound Effects v3 generations. The [installer](../../../scripts/flight7.py) verifies the file against the [asset manifest](../../../docs/Flight7.sha256). The browser synthesizes sounds while the samples load or if decoding fails. Playback starts on a user gesture and requires no third-party service.
- [The controller](index.js) holds the shared clock, pauses it behind the directory and releases the session on exit.

Reference material includes FlyByWire's simulator documentation for the [overhead](https://docs.flybywiresim.com/pilots-corner/a380x/a380x-briefing/flight-deck/ovhd/eng-start/), [engine display](https://docs.flybywiresim.com/pilots-corner/a380x/a380x-briefing/flight-deck/main-panel/ewd/) and [startup](https://docs.flybywiresim.com/pilots-corner/a380x/a380x-beginner-guide/04_engine-start-taxi/). The sounds are an interpretation of the cockpit environment.

## Tests

Run from the repository root with the [viewer dependencies and Flight 7 build](../../../README.md) in place. Browser checks also require Playwright's Chromium and WebKit binaries.

```bash
node --test viewer/skyway/cockpit/systems-test.mjs
FOLDER=build/flight7 node viewer/skyway/cockpit/audio-test.mjs
node viewer/skyway/cockpit/displays-test.mjs
WEBKIT=1 node viewer/skyway/cockpit/displays-test.mjs
FOLDER=build/flight7 OUT=cockpit-desktop node viewer/skyway/cockpit/browser-test.mjs
FOLDER=build/flight7 OUT=cockpit-mobile MOBILE=1 WEBKIT=1 GERMAN=1 node viewer/skyway/cockpit/browser-test.mjs
# The airfield check requires a viewer built with TEST=1.
FOLDER=build/flight7 OUT=cockpit-apron node viewer/skyway/cockpit/airfield-test.mjs
```
