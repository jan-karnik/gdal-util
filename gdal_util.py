#!/usr/bin/env python3
"""Convert a GeoTIFF elevation file to a JSON file with a resampled 2D elevation grid."""

import argparse
import json
import math
import sys

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import calculate_default_transform, reproject


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert a GeoTIFF elevation file to a resampled JSON grid."
    )
    parser.add_argument("input", help="Input GeoTIFF file")
    parser.add_argument("output", help="Output JSON file")
    parser.add_argument(
        "--grid-size",
        type=int,
        default=128,
        help="Target grid size (default: 128)",
    )
    parser.add_argument(
        "--bbox",
        type=float,
        nargs=4,
        metavar=("W", "S", "E", "N"),
        help="Optional crop bounding box (lon/lat in WGS84)",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    with rasterio.open(args.input) as src:
        src_crs = src.crs
        src_transform = src.transform
        src_width = src.width
        src_height = src.height
        nodata = src.nodata

        # If not WGS84, compute a reprojection transform
        if src_crs and not src_crs.to_epsg() == 4326:
            dst_crs = rasterio.crs.CRS.from_epsg(4326)
            transform_4326, width_4326, height_4326 = calculate_default_transform(
                src_crs, dst_crs, src_width, src_height, *src.bounds
            )
            data = np.empty((height_4326, width_4326), dtype=np.float64)
            reproject(
                source=rasterio.band(src, 1),
                destination=data,
                src_transform=src_transform,
                src_crs=src_crs,
                dst_transform=transform_4326,
                dst_crs=dst_crs,
                resampling=Resampling.bilinear,
            )
            bounds = rasterio.transform.array_bounds(
                height_4326, width_4326, transform_4326
            )
            current_transform = transform_4326
            current_width = width_4326
            current_height = height_4326
        else:
            data = src.read(1).astype(np.float64)
            bounds = src.bounds
            current_transform = src_transform
            current_width = src_width
            current_height = src_height

    # Crop to bbox if provided
    if args.bbox:
        w, s, e, n = args.bbox
        # Compute pixel window from bounds
        col_off = int((w - current_transform.c) / current_transform.a)
        row_off = int((n - current_transform.f) / current_transform.e)
        col_end = int((e - current_transform.c) / current_transform.a)
        row_end = int((s - current_transform.f) / current_transform.e)

        col_off = max(0, min(col_off, current_width))
        col_end = max(0, min(col_end, current_width))
        row_off = max(0, min(row_off, current_height))
        row_end = max(0, min(row_end, current_height))

        if col_off > col_end:
            col_off, col_end = col_end, col_off
        if row_off > row_end:
            row_off, row_end = row_end, row_off

        data = data[row_off:row_end, col_off:col_end]
        bounds = (w, s, e, n)

    if data.size == 0:
        print("Error: resulting data is empty after crop.", file=sys.stderr)
        sys.exit(1)

    # Replace NoData with 0
    if nodata is not None:
        data[data == nodata] = 0

    # Resample to target grid size using rasterio.warp.reproject into memory
    grid = args.grid_size
    src_h, src_w = data.shape

    # Build transforms for the reproject call
    left, bottom, right, top = bounds
    src_resample_transform = rasterio.transform.from_bounds(
        left, bottom, right, top, src_w, src_h
    )
    dst_transform = rasterio.transform.from_bounds(
        left, bottom, right, top, grid, grid
    )

    resampled = np.empty((grid, grid), dtype=np.float64)
    reproject(
        source=data,
        destination=resampled,
        src_transform=src_resample_transform,
        src_crs=rasterio.crs.CRS.from_epsg(4326),
        dst_transform=dst_transform,
        dst_crs=rasterio.crs.CRS.from_epsg(4326),
        resampling=Resampling.bilinear,
    )

    # Replace any remaining NoData / NaN with 0
    resampled = np.nan_to_num(resampled, nan=0.0)

    # Compute approximate resolution in meters
    center_lat = (bottom + top) / 2.0
    pixel_deg_x = (right - left) / grid
    resolution_m = pixel_deg_x * 111320 * math.cos(math.radians(center_lat))

    # Round to integers
    elevation_ints = np.rint(resampled).astype(int).tolist()

    result = {
        "grid_size": grid,
        "resolution_m": round(resolution_m, 1),
        "elevation_data": elevation_ints,
    }

    with open(args.output, "w") as f:
        json.dump(result, f)

    print(
        f"Wrote {grid}x{grid} grid to {args.output} "
        f"(resolution ~{result['resolution_m']}m)"
    )


if __name__ == "__main__":
    main()
