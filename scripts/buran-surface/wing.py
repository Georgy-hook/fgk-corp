"""Resolve the tapered upper-wing hinge on its actual rails, not its smooth plan projection."""

from collections import defaultdict


def hinge_rails(vertices):
    # cad/wing_relief.py builds each transverse section with a .48-mm flat
    # channel floor. The crest immediately forward is .79 mm above that floor.
    # The original smooth span-wise paint predicate can miss this straight
    # mesh coedge at the wing tip and turn half a light sheet into graphite.
    sections = defaultdict(lambda: defaultdict(set))
    for p in vertices:
        if abs(p.y) >= 20.:
            sections[round(abs(p.y), 4)][round(p.z, 4)].add(round(p.x, 4))
    crests = {}
    for y, rows in sections.items():
        for z, xs in rows.items():
            above = rows.get(round(z + .79, 4), set())
            for x in xs:
                if round(x + .48, 4) not in xs:
                    continue
                front = [u for u in above if x - 1.24 < u < x + .32]
                if len(front) == 1:
                    crests[y] = front[0]
    return crests


def upper_skin(color, points, rails):
    if color == '#383b3c':
        leads = [rails.get(round(abs(p.y), 4)) for p in points]
        if all(x is not None for x in leads):
            distances = [p.x - x for p, x in zip(points, leads)]
            if abs(max(distances)) < .0003 and min(distances) < -.002:
                return '#edece7'
    return color
