"""Read the unquantized semantic master. AR does not reuse WebGL-only vertex colors or decode transforms."""

import json
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Surface:
    positions: np.ndarray
    faces: np.ndarray
    finish: np.ndarray


class Master:
    def __init__(self, path):
        raw = Path(path).read_bytes()
        magic, version, size, json_size, kind = struct.unpack_from("<4sIIII", raw)
        if (magic, version, size, kind) != (b"glTF", 2, len(raw), 0x4E4F534A):
            raise ValueError("Expected a self-contained GLB 2.0 semantic master")
        self.doc = json.loads(raw[20 : 20 + json_size])
        self.bin = memoryview(raw)[28 + json_size :]
        nodes = self.doc["nodes"]
        if len(nodes) != 18 or any(
            set(n) & {"matrix", "rotation", "translation", "scale"} for n in nodes
        ):
            raise ValueError("Expected the eighteen named parts in assembled world coordinates")
        self.meshes = {n["name"]: self.doc["meshes"][n["mesh"]] for n in nodes}
        self.materials = self.doc["materials"]

    def read(self, index):
        accessor = self.doc["accessors"][index]
        view = self.doc["bufferViews"][accessor["bufferView"]]
        dtype = np.dtype({5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]])
        width = {"VEC3": 3, "SCALAR": 1}[accessor["type"]]
        offset = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
        return np.ndarray(
            (accessor["count"], width),
            dtype=dtype,
            buffer=self.bin,
            offset=offset,
            strides=(view.get("byteStride", dtype.itemsize * width), dtype.itemsize),
        )

    def surface(self, name):
        positions, indices, finishes = [], [], []
        offset = 0
        for primitive in self.meshes[name]["primitives"]:
            xyz = self.read(primitive["attributes"]["POSITION"])
            if xyz.dtype != np.dtype("<f4"):
                raise ValueError("Use the semantic master, not the packed WebGL scene")
            triangles = self.read(primitive["indices"]).astype("int64").reshape(-1, 3)
            positions.append(xyz)
            indices.append(triangles + offset)
            paintable = primitive.get("extras", {}).get("buranPaintable")
            if not isinstance(paintable, bool):
                raise TypeError(f"{name}: missing explicit paint mask on the semantic master")
            code = 2 * primitive["material"] + int(paintable)
            finishes.append(np.full(len(triangles), code, dtype="int32"))
            offset += len(xyz)
        return Surface(
            np.vstack(positions).astype("float64"),
            np.vstack(indices),
            np.concatenate(finishes),
        )
