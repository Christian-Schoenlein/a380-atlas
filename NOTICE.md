# Attribution and asset terms

The [MIT license](LICENSE) covers the original program code in this repository, including the Blender generators, browser application, shaders, build tools and tests.

## Viewing and forking

You can view and fork this public repository on GitHub under [section D.5 of the GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#5-license-grant-to-other-users). A fork does not extend the MIT license to the artwork. Before publishing a copy of the viewer, check the rights for the model and each branded asset you plan to use. Attribution alone does not grant permission to use a trademark.

## Artwork and data

The MIT grant does not cover the aircraft artwork, livery, logo contours, baked geometry, textures, renders, audio or video. This includes the files in `assets/`, the illustrations in `docs/images/`, embedded visual data, and the media and model data downloaded by the Flight 7 installer. No additional permission to redistribute those materials is granted here. Existing rights and open licenses for third-party material remain in effect.

Airbus, Lufthansa, Star Alliance and Rolls-Royce names and marks identify the subject and belong to their respective owners. This independent project has no affiliation with or endorsement from those companies. The code license grants no trademark rights.

- The Lufthansa crane and wordmark geometry in `assets/formed/crane.npz` and `assets/formed/titles.npz` uses contours from the [2018 Lufthansa mark](https://commons.wikimedia.org/wiki/File:Lufthansa_Logo_2018.svg). Wikimedia Commons lists the design as public domain for copyright purposes and flags trademark protection.
- The toned sky in `assets/afternoon.hdr` derives from [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) by Poly Haven, available under [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
- The Mont Blanc relief in `viewer/skyway/flight/terrain/mont-blanc.dem` is adapted from [Mapzen Terrain Tiles](https://registry.opendata.aws/terrain-tiles/). The central surface and `bossons.webp` incorporate IGN [MNT LiDAR HD](https://www.data.gouv.fr/datasets/mnt-lidar-hd), extracted 19 December 2026 under Open Licence 2.0. See [terrain credits](docs/Terrain.txt) for the upstream providers and modifications.
- Contains modified Copernicus Sentinel data (2024). Contains modified Copernicus Sentinel data (2026). The Mont Blanc surface also uses IGN BD ORTHO® imagery, Haute-Savoie 2025, under [Open Licence 2.0](https://www.data.gouv.fr/datasets/bd-ortho-r). Chamonix buildings are adapted from IGN [BD TOPO®](https://www.data.gouv.fr/datasets/bd-topo-r) under the same licence.
- New Jersey buildings are adapted from [USA Structures](https://www.arcgis.com/home/item.html?id=0ec8512ad21e4bb987d7e848d14e7e24), Oak Ridge National Laboratory and FEMA Geospatial Response Office, under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [terrain credits](docs/Terrain.txt) for changes.
- New York scenery uses USGS 3DEP, the USDA-FPAC-BC Aerial Photography Field Office’s National Agriculture Imagery Program (2019), Census TIGER/Line roads (2025), NYC Open Data building footprints and OurAirports runway endpoints. See [credits and sources](docs/Terrain.txt).
- Night views adapt [Deep Star Maps 2020](https://svs.gsfc.nasa.gov/4851/) and the [CGI Moon Kit](https://svs.gsfc.nasa.gov/4720/) by Ernie Wright, NASA Scientific Visualization Studio. Lunar imagery from NASA/GSFC/Arizona State University. See [source credits and modifications](docs/Terrain.txt).
- The moving map uses [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) public-domain coastline data.
- Explore and both launch trailers feature “Rotation”, edited from music generated with [Eleven Music v2](https://elevenlabs.io/music-terms). The aircraft and cabin effects were synthesized for A380 Atlas.
- The interactive flight deck uses effects generated with [ElevenLabs Sound Effects v3](https://elevenlabs.io/sound-effects), edited and mixed for A380 Atlas. The cockpit audio file is part of the media covered by the artwork notice above.
- The earlier score “Positive Climb” was rendered with FluidSynth and [MuseScore General](docs/MuseScore-General.txt).
- The [reference register](SOURCES.md) and [seatback display sources](viewer/skyway/inflight/References.md) document the drawings and photographs used for the reconstruction. Those references retain their own terms.

## Software dependencies

The web viewer uses Three.js, meshoptimizer and fflate. The virtual boarding passes use uqr to create QR codes locally. The GitHub mark comes from [Primer Octicons](docs/Octicons.txt). The web build includes its license and the [library notices](docs/Third-party-notices.txt). Other dependencies retain their respective licenses.
