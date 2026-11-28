"""Build the museum's web/AR float master offline using the FreeCAD Python interpreter.

Usage: python master.py Buran-VDNH.FCStd original.glb.gz semantic.glb
The full working model is not loaded: open the saved BReps and appearances read-only.
"""

import argparse
from collections import defaultdict
from pathlib import Path

import FreeCAD as App

from finish import Finishes, material
from glb import Master, Primitive, reference
from graphics import Coedges, UNIT, partition
from native import Archive
from wing import hinge_rails, upper_skin


def unit(v):
    length = v.Length
    return v / length if length > 1.e-13 else v


def analytical(face, surface, point):
    try:
        u, v = surface.parameter(point)
        return surface.value(u, v), unit(face.normalAt(u, v))
    except (ValueError, RuntimeError, ArithmeticError):
        return point, None


def bounds_of(points):
    return tuple((min(p[k] for p in points), max(p[k] for p in points)) for k in range(3))


def interpolate(weights, positions, normals):
    if weights in UNIT:
        i = UNIT.index(weights)
        return positions[i], normals[i]
    p = sum((pt*w for pt, w in zip(positions, weights)), App.Vector())
    n = sum((v*w for v, w in zip(normals, weights)), App.Vector())
    return p, unit(n)


def emit(bucket, poly, pts, normals):
    corners = [interpolate(w, pts, normals) for w in poly]
    if len(poly) == 3:
        for p, n in corners:
            bucket.vertex(p, n)
        return
    # A polygon can include new, collinear coedge samples; a fan from a rim
    # vertex would silently skip some of those. Keep every segment in the mesh.
    center = interpolate([sum(w)/len(poly) for w in zip(*poly)], pts, normals)
    for a, b in zip(corners, corners[1:] + corners[:1]):
        for p, n in (center, a, b):
            bucket.vertex(p, n)


def mesh_part(name, archive):
    faces, colors, mesh, canopy = archive.part(name)
    verts, triangles = mesh.Topology
    finishes = Finishes(name, canopy)
    rails = hinge_rails(verts) if name.startswith('Wing') else {}
    coedges = Coedges()
    split = {}
    plans = []
    for i, (face, color) in enumerate(zip(faces, colors)):
        ids = mesh.getSegment(i)
        if not ids:
            continue
        regions = []
        if rails and color == '#383b3c':
            points = [verts[j] for j in {k for ix in ids for k in triangles[ix]}]
            color = upper_skin(color, points, rails)
        # All other faces already have a physical CAD partition and stored
        # palette, from the recessed doors and markings down to individual tiles.
        if name in ('Nose', 'Aft', 'Stern', 'Fin'):
            a, b, c = (verts[k] for k in triangles[ids[len(ids)//2]])
            sample = (a+b+c)/3
            n = unit((b-a).cross(c-a))
            if name == 'Nose' and 31. < sample.x < 56. and sample.z > 28.:
                sample, on_face = analytical(face, face.Surface, sample)
                if on_face is not None and on_face.dot(n) > 0.:
                    n = on_face
            points = [verts[j] for j in {k for ix in ids for k in triangles[ix]}]
            color, regions = finishes.rules(face, color, sample, n, bounds_of(points))
        if regions:
            for ix in ids:
                tri = triangles[ix]
                polygons = partition([verts[k] for k in tri], color, regions)
                if polygons != [(color, UNIT)]:
                    split[ix] = polygons
                    for _, poly in polygons:
                        coedges.record(tri, poly)
        plans.append((face, ids, color))

    buckets = defaultdict(Primitive)
    for face, ids, base in plans:
        surface = face.Surface
        planar = surface.TypeId == 'Part::GeomPlane'
        normal_cache = {}
        for ix in ids:
            indices = triangles[ix]
            pts = [verts[k] for k in indices]
            normal = (pts[1]-pts[0]).cross(pts[2]-pts[0])
            if normal.Length < 1.e-11:
                continue
            normal = unit(normal)
            normals = [normal]*3
            if not planar:
                for j, k in enumerate(indices):
                    if k not in normal_cache:
                        normal_cache[k] = analytical(face, surface, pts[j])[1]
                    n = normal_cache[k]
                    if n is not None and n.dot(normal) > .05:
                        normals[j] = n
            for color, poly in split.get(ix, [(base, UNIT)]):
                if coedges.edges:
                    poly = coedges.conform(indices, poly)
                emit(buckets[material(name, color)], poly, pts, normals)
    if finishes.canopy:
        print('  glazing:', dict(finishes.canopy.tags), flush=True)
        if finishes.canopy.tags['glass'] != 6 or finishes.canopy.tags['surround'] != 6:
            raise ValueError('Missing or misidentified pane ring/floor')
    return buckets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('fcstd', 'original', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    archive = Archive(args.fcstd)
    original, clouds = reference(args.original)
    if len(archive.solids) != 18 or set(archive.solids) != set(clouds):
        raise ValueError('Assembly differs from the shipped 18-part scene')
    out = Master(original)
    for node in original['nodes']:
        name = node['name']
        print('=== ' + name, flush=True)
        buckets = mesh_part(name, archive)
        out.part(name, original['meshes'][node['mesh']]['name'], buckets, clouds[name])
        print(f'  {sum(len(b.indices)//3 for b in buckets.values()):,} triangles in {len(buckets)} finishes')
    out.write(args.output)


if __name__ == '__main__':
    main()
