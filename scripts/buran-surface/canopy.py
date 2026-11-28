"""Identify the real blind cuts, including their rounded corners. CAD coordinates in mm."""

from collections import Counter

from FreeCAD import Vector as V

from joints import LIGHTS, between_panes, inherited_colors


FRAME = '#454b4d'
GLASS = '#292e36'
SILLS = (.48, .54, .42)  # cad/cockpit.py:_pane


class Canopy:
    def __init__(self, archive, shape, colors):
        # The six floor planes give the in-situ poses: no replacement glazing,
        # bounding-box stencil, or re-fitting the plane to a screenshot.
        faces = shape.Faces
        floors = [f for f, c in zip(faces, colors) if c == GLASS]
        if len(floors) != 6:
            raise ValueError('Expected six actual window floors')
        self.pockets = []
        for i, (outline, width) in enumerate(zip(LIGHTS, SILLS)):
            a, b = outline[:2]
            for side in (-1, 1):
                j = len(self.pockets) + 1
                tool = archive.shape(f'NoseOp07Tool{j:02d}')
                nearby = [f for f in floors if side * f.CenterOfMass.y > 0.]
                floor = sorted(nearby, key=lambda f: f.CenterOfMass.x)[i]
                n = floor.normalAt(0., 0.)
                origin = floor.CenterOfMass + n * .26

                def lift(xy):
                    x, y = xy[0], side * xy[1]
                    return V(x, y, (n.dot(origin) - n.x*x - n.y*y) / n.z)

                rail = lift(a)
                toward = n.cross(lift(b) - rail)
                toward.normalize()
                if toward.dot(floor.CenterOfMass - rail) < 0.:
                    toward = -toward
                lip = (-toward.x, -toward.y, -toward.z, toward.dot(rail) + width - .32)
                self.pockets.append((tool, self.bounds(tool), n, origin, lip))
        self.shape, bridges = between_panes(archive, shape, faces, colors, floors, [v[0] for v in self.pockets])
        self.colors = inherited_colors(faces, colors, self.shape.Faces)
        for tool in bridges:
            self.pockets.append((tool, self.bounds(tool), None, None, None))
        self.tags = Counter()

    @staticmethod
    def bounds(tool):
        box = tool.BoundBox
        box.enlarge(.025)
        return box

    def finish(self, face, sample, normal, color):
        # Find which original cutter owns a trimmed surface. Test either side
        # of an analytical surface sample, not a distance to the pane's centre:
        # a curved skin or a lapped plate adjoining a pocket is NOT its frame.
        for tool, bbox, plane, origin, lip in self.pockets:
            if not bbox.isInside(sample):
                continue
            if not tool.isInside(sample + normal*.004, 1.e-6, True):
                continue
            if tool.isInside(sample - normal*.004, 1.e-6, True):
                continue
            if plane is None:
                self.tags['bridge'] += 1
                return FRAME, []
            h = (sample-origin).dot(plane)
            coplanar = face.Surface.TypeId == 'Part::GeomPlane' and normal.dot(plane) > .999999
            if coplanar and abs(h + .26) < .0001:
                self.tags['glass'] += 1
                return GLASS, []
            if coplanar and abs(h) < .0001:
                self.tags['surround'] += 1
                return FRAME, [('#697073', (lip,))]
            if coplanar and abs(h + .115) < .0001:
                # Recessed fastener seats, distinct from the frame and glass.
                self.tags['fastener'] += 1
                return '#343b3e', []
            self.tags['pocket wall'] += 1
            return FRAME, []
        # A classifier vote can land on an adjoining uncut crown face. Only
        # the actual cups and bridges above are allowed to carry frame paint.
        return ('#edece7' if color == FRAME else color), []
