# gdal-util

GeoTIFF to JSON elevation grid converter.

## Overview

Single-file Python utility (`gdal_util.py`) that reads a GeoTIFF elevation file (e.g. SRTM DEM), optionally crops it, reprojects to WGS84 if needed, resamples to a configurable grid size, and writes the result as a JSON file with a 2D elevation array.

## Dependencies

- Python 3.10+
- `rasterio` (bundles its own GDAL — no system GDAL install required)
- `numpy`

No virtualenv or requirements file. Run via `uv`:

```
uv run --with rasterio --with numpy -- python3 gdal_util.py ...
```

## Usage

```
python3 gdal_util.py <input.tif> <output.json> [--grid-size N] [--bbox W S E N]
```

- `--grid-size N` — Target NxN grid size (default: 128)
- `--bbox W S E N` — Crop to bounding box in WGS84 lon/lat before resampling

### Examples

```bash
# Full extent, 128x128 grid
uv run --with rasterio --with numpy -- python3 gdal_util.py n49_e018_1arc_v3.tif output.json

# Cropped to a sub-region, 64x64 grid
uv run --with rasterio --with numpy -- python3 gdal_util.py n49_e018_1arc_v3.tif output_crop.json \
  --bbox 18.2 49.2 18.8 49.8 --grid-size 64
```

## Output format

```json
{
  "grid_size": 128,
  "resolution_m": 571.7,
  "elevation_data": [[800, 805, 810, ...], ...]
}
```

- `resolution_m` — approximate ground resolution per pixel in meters (computed from pixel degrees and center latitude)
- `elevation_data` — 2D array of integer elevation values (meters), row-major, NoData replaced with 0

## Test data

`n49_e018_1arc_v3.tif` — SRTM 1 arc-second DEM tile covering N49–N50, E18–E19 (3601x3601 px, EPSG:4326, elevation 173–1652m).
