"""The two intentional GLB contracts: the historical atelier palette and the float master."""

from array import array
import gzip
from hashlib import sha256
import json
from math import cos, inf, pi, sin
import struct
import sys


def reference(path):
    with gzip.open(path, 'rb') as stream:
        raw = stream.read(68_000_001)
    if sha256(raw).hexdigest() != 'd94f498e6d56b1a9455e478d56ec3d875bde779e09dcba77cbbca877f4b3fcf6':
        raise ValueError('Expected the original, unquantized museum scene')
    end = 20 + struct.unpack_from('<I', raw, 12)[0]
    doc = json.loads(raw[20:end])
    # Preserve the exact sparse support survey used for framing before repacking.
    axes = [(cos(a*pi/4), h, sin(a*pi/4)) for a in range(8) for h in (-1, 0, 1)]
    axes.extend([(0, 1, 0), (0, -1, 0)])
    clouds = {}
    for node in doc['nodes']:
        best = [-inf] * len(axes)
        points = [None] * len(axes)
        for primitive in doc['meshes'][node['mesh']]['primitives']:
            a = doc['accessors'][primitive['attributes']['POSITION']]
            view = doc['bufferViews'][a['bufferView']]
            start = end + 8 + view['byteOffset']
            for i in range(0, a['count'], (a['count'] + 4999) // 5000):
                point = struct.unpack_from('<3f', raw, start + i * view['byteStride'])
                x, y, z = point
                for j, (u, h, w) in enumerate(axes):
                    dot = x*u + y*h + z*w
                    if dot > best[j]:
                        best[j], points[j] = dot, point
        clouds[node['name']] = points
    return doc, clouds


class Primitive:
    def __init__(self):
        self.data = bytearray()
        self.indices = array('I')
        self.unique = {}
        self.bounds = [[inf] * 3, [-inf] * 3]

    def vertex(self, p, n):
        # CAD millimetres (aft, starboard, up) -> right-handed metres (aft, up, port).
        key = struct.pack('<6f', p.x*.001, p.z*.001, -p.y*.001, n.x, n.z, -n.y)
        i = self.unique.get(key)
        if i is None:
            i = self.unique[key] = len(self.unique)
            self.data.extend(key)
            for k, v in enumerate(struct.unpack_from('<3f', key)):
                self.bounds[0][k] = min(self.bounds[0][k], v)
                self.bounds[1][k] = max(self.bounds[1][k], v)
        self.indices.append(i)


class Master:
    def __init__(self, original):
        self.data = bytearray()
        self.doc = dict(asset={'version': '2.0', 'generator': 'Buran / trimmed CAD finishes v1'},
                        scene=0, scenes=[{'nodes': []}], nodes=[], meshes=[], materials=original['materials'],
                        bufferViews=[], accessors=[])
        self.palette = {m['name']: i for i, m in enumerate(original['materials'])}

    def view(self, data, target, **extra):
        self.data.extend(b'\0' * (-len(self.data) % 4))
        entries = self.doc['bufferViews']
        entries.append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(data), target=target, **extra))
        self.data.extend(data)
        return len(entries) - 1

    def accessor(self, view, typ, count, kind, **extra):
        entries = self.doc['accessors']
        entries.append(dict(bufferView=view, componentType=typ, count=count, type=kind, **extra))
        return len(entries) - 1

    def part(self, name, label, buckets, cloud):
        primitives = []
        for (color, paintable), b in buckets.items():
            count = len(b.unique)
            v = self.view(b.data, 34962, byteStride=24)
            p = self.accessor(v, 5126, count, 'VEC3', min=b.bounds[0], max=b.bounds[1])
            n = self.accessor(v, 5126, count, 'VEC3', byteOffset=12)
            indices = array('H', b.indices) if count <= 65535 else b.indices
            if sys.byteorder != 'little':
                indices.byteswap()
            i = self.accessor(self.view(indices.tobytes(), 34963), 5123 if count <= 65535 else 5125,
                              len(indices), 'SCALAR')
            primitives.append(dict(attributes={'POSITION': p, 'NORMAL': n}, indices=i, mode=4,
                                   material=self.palette[color], extras={'buranPaintable': paintable}))
        node = len(self.doc['nodes'])
        self.doc['nodes'].append(dict(name=name, mesh=node, extras={'buranSupportPoints': cloud}))
        self.doc['meshes'].append(dict(name=label, primitives=primitives))
        self.doc['scenes'][0]['nodes'].append(node)

    def write(self, path):
        self.doc['buffers'] = [{'byteLength': len(self.data)}]
        meta = json.dumps(self.doc, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()
        meta += b' ' * (-len(meta) % 4)
        self.data.extend(b'\0' * (-len(self.data) % 4))
        with path.open('wb') as f:
            f.write(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(meta) + len(self.data), len(meta), b'JSON'))
            f.write(meta)
            f.write(struct.pack('<I4s', len(self.data), b'BIN\0'))
            f.write(self.data)
