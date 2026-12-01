# LDD Province Land-Use Shapefile Splitter (Browser PoC)

Self-contained browser proof-of-concept that splits one whole-province LDD land-use Shapefile ZIP (`LU_*.shp`) into one ZIP per district (*amphoe*) without cutting parcels or altering coordinates.

## Zero Third-Party Libraries / Browser APIs Used

- **No build step, no network requests, no third-party libraries** (so there are no library versions to pin).
- Implemented as plain classic scripts attached to `globalThis.C21` (works in both **Chrome 120+** and **Node 22**):
  - `DecompressionStream('deflate-raw')` and `CompressionStream('deflate-raw')`
  - `Blob`, `Response`, `DataView`, TypedArrays (`Uint8Array`, `Uint32Array`, `Int32Array`, `Float64Array`)
  - `TextDecoder` / `TextEncoder`, `performance.now()`
  - `URL.createObjectURL` (browser UI only, in `app.js`)

## Files

- `index.html` — UI and plain `<script src>` tags in dependency order (`app.js` last)
- `utm.js` — `C21.utm`: `.prj` parser (WGS 84 / UTM Zone 47N & 48N) and forward/inverse Transverse Mercator
- `zip.js` — `C21.zip`: minimal ZIP Central Directory reader (methods 0 & 8, ZIP64 detection, ASCII basename matching) and deterministic ZIP writer
- `shp.js` — `C21.shp`: Shapefile (`.shp` / `.shx`) reader and writer (Polygon types 5, 15, 25 and Null 0)
- `dbf.js` — `C21.dbf`: dBASE (`.dbf`) header reader and raw-record writer
- `geom.js` — `C21.geom`: point-on-surface scanline (with centroid fallback), ray-casting PIP with holes & bbox prefilter, and UTM nearest-boundary fallback
- `core.js` — `C21.core`: pure orchestration (`splitProvince`) with zero DOM dependencies
- `app.js` — DOM bindings, table rendering, upload-limit badges, and downloads
- `test/run_split_node.js` — Node 22 CommonJS CLI test harness

## How to Open in Chrome

1. Double-click `index.html` directly from disk (`file://`) in Chrome 120+ — **no flags and no local server required**.
2. Select:
   1. `green-area-backend/data/thailand_districts.json`
   2. The matching **province** from the dropdown
   3. One **LDD province ZIP** (30–130 MB supported) containing a single `LU_*.shp` layer
3. Click **Split by District**, inspect the per-district counts/upload limits, and use **Download ZIP** or **Download all**.

## Node 22 Test Harness

Run from the `c21-split-poc` folder:

```bash
node test/run_split_node.js <districts.json> "<Province EN>" <province.zip> <outdir>
```

Writes each non-empty district ZIP and `summary.json` into `<outdir>`, and prints a summary table to stdout.

## Limitations

- **No ZIP64** (detected and reported with an error).
- **CRS**: accepts only WGS 84 / UTM zone 47N (`32647`) or 48N (`32648`).
- **Geometry**: supports Polygon (5), PolygonZ (15), PolygonM (25), and Null (0) shapes; Null shapes are placed in `_NULL_`.
- **Main thread**: runs on the main thread (no Web Worker) and yields via `setTimeout(..., 0)` every 5,000 records.
- **Empty districts**: districts with 0 assigned records have `zipBytes: null` and are omitted from ZIP output.
