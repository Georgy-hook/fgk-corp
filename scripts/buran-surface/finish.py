"""Physical face finishes; restrict paint-only graphics to their supporting faces."""

WHITE = '#edece7'
SHELL = frozenset((WHITE, '#dfdfdb', '#e9e8e2', '#deded9', '#eeede8', '#e2e2de',
                   '#e5e5e0', '#dfdfd9', '#aaa9a3', '#e4e4de', '#afb2ad', '#b8bcb9',
                   '#b0b2ac', '#abaea8', '#daded7', '#e6e7df', '#d1d2ca', '#e5e5df',
                   '#e9e9e2', '#d9dad4'))
# A fixed neutral marking, including on tinted finishes; in the historical
# exhibit the stripe and the hinge hardware share this same palette entry.
BAND = '#c7c7bd'


def material(name, coat):
    fixed = name in ('Plinth', 'GearFront', 'BogiePort', 'BogieStarboard')
    return coat, not fixed and coat in SHELL


# Upper edge of the TPS mask (cad/skin.py:BELT). There is an actual engraved
# border in the hull BRep. Only the two applied sheets and hatch crossing the
# border need an additional graphic cut; floor/lid colours stay independent.
BELT = ((-2,22.3),(7.8,22.3),(7.8,20),(9.65,19.4),(9.65,18.4),(11.5,17.68),(11.5,17.22),
        (13,16.92),(13,17.68),(14.9,17.7),(14.9,18.4),(17,18.3),(17,19),(19.2,18.92),
        (19.2,19.68),(21.3,19.60),(21.3,20.30),(22.45,20.2),(22.45,17.25),(24.55,17),
        (24.55,17.75),(26.9,17.67),(26.9,18.43),(29.15,18.15),(29.15,20.5),(31.5,20.19),
        (31.5,20.86),(33.7,20.80),(33.7,21.55),(36,21.52),(36,22.28),(38.5,22),(38.5,25.7),
        (40.75,25.45),(40.75,26.15),(43.05,26.12),(43.05,26.88),(45.35,26.85),(45.35,27.60),
        (46.4,27.55),(46.4,8.25),(47.5,8.25),(47.5,9.75),(48.9,9.75),(48.9,10.5),(50.2,10.5),
        (50.2,8.2),(51.8,8.2),(51.8,9.3),(53,9.3),(53,10.45),(54.3,10.45),(54.3,7.8),
        (55.5,7.8),(55.5,11.45),(57,11.45),(57,6.5),(72.2,6.5))


def below_belt(dark, x0, x1):
    regions = []
    for (a, z), (b, h) in zip(BELT, BELT[1:]):
        if b > a and a <= x1 and b >= x0:
            slope = (h-z)/(b-a)
            regions.append((dark, ((1,0,0,-a), (-1,0,0,b), (slope,0,-1,z-slope*a))))
    return regions


def fairing(face, color, p, n, bounds):
    (x0, x1), (y0, y1), (z0, z1) = bounds
    side = 1 if p.y > 0. else -1
    sy = side*n.y
    terminal = abs(x0-241.2) < .001 and abs(x1-x0) < .001
    outer_flank = sy > .68 and (face.Surface.TypeId == 'Part::GeomBSplineSurface'
                               or abs(abs(p.y)-26.54) < .001) and x1-x0 > .30
    if terminal or outer_flank and z0 < 27.05 and z1 > 26.10:
        return WHITE, [(BAND, ((0,side,0,-20.025), (0,0,1,-26.10), (0,0,-1,27.05)))]
    # Native X/Y/Z classifier thresholds were sometimes hit by an entire
    # shoulder panel, not a seam. Only the narrow physical scores own the wash.
    if color == '#abaea8' and (x1-x0 > .18 or max(abs(y0),abs(y1)) < 26.32):
        return WHITE, []
    if color == '#b0b2ac' and z1-z0 > .002 and x1-x0 > .18:
        return WHITE, []
    if face.Surface.TypeId == 'Part::GeomCylinder' and abs(face.Surface.Radius-1.59) < .001:
        # Two satin finishes within the four actual side-cup liners. The end
        # cups instead have one dark cone, cylindrical return and blind floor.
        return '#494c4e', [('#262b2d', ((0,-side,0,25.24),))]
    return color, []


def skirt(part, color, p, bounds):
    # cad/belly.py:skirt_height. Each riser crosses both a large uncut sheet
    # and narrow physical engraving faces. A majority vote paints the former
    # beige and leaves the latter black, making a missing cell and a thin spur.
    # Restrict the graphic to the exterior wall of this one collar, not the
    # whole Y/Z slab (which would also recolour the inside of the casting).
    (x0, x1), (y0, y1), (z0, z1) = bounds
    if not (x1 > 220.09 and x0 < 235.21 and min(abs(y0), abs(y1)) > 19.52
            and y0*y1 > 0. and 6.499 < z0 < 15.141 and z1 > 6.50
            and color in (WHITE, '#afb2ad', '#32383d')):
        return None
    base = color
    if base == '#32383d':
        # The smooth tapered Stern has no scored vertical flank seam above
        # the stair. On Aft retain the existing recessed neutral seam there.
        base = '#afb2ad' if part == 'Aft' and 19.77 < abs(p.y) < 19.91 else WHITE
    steps = []
    for i in range(1, 8):
        x = 218. + 2.10*i
        height = min(15.10, 6.50 + 1.30*i) + .04
        if x <= x1 + 1.e-5 and height >= z0 - 1.e-5:
            steps.append(('#32383d', ((1, 0, 0, -x), (0, 0, -1, height))))
    return base, steps


def fin(color, p, bounds):
    # The leading cap already has a true CAD edge. The rear graphite liner
    # and sloping spur, by contrast, cross the broad cheeks as paint graphics.
    # These planes are the exposed intervals in cad/lifting.py:_fin_paint.
    if color != WHITE or bounds[2][1] < 40.:
        return color, []
    carbon = '#292d30'
    return color, [(carbon, ((0,0,1,-51.2),(0,0,-1,92.3),(1,0,-.70,-(217.2-.70*54.-2.65)))),
                   (carbon, ((0,0,1,-41.45),(0,0,-1,45.7),(1,0,-3.25,-(222.-3.25*41.45)))),
                   (carbon, ((0,0,1,-93.18),(0,0,-1,94.05),(1,0,-.70,-(217.2-.70*54.+.8)))),
                   (carbon, ((0,0,1,-96.75),))]


class Finishes:
    def __init__(self, part, canopy):
        self.part = part
        self.canopy = canopy

    def rules(self, face, color, p, n, bounds):
        if self.canopy:
            if 31. < p.x < 56. and p.z > 28.:
                return self.canopy.finish(face, p, n, color)
            if color in ('#dfdfdb', '#41474b', '#deded9', '#41484c'):
                waist = color in ('#deded9', '#41484c')
                return ('#deded9' if waist else '#dfdfdb',
                        below_belt('#41484c' if waist else '#41474b', *bounds[0]))
        if self.part in ('Aft', 'Stern'):
            field = skirt(self.part, color, p, bounds)
            if field is not None:
                return field
        if self.part == 'Aft' and bounds[0][0] > 197.6 and abs(p.y) > 16.5 and bounds[2][1] > 21.5:
            return fairing(face, color, p, n, bounds)
        if self.part == 'Fin':
            return fin(color, p, bounds)
        return color, []
