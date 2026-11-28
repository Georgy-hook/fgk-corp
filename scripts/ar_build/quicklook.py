"""Author a self-contained Quick Look package with the same UVs, baked PBR, metre scale and pose as Android."""

import json
import struct
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile


def write_usdz(glb, output):
    raw = glb.read_bytes()
    (length,) = struct.unpack_from("<I", raw, 12)
    scene = json.loads(raw[20 : 20 + length])
    # GLB may pad the BIN chunk to four bytes. An external .bin must have its declared length exactly.
    start = 28 + length
    binary = memoryview(raw)[start : start + scene["buffers"][0]["byteLength"]]
    with tempfile.TemporaryDirectory(prefix="fgk-quicklook-") as folder:
        root = Path(folder)
        # Apple's GLB importer otherwise leaves @source.glb[texture.png]@ as an external USD dependency.
        (root / "mesh.bin").write_bytes(binary)
        scene["buffers"][0]["uri"] = "mesh.bin"
        for image in scene["images"]:
            view = scene["bufferViews"][image.pop("bufferView")]
            filename = image["name"] + ".png"
            start = view.get("byteOffset", 0)
            (root / filename).write_bytes(binary[start : start + view["byteLength"]])
            image["uri"] = filename
        (root / "Buran.gltf").write_text(json.dumps(scene))
        subprocess.run(
            ["usdcat", "--flatten", "--skipSourceFileComment", "Buran.gltf", "-o", "Buran.usdc"],
            cwd=root,
            check=True,
        )
        subprocess.run(
            ["usdzip", "--arkitAsset", "Buran.usdc", str(output.resolve())], cwd=root, check=True
        )
    subprocess.run(["usdchecker", "--arkit", str(output)], check=True)
    with ZipFile(output) as bundle:
        files = bundle.infolist()
        if (
            len(files) != 3
            or not files[0].filename.endswith(".usdc")
            or sorted(Path(f.filename).name for f in files[1:]) != ["Finish.png", "Livery.png"]
            or any(f.compress_type != ZIP_STORED for f in files)
        ):
            raise ValueError(f"{output}: expected binary USD and two local textures")
