# Optional lossless lighting transfer

The packer reads the direct HTTP edition in `build/skyway/stream/Atlas/stream/`. Keep that directory intact as the source for both editions. Run at the repository root with the existing viewer dependencies available. The expensive encoding and exhaustive checks below ran on the Linux bake host.

```bash
scripts/rt/run-local env JOBS=4 node scripts/skyway_transfer/pack.mjs > qa/skyway/transfer/pack.log
scripts/rt/run-local node scripts/skyway_transfer/verify.mjs > qa/skyway/transfer/native.log
scripts/rt/run-local env LOCAL=1 node scripts/skyway_transfer/verify.mjs > qa/skyway/transfer/fallback.log
cmp qa/skyway/transfer/native.log qa/skyway/transfer/fallback.log
```

Create `qa/skyway/transfer/` before logging on a fresh checkout. The default packer concurrency is one. The full index is written after all groups finish. Copy the generated `build/skyway/transfer/Atlas/transfer/` directory, including its build-time index, to the machine bundling the viewer.

## Packaging

Use the original `streamPlugin()`, `adaptMain` and `adaptHTML` unchanged. The new plugin runs second. For a single-copy release the bundler in `viewer/skyway/` uses

```js
import {transferPlugin,omittedPaths} from './transfer/plugin.mjs'
const plugins=[streamPlugin(),transferPlugin({exclusive:true})]
const omit=omittedPaths() // Set of document-relative Atlas/stream/*.bin paths
```

- Exclude exactly the listed paths from the direct files copied **to the release**. Leave all other direct files, images and metadata in place.
- Include the corresponding `Atlas/transfer/*.bin` for every listed path. The file names match. The plugin embeds `index.json` in the inspector bundle, so the browser makes no mapping request.
- Publish the inspector and both trees together at a versioned location. Use long-lived immutable cache headers on versioned files, or validators if the URL can change in place. Serve `.bin` bytes unchanged as `application/octet-stream` without Content-Encoding. Serve over same-origin HTTP(S). Enable blob workers as for the original stream.
- For a dual build retain every direct packet and use `transferPlugin()`. In that build only, setting `window.LIGHT_TUNE.transfer=false` before startup bypasses the new format, and failed fetches or decodes retry with the direct file. Exclusive builds retry a failed fetch once and use the viewer’s normal error path. Omitting the plugin leaves the direct build unchanged.

The transform runs before the existing texture assembly inside the same bounded worker pool. The worker receives ownership of compressed buffers. Each packet restores directly into the original raw allocation. Without DecompressionStream the existing fflate dependency inflates chunks. No new runtime dependencies or persistent application caches are used.

- Detailed surfaces retain the original column table, depth high byte and normals. These form a stable order for nearby samples within 65,536-point tiles. The packer selects first differences per plane using sampled compressed costs. Three scratch arrays total 256 KiB for the inverse sort.
- Travel uses differences between corresponding samples in successive lighting frames.
- Cabin fields store color differences against green. Large green volumes also use spatial differences. Related cabin and bed variants fetch a shared field and a compressed byte difference concurrently. The worker applies each decoded chunk to the shared field in place. A cold variant uses both files only when their combined size stays within its direct payload. Where sharing would cost more, the packer evaluates a standalone file. Standalone replacements must save more than 8%.

## Verification

Run the following on the Mac at the repository root. The fixture blocks every omitted file in exclusive mode. It bundles the original viewer interface, routes every request through Playwright, and compares SHA-256 of the settled canvas output with the direct build on the same engine. No server is started.

```bash
for mode in direct exclusive; do
  MODE=$mode REPORT=viewer node viewer/skyway/transfer/check.mjs 02-01 10-01 sit/71A 25-21
  MODE=$mode REPORT=variants node viewer/skyway/transfer/check.mjs sit/71A sit/71A/24-01 sit/71A/25-01 bed/10A bed/10A/24-01 bed/10A/25-01
  MODE=$mode REPORT=machines node viewer/skyway/transfer/check.mjs 48-01 44-01 37-01 39-04
  MODE=$mode REPORT=gear node viewer/skyway/transfer/check.mjs 43-01 50-01
done
for mode in direct exclusive dual missing corrupt off; do
  MODE=$mode PACKETS=1 REPORT=packets node viewer/skyway/transfer/check.mjs cabin-24 cabin-detail-25-30 exhibit-detail-02
done
```

Use `CHROME=1` for Chromium. Use `LOCAL=1` to disable both workers and native decompression. With `PACKETS=1`, the reported times cover worker dispatch, inflate and inverse transforms after fetch, excluding digest computation. The Linux benchmark for a fresh Node process per input is

```bash
scripts/rt/run-local python scripts/skyway_transfer/bench.py cabin-01 cabin-24 cabin-25 cabin-detail-01-30 cabin-detail-24-30 cabin-detail-25-30 travel-light exhibit-detail-02 exhibit-detail-48-e2 exhibit-detail-10
```

## Measurements on the 5.2.1 Light data

Both native and fallback checks compared all 4,383,948,622 restored bytes with the original zlib input. The output SHA-256 logs matched. The copied Mac files also matched all 393 recorded wire hashes. Direct assets outside these groups are unchanged.

| Replacements | Files | Direct MB | Cold MB | Stored MB |
| --- | ---: | ---: | ---: | ---: |
| Detailed exhibits | 33 | 837.84 | 697.86 | 697.86 |
| Gear travel | 1 | 32.61 | 21.45 | 21.45 |
| Cabin volumes | 9 | 86.05 | 73.98 | 43.93 |
| Cabin tiles | 350 | 549.53 | 460.13 | 284.17 |
| Total | 393 | 1,506.03 | 1,253.41 | 1,047.41 |

Cold MB counts every base again for each variant. Stored MB counts each file once. A single-copy build saves 458,624,581 asset bytes before the inspector script increase of about 31 KB. For example, cabin 24 uses 10.76 MB cold and a 1.26 MB patch with the base cached. Cabin 25 uses 11.62 MB cold or a 2.12 MB patch. HTTP caching depends on the host and available browser storage. Playwright routing disables HTTP caching, so warm figures are calculated from the exact file sizes.

Median of three direct and three exclusive runs on the M5 Pro, Playwright WebKit with a 390 × 844 touch viewport. Each run opened the four views in order. Interactive and settled times are milliseconds from navigation. Peak RSS sums Playwright WebContent and GPU processes sampled every 100 ms within each view, including state retained from earlier views. These desktop measurements can include shared pages and cannot establish a physical phone memory limit.

| View | Interactive direct → exclusive | Settled direct → exclusive | Peak RSS MB direct → exclusive |
| --- | ---: | ---: | ---: |
| 02-01 | 567 → 550 | 1470 → 1461 | 1745 → 1532 |
| 10-01 | 54 → 64 | 686 → 715 | 2025 → 1788 |
| sit/71A | 503 → 510 | 1225 → 1250 | 2857 → 2662 |
| 25-21 | 262 → 286 | 852 → 886 | 2954 → 2902 |

The flight view 25-21 used only unchanged assets. The fixture imposes no network speed cap. Worker-only decode in one WebKit run took 88 → 151 ms on exhibit 02, 129 → 163 ms on 48-e2, 67 → 88 ms on 10, 136 → 132 ms on travel and 51 → 84 ms on cabin 24. Added decode time can outweigh the bandwidth savings on fast local networks. The plugin leaves the first interactive preview and all camera and lighting selection logic unchanged.

WebKit settled canvas hashes matched the direct viewer on all four views above, the six upright/bed variants in the commands, 48-01, 44-01, 37-01, 39-04, 43-01 and 50-01. Chromium matched its own direct run on the four-view route. The six cabin views requested 185.54 → 122.51 MB of distinct URLs including unchanged assets. That is a cache opportunity, computed by counting each requested URL once. WebKit also matched direct raw hashes with workers and native decompression disabled, and in dual builds with missing responses, corrupt responses or the transfer opt-out.
