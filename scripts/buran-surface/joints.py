"""Close the web miniature's four window joints on the actual curved crown.

The printed part has 0.09-mm rectangular paint lands. Those rectangles end
past the adjoining hood rails and, on the outer joint, miss the side light.
Restore only those four cuts; keep all six originals for the glass and seats.
"""

import Part
from FreeCAD import Vector as V


LIGHTS = (((34.15, 1.04), (37.89, 8.99), (44.75, 7.82), (44.10, 2.65)),
          ((38.24, 9.31), (42.25, 15.93), (48.84, 11.45), (45.04, 8.17)),
          ((42.66, 16.21), (51.64, 17.15), (54.15, 12.78), (49.20, 11.82)))


def shoulders(points, side, floor, crown):
    n = floor.normalAt(0., 0.)
    d = n.dot(floor.CenterOfMass + n*.26)
    corners = []
    for x, y in points:
        y *= side
        corners.append(V(x, y, (d - n.x*x - n.y*y)/n.z))

    def visible(p):
        # Follow the *pane* normal. Vertical projection misses the third
        # opening. It is the intersection with the OUTER skin that is visible,
        # not the curve 0.09 mm below it at the bottom of the engraving.
        hits = crown.section(Part.makeLine(p - .8*n, p + 4*n)).Vertexes
        return max((v.Point for v in hits), key=lambda q: q.z)

    def end(i, along, away):
        p = corners[i]
        u = corners[along] - p
        v = corners[away] - p
        u.normalize()
        v.normalize()
        # Carry the connector under the already empty rounded corner. Its
        # transverse end is inside both tangent half-planes, never a visible
        # ridge on the adjoining hood. Leave the screw beds and glass alone.
        cap = [visible(p + .09*v)]
        if points == LIGHTS[-1] and i == 3:
            # The steep side light's inboard upper corner is the exception:
            # meet its actual upper rail past the .55-mm corner round before
            # diving inside, instead of crossing the nearly vertical round.
            cap.append(visible(p + .75*u + .02*v))
        cap.append(visible(p + 1.15*u + .38*v))
        return cap

    return [end(0, 1, 3), end(1, 0, 2), end(2, 3, 1), end(3, 2, 0)]


def bridge(a, b, below):
    polygon = [*reversed(a[1]), *b[0], *reversed(b[3]), *a[2]]
    footprint = [V(p.x, p.y, 28.) for p in polygon]
    column = Part.Face(Part.makePolygon(footprint + footprint[:1])).extrude(V(0., 0., 16.))
    return column.cut(below)


def between_panes(archive, shape, faces, colors, floors, pockets):
    crown = archive.shape('NoseBlank')
    below = crown.copy()
    below.translate(V(0., 0., -.09))
    surrounds = [f for f, c in zip(faces, colors) if c == '#454b4d' and len(f.Wires) > 10]
    if len(surrounds) != 6:
        raise ValueError('Expected six perforated frame lands')

    bridges = []
    setbacks = []
    for side in (-1, 1):
        def cheek(group):
            return sorted((f for f in group if side*f.CenterOfMass.y > 0.), key=lambda f: f.CenterOfMass.x)

        panes = cheek(floors)
        corners = [shoulders(q, side, f, crown) for q, f in zip(LIGHTS, panes)]
        bridges.extend(bridge(a, b, below) for a, b in zip(corners, corners[1:]))
        # At the far light two lapped panels project into the outer gasket:
        # a disconnected dark hook. Set just their edges back by 0.29 mm;
        # stop on the actual crown, leave the other sheets, glass/screws intact.
        rim = cheek(surrounds)[-1].OuterWire
        reveal, = rim.makeOffset2D(.29).Wires
        lip = Part.Face(reveal).extrude(panes[-1].normalAt(0., 0.)*4.5)
        setbacks.append(lip.cut(crown))

    before_glazing = archive.shape('NoseOp06')
    old = [archive.shape(f'NoseOp07Tool{j:02d}') for j in range(7, 11)]
    repair = before_glazing.common(Part.makeCompound(old)).cut(pockets)
    if len(repair.Solids) != 4:
        raise ValueError('Rectangular bridge cuts did not isolate four removable lands')
    new_shape = shape.fuse(repair.Solids, 1.e-7).cut(bridges + setbacks, 1.e-7)
    if len(new_shape.Solids) != 1 or len(new_shape.Shells) != 1 or not new_shape.isValid():
        raise ValueError('The local finish derivation must remain one valid exterior solid')
    return new_shape, bridges


def inherited_colors(faces, colors, new_faces):
    # OCCT preserves untouched subshape identity. For a newly trimmed top
    # sheet, read its actual original surface under an interior sample. Fresh
    # crown/clearance faces default to shell; Canopy owns the new bridge beds.
    known = {f.hashCode(): c for f, c in zip(faces, colors)}
    sheets = [(f, f.BoundBox, c) for f, c in zip(faces, colors)
              if c in ('#dfdfd9', '#e9e8e2', '#e2e2de', '#eeede8', '#e5e5e0')]
    result = []
    for face in new_faces:
        color = known.get(face.hashCode())
        if color is None:
            p = face.CenterOfMass
            if not (28. < p.x < 62. and p.z > 27.5):
                raise ValueError('A non-cockpit face changed in the bridge operation')
            verts, tris = face.tessellate(.045)
            tri = max(tris, key=lambda t: (verts[t[1]]-verts[t[0]]).cross(verts[t[2]]-verts[t[0]]).Length)
            center = sum((verts[k] for k in tri), V())/3
            s = face.Surface
            q = s.value(*s.parameter(center))
            point = Part.Vertex(q)
            color = next((c for f, box, c in sheets if box.isInside(q)
                          and f.distToShape(point)[0] < 1.e-5), '#edece7')
        result.append(color)
    return result
