# A380 Flight 7

Serve the contents of `build/flight7/` over HTTPS after [building from source](../README.md#run-the-web-viewer). You can also use an extracted **A380 Flight 7.zip**. The first file is **index.html**. Every part of the site runs from this one folder, including the 3D models, the gallery and the seat displays.

## Host it

1. Choose a static host or object store that has room for about 8,400 files and an individual file of at least 221 MB. The complete folder is about 4.6 GB. Assets load on demand.
2. Upload the contents of the folder together. Keep the capitalization and spaces in filenames. The site works at the domain root or under a subfolder ending in a slash. Set the directory index to `index.html`.
3. Serve JavaScript as `text/javascript` or `application/javascript`, CSS as `text/css`, WebP as `image/webp`, MP4 as `video/mp4`, VTT captions as `text/vtt`, FLAC as `audio/flac` and M4A as `audio/mp4`. Allow byte ranges for films and music. Serve `.bin`, `.jet`, `.dem` and `.mesh` as `application/octet-stream`. Keep their internal compression intact.
4. Preserve same-origin access for modules, workers and the model frame. Enable gzip or Brotli for text. Let browsers revalidate HTML and boot scripts and cache content-hashed files in `code/`. Keep missing-file responses as 404s.

There is no backend or account setup. For an offline, double-click version, use **Start here.html** in the separate A380 Light edition.

## Behind the build

Open **behind-the-build.html** or choose **Library → Behind the build**. Drag the aircraft to isolate the section through seat 71A. Switch between four lighting comparisons and move the divider. The measurements at the stairs are from the model. The project statistics stop at the first Flight 7 package. Combined agent time includes overlapping sessions, and the token total includes cache reads.

Add `#trailer` to the article address to open the 45-second film directly. Portrait phones get a separate camera edit. Rotating the device keeps the original playback position. English and German captions are available in the video controls. The 3D viewer also lists the trailer under **Films**.

## Language

The web viewer opens in German for German browser locales and English otherwise. Use **EN / DE** beside Home in the menu to change it. The viewer reloads the same route and restores the current menu tab or search. The choice is stored as `a380.language` in the browser. Shared links can override it for one visit, for example [German cockpit](https://a380.christianschoenlein.de/?lang=de#model/25-15) or [English cockpit](https://a380.christianschoenlein.de/?lang=en#model/25-15).

The menu search accepts terms from both languages. Original markings on the aircraft, the downloadable English illustrations and the CAD layer names stay as supplied. Seatback screens start in the viewer language and have independent settings.

## First visit

Explore plays the launch trailer’s 40-second camera sequence in 3D. On slow connections, some shots last longer and the music adds extra bars at its original tempo. The scan passes through seat 71A. On the final flyby you can take control of the aircraft. Tap the scene or move the pointer to reveal playback controls. The speaker beside Skip turns the score on or off. Opening a link to the intro starts it silently. If the device requests reduced motion, Explore goes directly to the interactive aircraft. Use the menu to replay the tour. WebGL 2 is required for 3D. A gallery is available if 3D cannot start.

The initial aircraft uses a compact mesh. The cutaway, assemblies and detail shots stream in stages. The unrestricted model, cabin walk and 4K downloads are much larger and can take time on mobile data. An outlined preview shows where the camera will arrive. Share links from the menu, or copy the browser address.

In **Flight**, tap a cabin window to look out from that spot. The 202 positions span both sides and both passenger decks. The **Window** button starts above the wing. Drag to look around and pinch or scroll to lean closer. Double-tap to reset your view. Choose **Flight** to return outside.

## Choose a sky

Select a picture to open that view on the [live aircraft](https://a380.christianschoenlein.de/). Use **Window** to watch the same weather from inside.

| [Cloud break](https://a380.christianschoenlein.de/#flight/sunset/clouds) | [Alpenglow](https://a380.christianschoenlein.de/#flight/alpenglow) |
| :---: | :---: |
| [![Sunset as the A380 climbs through a gap in the clouds](images/sky-cloud-break.jpg)](https://a380.christianschoenlein.de/#flight/sunset/clouds) | [![The last sunlight on Mont Blanc underneath the fuselage](images/sky-alpenglow.jpg)](https://a380.christianschoenlein.de/#flight/alpenglow) |
| **[Sunshower](https://a380.christianschoenlein.de/#window/sunshower/w167)** | **[Thunderstorm](https://a380.christianschoenlein.de/#flight/night/storm)** |
| [![A rainbow above the starboard wing through rain on the window](images/sky-sunshower.jpg)](https://a380.christianschoenlein.de/#window/sunshower/w167) | [![A lightning bolt behind the wing lights up the storm clouds](images/sky-storm.jpg)](https://a380.christianschoenlein.de/#flight/night/storm) |
| **[Total eclipse](https://a380.christianschoenlein.de/#flight/eclipse/p500)** | **[Polar night](https://a380.christianschoenlein.de/#flight/night/polar)** |
| [![The solar corona above the aircraft at totality](images/sky-eclipse.jpg)](https://a380.christianschoenlein.de/#flight/eclipse/p500) | [![Green bands of the aurora over the aircraft](images/sky-aurora.jpg)](https://a380.christianschoenlein.de/#flight/night/polar) |

[Scenery sources and credits](Terrain.txt) · [Aircraft and artwork credits](../NOTICE.md)

**Sky** stays available across all four flight views. Choose a preset or drag the time slider. **Now** follows your device clock to the minute. The sky and weather are simulated, with sunrise at 06:00 and sunset at 18:00. No location access is needed. The play button beside the clock runs a full day in 72 seconds. The curved arrow inside Sky restores the original lighting.

At **Night**, look for Manhattan reflected in the Hudson. In **Day**, drag down to see the ferries pass under the East River bridges. The boats follow simulated routes. The viewer loads this scenery as you fly. It keeps the distant clouds and the aircraft visible while the detail arrives.

**Cloud break** takes the aircraft through a moving bank of clouds. **Polar night** brings out the northern lights and switches to night if needed. **Thunderstorm** works at any hour. In **Window**, watch the drops on the glass catch the light from each flash. Tap the speaker beside the clock to hear the wind and delayed thunder. Select a weather scene again to turn it off.

**Alpenglow** starts at 18:13 above Mont Blanc. Watch the wind lift snow from the summit. Drag the clock past dusk to follow the headlights through Chamonix. **Sunshower** brings out a rainbow in daylight. Choose **Window** to watch the water run across the glass. Selecting sunrise or sunset keeps the rain. Choosing night clears it.

**Total eclipse** replaces the clock with an 18-second timeline. Pause, drag to a particular phase or replay the event. With reduced motion, you start at the first flash of the diamond ring. Select a time of day to leave the eclipse. Pause the eclipse before sharing to send that exact phase.

Pausing the flight freezes the weather. Reduced motion starts the flight paused and disables lightning flashes. **Share view** includes the time and weather. In Window it also includes the pane. Recipients start with sound off and the time held at the shared minute.

## Inside the aircraft

At a walkable cabin viewpoint, look around and press **W** to move forward. On a touch screen choose **Walk** in the menu and use the round pad. The First Class washroom and rear stairs keep the view you chose. A move onto a different deck from the map can take longer. On a slow link the first stride may slow down until the space ahead is ready.

Choose **Inside → Cargo hold**, or pick a cargo bay in **Cutaway**. Press **W** or choose **Walk here** to stay on the lower deck. Switch between the forward hold, aft hold and baggage bay with the bay selector. **Unload** clears the freight. In the baggage bay, **Unload & walk** also clears the retaining net. **Load cargo** or **Show bags** brings everything back and returns you to a safe spot if necessary.

While walking, double-click a seat cushion to sit down. You can also choose a seat on the **Seat map** and select **Sit here**.

Open **Inside** and tap the **Interactive cockpit** card for a guided start. Once all four engines are running, try the windscreen washer under **Overhead**. In the **Electronic flight bag**, select **Airport** and follow the arrow to the map. See the [cockpit guide](../viewer/skyway/cockpit/README.md) for more controls.

To look around without starting the simulation, choose **Inside → Flight deck**.

Choose **Inside → Boarding pass** or tap the ticket icon at your seat. Enter a name, choose **Sunset** or **Blueprint** and tap the seat number to browse both decks. You can also type a seat number directly. Use **View seat** to preview the arrival. Share or copy the link, or tap the QR code to enlarge it.

The pass appears briefly while the seat loads. Tap the ticket icon to see it again. Anyone with the link or QR code can read the name. The viewer removes it from the address on arrival, so copying the address bar afterwards shares only the seat.

Tap the glass of a seat monitor, even a dark one, to use the entertainment system. **Back to seat** pauses playback and leaves your last page on that screen. An open settings panel stays on its monitor and reopens where you left it. Two neighbouring monitors can show different pages. Reopening a list restores its language, filters and scroll position within the same model session. Reloading the model resets the screens. **Off** darkens the monitor. From a seat or a bed, **Tools → Seat screen** also works when the monitor is out of sight. The map and three aircraft cameras simulate a flight from Boston to Munich. The menu is an independent recreation based on photographs.

## Direct links

| Append to the address | Destination |
|---|---|
| `#flight/day` | Watch ferries pass under the East River bridges |
| `#flight/night` | See the Manhattan skyline reflected in the Hudson |
| `#flight/sunset` | Fly at sunset |
| `#flight/sunset/clouds` | Emerge from clouds in the evening light |
| `#window/sunset` | Look across the port wing from the upper deck |
| `#window/sunrise/w123` | Look out of a main deck window on the right |
| `#flight/night/polar` | Fly under the northern lights |
| `#window/night/polar` | Watch the aurora from inside |
| `#flight/night/storm` | See a night storm over the wings |
| `#flight/alpenglow` | Watch the evening light on Mont Blanc |
| `#window/day/alpenglow/w91` | Look past the wingtip in daylight |
| `#window/sunshower/w167` | Watch the rainbow from the starboard side |
| `#flight/eclipse` | Watch the eclipse |
| `#flight/eclipse/p500` | Hold totality halfway through the eclipse |
| `#cutaway/0830` | Open the cabin in morning light |
| `#assembly/sunrise` | Separate the aircraft at dawn |
| `#cutaway` | Open the fuselage in flight |
| `#assembly` | Separate the aircraft groups |
| `#cockpit` | Start the engines in the interactive cockpit |
| `#model/25-15` | Look around the flight deck |
| `#pano/01-16` | Look around the main boarding door in 360° |
| `#model/01-16` | Enter the landing between the cockpit steps and the main staircase |
| `#model/01-25` | Step into the First Class washroom |
| `#model/01-35` | Start at the rear staircase |
| `#model/01-61` | Walk in the forward cargo hold |
| `#model/01-62` | Explore the aft hold and its narrow extension |
| `#model/01-63` | Enter the bulk baggage bay |
| `#sit/71A` | Sit by a main-deck window |
| `#pass` | Create a boarding pass |
| `#pass/1A/blueprint` | Start a Blueprint pass for First Class seat 1A |
| `#bed/1A/27-01` | Try the dark monitor in a First Class bed |
| `#row/83G` | Inspect an Economy row under cabin lighting |
| `#scan/24.064/65F` | See the whole seat outlined in section 81 |
| `#scan/71A` | Examine that seat in cross section |
| `#walk/1` | Enter the cabin walk |
| `#plate/3` | Inspect the flight deck in the annotated cutaway |
| `#gallery` | Browse the stills |

## Choose an opening

Open **takes.html** to see the separation loop. Pick a number or use the arrow keys to change the movement at the same instant. Drag the aircraft to scrub. Tap **Compare** for two synchronized views and tap either pane to choose which one to change. **Full intro** plays your selection in the tour.

**10 · Zero G** is the default. **Use** saves a different take in this browser. To return to the default, select **10** and **Use 10**. A link ending in `?take=0#tour` plays Original without changing your preference. To compare two takes, use the share button in the chooser. The link `takes.html?take=0&with=10&focus=1` puts Original beside Zero G.

The chooser normally runs in WebGL 2. Browsers without it play a capture of the selected motion. The `takes/` folder holds these fallback videos. The opening on the main page still runs live.

## Check a deployment

Open the home page and run Explore. In **takes.html**, compare two takes and try **Full intro**. From the menu, choose the cabin walk, a seat and a cross section. Refresh the browser at the seat. The address should take you straight back to it. Verify that you can seek within a film, play music while looking at the map and return to the opening flight.

The optional `A380 Flight 7.sha256` file lists the expected content of each file, relative to the extracted folder. Keep that list and these instructions outside the published folder. If a link preview service needs an absolute image URL, set `og:image` in the published `index.html` to the site's final HTTPS URL for `share.jpg`.

This is an independent visual reconstruction based on public information. See About in the menu for sources, software credits and the accuracy note.
