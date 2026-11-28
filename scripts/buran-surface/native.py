"""Read *only* the saved final BReps and face palette; do not rebuild or save the CAD file."""

import hashlib
import struct
from xml.etree import ElementTree
from zipfile import ZipFile

import FreeCAD  # Load the application before its Part workbench.
import Part
import MeshPart

from canopy import Canopy


class Archive:
    def __init__(self, path):
        with path.open('rb') as f:
            digest = hashlib.file_digest(f, 'sha256').hexdigest()
        if digest != 'e112a4364f313bf11da72b167645ecc710a68c45f98c57532b2af11044be8d9d':
            raise ValueError('Expected the shipped Buran-VDNH.FCStd, not a reindexed face tree')
        self.zip = ZipFile(path)
        self.views = ElementTree.fromstring(self.zip.read('GuiDocument.xml'))
        doc = ElementTree.fromstring(self.zip.read('Document.xml'))
        self.solids = {}
        for obj in doc.findall('./ObjectData/Object'):
            key = obj.find("./Properties/Property[@name='PartID']/String")
            if key is not None:
                self.solids[key.get('value')] = obj.get('name')

    def shape(self, name):
        shape = Part.Shape()
        shape.importBrepFromString(self.zip.read(name + '.Shape.brp').decode('ascii'), False)
        return shape

    def part(self, part_id):
        name = self.solids[part_id]
        shape = self.shape(name)
        table = self.views.find(f".//ViewProvider[@name='{name}']//Property[@name='ShapeAppearance']/MaterialList")
        if table.get('version') != '3':
            raise ValueError(f'Unsupported FreeCAD face appearance: {name}')
        data = self.zip.read(table.get('file'))
        count, = struct.unpack_from('<I', data)
        # V3: count, count classic 24-byte Material records, then extended data.
        # Diffuse RGBA is a little-endian uint32 0xRRGGBBAA at record offset 4.
        colors = [f'#{struct.unpack_from("<I", data, 8 + i * 24)[0] >> 8:06x}' for i in range(count)]
        faces = shape.Faces
        if count == 1:
            colors *= len(faces)
        if len(colors) != len(faces):
            raise ValueError(f'Missing per-face materials: {name}')
        canopy = None
        if part_id == 'Nose':
            canopy = Canopy(self, shape, colors)
            shape, colors = canopy.shape, canopy.colors
            faces = shape.Faces
        # One OCCT tessellation per solid, not one per surface: both sides of an
        # edge use the very same samples. Keep the original angular/linear tolerance.
        mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=.045, AngularDeflection=.20,
                                      Relative=False, Segments=True)
        if mesh.countSegments() != len(faces):
            raise ValueError(f'Broken face/mesh correspondence: {name}')
        return faces, colors, mesh, canopy
