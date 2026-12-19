# A380 Light

Open **Explore A380.html** from the extracted folder. The 3D view loads the aircraft and its lighting from **Atlas**. You can disconnect from the network and move the camera freely. A desktop browser with WebGL 2 and floating-point colour buffers gives the full effect.

## Looking at the light

In the 3D view, orbit the aircraft and stop on a grazing reflection along a nacelle. Under the wing, watch the gradual change from skylight to light reflected from the apron. At a saved camera, choose **Gallery** for the corresponding Cycles render. Images in the gallery, films and 360° tour remain separate from the live model.

| Add this fragment to the viewer URL | What to look for |
| --- | --- |
| #25-21 | The twilight cover angle, with the wing reflected along the upper deck |
| #02-08 | The difference between white paint, the polished lip and the dark fan |
| #01-48 | Light from the windscreen and the instrument displays |
| #01-25 | Three adjacent mirrors in the First Class washroom |
| #sit/71F | Daylight across a seat back on the main deck |
| #bed/22K/27-01 | The reading light, pillow and window-side shelf at night |
| #19-05 | Light falling across the open door and its mechanism |
| #37-04 | Reflections on the last compressor stages |

On supported hardware the full image resolves progressively after you release the camera. The viewer can reduce its working resolution during a slow drag. Nearby structures, materials and light fields stream in as the eye moves. Keep all folders beside the HTML, including on an external drive.

**A380 Pocket.html** and **Portable/Orbit.html** each work as a single file. They carry a smaller model, an HDR sky, their own sun and studio lights, per-vertex shading and a smaller display transform. The full directional lighting data belongs to the main Explorer. A GLB or USDZ opened in another application uses that application's lighting.

## How the image is made

1. **Scene and finish.** [The stage reader](../scripts/light_stages.py) records the camera exposures, lights, skies and display settings from the native project. [The material reader](../scripts/coatings.py) and [rendered swatches](../scripts/rt/chips.py) describe how the finishes respond across 80 angles.
2. **Indirect light.** The offline tracers shoot rays through the exported geometry. Light is stored around the aircraft and on surfaces in aircraft coordinates. Upright seats, beds and the open doors have their own data. A second set of directional measurements carries reflections at multiple roughnesses. The [Linux build notes](../scripts/rt/README.md) cover the Vulkan path and cross-check with Metal.
3. **Changing viewpoint.** [The scene controller](../viewer/radiance.js) chooses the fields and light sources for the current model. Live material shaders use the surface normal and the eye direction. [The mirrors](../viewer/mirrors.js) reflect the room and visible fixtures from a virtual eye behind the glass. Adjoining flat panes share a single projection so reflections line up across the joints. [The window model](../viewer/windows.js) estimates the view into the cabin when the full interior is out of range.
4. **Display.** [The final pass](../viewer/finish.js) combines linear high-dynamic-range samples, contact shadows and the Blender display transform. The full desktop setting takes nine shifted samples at rest. The smaller touch setting takes five. [The meter](../viewer/meter.js) adjusts exposure when the eye passes between the cabin and daylight.

Baking ties the indirect light to the model. Arbitrary combinations of moving parts, intermediate gear positions, very thin reflections and light through several transparent surfaces can differ from Cycles. The model's dimensions, parts, placement and the limitations of the underlying reconstruction are described in the [main guide](../README.md).

## Checking the release

The **Checks** folder in the full archive contains the following.

- **Light edition.json** identifies both source revisions and the exact viewer, model and lighting files. **Unchanged assets.json** records shared payloads verified against the Atlas edition.
- **Lighting** contains side-by-side pictures and per-view measurements. The original viewer and Light edition are opened offline at the same lens and viewport. The WebGL view and projection matrices locate the common part of the sensor. Images are compared at 540 pixels across that shared area. This avoids counting the surrounding controls or extra scene outside the Blender frame.
- The principal score is the mean absolute difference of the red, green and blue values on a 0–255 scale. Each camera contributes the same weight. The reports also include luminance bias, structural similarity, a smoothed colour distance in Lab and relative contrast. These measure agreement with the model's Cycles images. They cannot establish accuracy against a physical aircraft.
- **Catalogue.json** covers 485 saved cameras. **Passengers.json** covers 509 seated daylight views and 86 bed views by day and by night. **Offline viewpoints.json** covers the full set of 2,380 passenger views in each browser, including the additional skies without matched reference images. Phone dimensions are emulated in WebKit.
- **Camera views** contains the desktop and phone-sized WebGL checks of camera orientations and eye positions. **Lighting/Fresh launches.json** records direct links tested in independent browser processes, including intentional interruptions of the graphics context.

## Working from the source archive

For a viewer-only rebuild, use a copy of the complete extracted Light folder and follow the [build instructions](../README.md#verify-the-viewer-cameras). Keep the original media and the **Atlas** files. To check a copy of the lighting streams from the source root, install Pillow in a Python environment and run the following command.

```bash
python scripts/verify_light.py "../A380 Light"
```

With the viewer dependencies and the Playwright browsers installed, the next command opens the seven starting views separately. Adding `WEBKIT=1 MOBILE=1` selects the small touch viewport.

```bash
EXPLORER="../A380 Light" OUT=qa/starts node viewer/first-frame-test.mjs
```

The [comparison runner](../viewer/photometry-test.mjs) and [passenger runner](../viewer/cabin-test.mjs) capture actual browser frames. [light_review.py](../scripts/light_review.py) and [cabin_check.py](../scripts/cabin_check.py) measure them with Python, Pillow, NumPy and OpenCV. Reproducing the before-and-after checks requires the original Atlas edition as well as the new edition.

Rebuilding the Blender aircraft, recompiling the browser code and tracing new light are separate operations. A relight after editing geometry requires fresh geometry exports, light-source records, material samples and the intermediate spatial data for the affected states. These large working files and the ray-tracing toolchains are omitted from the distribution. [web_light.py](../scripts/web_light.py) assembles the prepared data. It does not retrace a modified aircraft by itself.
