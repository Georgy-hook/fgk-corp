"""A single standard PBR material, embedded PNGs, normals and UVs, no extensions or web-only attributes."""

import json
import struct

import numpy as np


def chunk(kind, data, pad):
    padded = data + pad * (-len(data) % 4)
    return struct.pack("<I4s", len(padded), kind) + padded


class Buffer:
    def __init__(self):
        self.data = bytearray()
        self.views = []
        self.accessors = []

    def view(self, data, target=None):
        self.data.extend(b"\x00" * (-len(self.data) % 4))
        row = {"buffer": 0, "byteOffset": len(self.data), "byteLength": len(data)}
        if target:
            row["target"] = target
        self.views.append(row)
        self.data.extend(data)
        return len(self.views) - 1

    def attribute(self, value, kind, bounds=False):
        index = kind == "SCALAR"
        value = np.ascontiguousarray(value, dtype="<u2" if index else "<f4")
        row = {
            "bufferView": self.view(value.tobytes(), 34963 if index else 34962),
            "count": len(value),
            "type": kind,
            "componentType": 5123 if index else 5126,
        }
        if bounds:
            row.update(min=value.min(axis=0).tolist(), max=value.max(axis=0).tolist())
        self.accessors.append(row)
        return len(self.accessors) - 1


def facing_front(v):
    return np.stack((v[:, 2], v[:, 1], -v[:, 0]), axis=1)


def mesh_attributes(part, origin):
    # Texture seams and sharp edges can share neither a normal nor a UV.
    xyz = facing_front(part.vertices - origin)[part.faces].reshape(-1, 3)
    normal = facing_front(part.corner_normals.reshape(-1, 3))
    uv = part.uv[part.uv_faces].reshape(-1, 2)
    rows, indices = np.unique(
        np.hstack((xyz, normal, uv)).astype("<f4"), axis=0, return_inverse=True
    )
    if len(rows) > 65535 or not np.isfinite(rows).all():
        raise ValueError(f"{part.name}: invalid or oversized native primitive")
    if not np.allclose(np.linalg.norm(rows[:, 3:6], axis=1), 1, atol=1e-4):
        raise ValueError(f"{part.name}: invalid surface normal")
    return rows, indices.reshape(-1)


def write_glb(parts, origin, albedo, physical, path):
    buf = Buffer()
    meshes, nodes = [], []
    for part in parts:
        rows, indices = mesh_attributes(part, origin)
        attributes = {
            "POSITION": buf.attribute(rows[:, :3], "VEC3", bounds=True),
            "NORMAL": buf.attribute(rows[:, 3:6], "VEC3"),
            "TEXCOORD_0": buf.attribute(rows[:, 6:], "VEC2"),
        }
        nodes.append({"name": part.name, "mesh": len(meshes)})
        meshes.append(
            {
                "name": part.name,
                "primitives": [
                    {
                        "indices": buf.attribute(indices, "SCALAR"),
                        "attributes": attributes,
                        "material": 0,
                    }
                ],
            }
        )
    images = [
        {"bufferView": buf.view(data), "mimeType": "image/png", "name": name}
        for name, data in [("Livery", albedo), ("Finish", physical)]
    ]
    material = {
        "name": "Exhibit",
        "pbrMetallicRoughness": {
            "baseColorTexture": {"index": 0},
            "metallicRoughnessTexture": {"index": 1},
            "roughnessFactor": 1,
            "metallicFactor": 1,
        },
    }
    scene = {
        "asset": {"version": "2.0", "generator": "FGK tabletop"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": [material],
        "images": images,
        "textures": [{"source": 0}, {"source": 1}],
        "buffers": [{"byteLength": len(buf.data)}],
        "bufferViews": buf.views,
        "accessors": buf.accessors,
    }
    text = json.dumps(scene, separators=(",", ":")).encode()
    payload = chunk(b"JSON", text, b" ") + chunk(b"BIN\x00", buf.data, b"\x00")
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(payload)) + payload)
    if path.stat().st_size > 10_000_000:
        raise ValueError(f"{path}: over the Scene Viewer recommended size")
