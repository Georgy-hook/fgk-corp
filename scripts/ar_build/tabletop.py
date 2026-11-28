"""Simplify each corrected part independently, then unwrap the assembled tabletop model."""

import os
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path

import igl
import numpy as np
import xatlas

TARGET = {
    "Nose": 14800,
    "Bay": 14500,
    "Aft": 17000,
    "Stern": 4100,
    "LowerFlap": 1000,
    "BayDoorPort": 3000,
    "BayDoorStarboard": 3000,
    "WingPort": 5100,
    "WingStarboard": 5100,
    "Fin": 2200,
    "BrakePortUpper": 650,
    "BrakePortLower": 650,
    "BrakeStarboardUpper": 650,
    "BrakeStarboardLower": 650,
    "GearFront": 3000,
    "BogiePort": 4300,
    "BogieStarboard": 4300,
    "Plinth": 3400,
}


@dataclass
class Part:
    name: str
    vertices: np.ndarray
    faces: np.ndarray
    corner_normals: np.ndarray
    uv: np.ndarray | None = None
    uv_faces: np.ndarray | None = None


def make_part(master, name):
    surface = master.surface(name)
    # Join coincident positions (1 nm), not the finishes. The latter are baked from the untouched master.
    assembled, lookup = np.unique(np.round(surface.positions, 9), axis=0, return_inverse=True)
    faces = lookup.reshape(-1)[surface.faces]
    triangles = assembled[faces]
    areas = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    faces = faces[np.sum(areas * areas, axis=1) > 1e-32]
    data = (
        struct.pack("<II", len(assembled), len(faces))
        + assembled.astype("<f4").tobytes()
        + faces.astype("<u4").tobytes()
    )
    result = subprocess.run(
        [
            "node",
            Path(__file__).with_name("reduce.mjs"),
            os.environ["MESHOPT_DIR"],
            str(TARGET[name]),
        ],
        input=data,
        stdout=subprocess.PIPE,
        check=True,
    )
    used, compact = np.unique(np.frombuffer(result.stdout, "<u4"), return_inverse=True)
    reduced = np.ascontiguousarray(assembled[used])
    facets = np.ascontiguousarray(compact.reshape(-1, 3), dtype="int64")
    normals = igl.per_corner_normals(reduced, facets, 34).reshape(-1, 3, 3)
    return Part(name, reduced, facets, normals)


def collapsed_charts(uv, faces):
    ab, ac = (uv[faces[:, i]].astype("float64") - uv[faces[:, 0]] for i in (1, 2))
    return np.flatnonzero(abs(ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]) < 1e-18)


def chart_slivers(parts, resolution):
    # A clipping plane occasionally makes a facet too slender for xatlas. Keep the physical
    # triangle and bake its actual surface into an individual UV triangle with a small gutter.
    missing = [collapsed_charts(p.uv, p.uv_faces) for p in parts]
    count = sum(len(indices) for indices in missing)
    if not count:
        return
    cell = 16
    per_row = resolution // cell
    strip = cell * ((count + per_row - 1) // per_row)
    if strip > resolution // 16:
        raise ValueError("Too many missing charts: inspect the parameterization units")
    cursor = 0
    island = np.array([[3, 3], [13, 3], [3, 13]], dtype="float32")
    for part, face_ids in zip(parts, missing):
        part.uv[:, 1] *= (resolution - strip) / resolution
        extra = []
        for i, face_id in enumerate(face_ids):
            left, top = (cursor % per_row) * cell, resolution - strip + (cursor // per_row) * cell
            extra.append((island + [left, top]) / resolution)
            part.uv_faces[face_id] = len(part.uv) + 3 * i + np.arange(3)
            cursor += 1
        if extra:
            part.uv = np.vstack([part.uv, *extra]).astype("float32")
        if len(collapsed_charts(part.uv, part.uv_faces)):
            raise ValueError(f"{part.name}: failed to recover a missing texture chart")
    print(f"Baked individual charts for {count} sliver facets", flush=True)


def unwrap(parts, resolution):
    atlas = xatlas.Atlas()
    for part in parts:
        # xatlas uses absolute geometric tolerances. In metres it discards millimetre-scale
        # print facets as degenerate and maps them all to (0, 0), sampling unrelated paint.
        atlas.add_mesh((part.vertices * 1000.0).astype("float32"), part.faces.astype("uint32"))
    options = xatlas.PackOptions()
    options.resolution = resolution
    options.padding = 4
    chart = xatlas.ChartOptions()
    atlas.generate(chart, options)
    if atlas.atlas_count != 1:
        raise ValueError("Expected a single, portable texture atlas")
    for index, part in enumerate(parts):
        remap, faces, uv = atlas[index]
        # This table must refer to the same faces/corners as the closest-surface bake.
        if not np.array_equal(remap[faces], part.faces):
            raise ValueError(f"UV chart changed source face order: {part.name}")
        part.uv = uv.copy()
        part.uv_faces = faces.copy()
    chart_slivers(parts, resolution)
    print(f"UV atlas: {atlas.chart_count} islands, utilization {atlas.utilization!s}", flush=True)


def ground_transform(parts):
    # The orbiter's nose (source -X) faces +Z. The footprint is centred in X/Z, and Y=0 meets the table.
    vertices = np.vstack([part.vertices for part in parts])
    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
    origin = (lo + hi) * 0.5
    origin[1] = lo[1]
    if not np.allclose(hi - lo, [0.25508, 0.12552, 0.1666], atol=0.00035, rtol=0):
        raise ValueError(
            "Model must be the 1:144 exhibit on its stand, not an automatically fitted bounding cube"
        )
    return origin
