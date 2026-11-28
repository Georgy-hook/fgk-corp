"""Partition triangles at real paint planes. Nothing is projected, layered or offset."""

from collections import defaultdict


UNIT = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))


def halfspace(poly, distances):
    """Split a convex polygon represented in original triangle barycentrics."""
    high = []
    low = []
    a, da = poly[-1], distances[-1]
    for b, db in zip(poly, distances):
        if da * db < 0.:
            t = da / (da - db)
            mid = tuple(v + (w - v) * t for v, w in zip(a, b))
            high.append(mid)
            low.append(mid)
        if db >= 0.:
            high.append(b)
        if db <= 0.:
            low.append(b)
        a, da = b, db
    return high, low


def partition(points, base, regions):
    """Regions are ordered coats, each bounded by intersecting positive half-spaces."""
    pieces = [(base, UNIT)]
    for color, planes in regions:
        if color == base and len(pieces) == 1 and pieces[0][0] == base:
            continue
        distances = [tuple(a*p.x + b*p.y + c*p.z + d for p in points) for a, b, c, d in planes]
        if any(max(ds) < 1.e-9 and min(ds) < -1.e-9 for ds in distances):
            continue
        clipped = []
        for old, poly in pieces:
            if old == color:
                clipped.append((old, poly))
                continue
            inside = poly
            outside = []
            for ds in distances:
                vals = [sum(w*x for w, x in zip(v, ds)) for v in inside]
                vals = [0. if abs(x) <= 1.e-9 else x for x in vals]
                if min(vals) >= 0.:
                    continue
                if max(vals) <= 0.:
                    inside = []
                    break
                inside, rest = halfspace(inside, vals)
                outside.append(rest)
            if inside:
                clipped.extend((old, rest) for rest in outside)
                clipped.append((color, inside))
            else:
                clipped.append((old, poly))
        pieces = clipped
    if len(pieces) < 2:
        return pieces
    # A later plane can end on an EARLIER plane inside the same source
    # triangle (e.g. a stripe's square end). Split both polygons there too,
    # not only the coedges between different source triangles.
    vertices = set(v for _, poly in pieces for v in poly)
    result = []
    for color, poly in pieces:
        rim = []
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            rim.append(a)
            delta = [y-x for x, y in zip(a, b)]
            k = max(range(3), key=lambda j: abs(delta[j]))
            if abs(delta[k]) <= 1.e-10:
                continue
            inside = []
            for q in vertices:
                t = (q[k] - a[k]) / delta[k]
                if 1.e-10 < t < 1.-1.e-10 and all(abs(x+t*d-y) < 1.e-10 for x, d, y in zip(a, delta, q)):
                    inside.append((t, q))
            rim.extend(q for _, q in sorted(inside))
        result.append((color, rim))
    return result


class Coedges:
    """An intersection on an original edge belongs to the adjoining face too.

    Without this pass a point on a straight edge can become a T-junction after
    16-bit quantization. Keep hard normal seams while sharing the position.
    """

    def __init__(self):
        self.edges = defaultdict(set)

    @staticmethod
    def edge(ids, zero):
        a, b = (k for k in range(3) if k != zero)
        if ids[b] < ids[a]:
            a, b = b, a
        return (ids[a], ids[b]), a, b

    def record(self, ids, poly):
        for v in poly:
            if v.count(0.) != 1:
                continue
            key, _, b = self.edge(ids, v.index(0.))
            self.edges[key].add(round(v[b], 11))

    def conform(self, ids, poly):
        result = []
        for i, v in enumerate(poly):
            w = poly[(i + 1) % len(poly)]
            if v.count(0.) == 1:
                key, a, b = self.edge(ids, v.index(0.))
                # Canonicalize BOTH copies of a shared cut, not just newly
                # inserted ones. Preserve the native endpoints bit-for-bit.
                t = round(v[b], 11)
                point = [0.] * 3
                point[a], point[b] = 1.-t, t
                result.append(tuple(point))
            else:
                result.append(v)
            for zero in range(3):
                if v[zero] != 0. or w[zero] != 0.:
                    continue
                key, a, b = self.edge(ids, zero)
                cuts = self.edges.get(key)
                if not cuts:
                    continue
                low, high = sorted((v[b], w[b]))
                for t in sorted(cuts, reverse=v[b] > w[b]):
                    if low + 1.e-10 < t < high - 1.e-10:
                        q = [0.] * 3
                        q[a], q[b] = 1. - t, t
                        result.append(tuple(q))
        return result
