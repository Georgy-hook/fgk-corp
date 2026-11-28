"""Bake the corrected high-resolution surface onto the mobile UVs; never infer paint from brightness."""

from io import BytesIO

import igl
import numpy as np
from PIL import Image
from scipy import ndimage

VARIANTS = {"museum": "#edece7", "sand": "#c8a578", "grey": "#6c8190"}


def det(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def weights(a, b, c, sample):
    ab, ac, rel = b - a, c - a, sample - a
    signed_area = det(ab, ac)
    divisor = np.where(abs(signed_area) < 1e-15, 1, signed_area)
    wb, wc = det(rel, ac) / divisor, det(ab, rel) / divisor
    return np.stack((1 - wb - wc, wb, wc), axis=-1)


def raster(uv_triangles, extent):
    owner = np.full((extent, extent), -1, dtype="int32")
    for index, tri in enumerate(uv_triangles):
        x0, y0 = np.maximum(0, np.ceil(tri.min(0)).astype(int))
        x1, y1 = np.minimum(extent - 1, np.floor(tri.max(0)).astype(int))
        if x1 >= x0 and y1 >= y0:
            y, x = np.mgrid[y0 : y1 + 1, x0 : x1 + 1]
            inside = weights(*tri, np.stack((x, y), axis=-1)).min(axis=-1) >= -1e-6
            if inside.any():
                owner[y[inside], x[inside]] = index
                continue
        # A subpixel island still needs a real material for its mip-map gutter.
        x, y = np.clip(np.round(tri.mean(0)).astype(int), 0, extent - 1)
        if owner[y, x] < 0:
            owner[y, x] = index
    return owner


def bake(master, parts, size, supersample=2):
    extent = size * supersample
    samples = np.full((extent, extent), -1, dtype="int16")
    for part in parts:
        uv_tri = part.uv[part.uv_faces].astype("float64") * extent - 0.5
        ids = raster(uv_tri, extent)
        y, x = np.where(ids >= 0)
        src = master.surface(part.name)
        tree = igl.AABB()
        tree.init(src.positions, src.faces)
        errors = []
        for offset in range(0, len(x), 65536):
            sx, sy = x[offset : offset + 65536], y[offset : offset + 65536]
            faces = ids[sy, sx]
            a, b, c = uv_tri[faces].transpose(1, 0, 2)
            w = weights(a, b, c, np.stack((sx, sy), axis=-1)).clip(0, 1)
            w /= w.sum(axis=1, keepdims=True)
            xyz = np.einsum("ij,ijk->ik", w, part.vertices[part.faces[faces]])
            distance, high_face, _ = tree.squared_distance(src.positions, src.faces, xyz)
            samples[sy, sx] = src.finish[high_face]
            errors.extend(np.sqrt(np.maximum(distance[::32], 0)) * 1000)
        print(
            f"Baked {part.name}: {len(x)} texel samples; distance p95 {np.percentile(errors, 95):.4f} mm",
            flush=True,
        )
    # Extend each island into its gutter before making filtered 2048px textures.
    nearest = ndimage.distance_transform_edt(
        samples < 0, return_distances=False, return_indices=True
    )
    return samples[tuple(nearest)]


def linear(rgb):
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def srgb(rgb):
    c = np.clip(rgb, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def palette(materials, variant):
    colors, physical = [], []
    tint = linear(np.frombuffer(bytes.fromhex(VARIANTS[variant][1:]), dtype="uint8") / 255.0)
    for material in materials:
        pbr = material["pbrMetallicRoughness"]
        base = np.array(pbr["baseColorFactor"][:3])
        fixed = [1, pbr.get("roughnessFactor", 1), pbr.get("metallicFactor", 1)]
        for paintable in (False, True):
            color = base * tint * 1.15 if paintable and variant != "museum" else base
            colors.append(srgb(color))
            physical.append(fixed)
    return tuple(
        np.round(np.clip(table, 0, 1) * 255).astype("uint8") for table in (colors, physical)
    )


def texture(samples, table, size):
    image = Image.fromarray(table[samples]).resize((size, size), Image.Resampling.BOX)
    result = BytesIO()
    image.save(result, format="PNG", compress_level=9)
    return result.getvalue()
