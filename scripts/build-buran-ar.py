"""Build the three static AR finishes from the corrected semantic master, not the quantized web scene.

On macOS with Apple USD Tools, Node 22+, meshoptimizer@1.0.1 installed in a temporary directory:
    python -m pip install -r scripts/ar_build/requirements.txt
    MESHOPT_DIR=/path/to/node_modules/meshoptimizer python scripts/build-buran-ar.py semantic.glb /tmp/buran-ar-output
"""

import argparse
from pathlib import Path

from ar_build.atlas import VARIANTS, bake, palette, texture
from ar_build.glb import write_glb
from ar_build.quicklook import write_usdz
from ar_build.source import Master
from ar_build.tabletop import TARGET, ground_transform, make_part, unwrap

SIZE = 2048


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("semantic", type=Path)
    args.add_argument("output", type=Path)
    options = args.parse_args()
    master = Master(options.semantic)
    if set(master.meshes) != set(TARGET):
        raise ValueError("Expected the eighteen named exhibit parts")
    parts = [make_part(master, name) for name in master.meshes]
    triangles = sum(len(p.faces) for p in parts)
    if triangles > 100000:
        raise ValueError(f"AR model exceeds the native triangle budget: {triangles}")
    print(f"Built {len(parts)} parts, {triangles} triangles", flush=True)
    origin = ground_transform(parts)
    unwrap(parts, SIZE)
    samples = bake(master, parts, SIZE)
    if not (samples % 2).any() or not (samples % 2 == 0).any():
        raise ValueError("A working semantic finish mask is required")
    options.output.mkdir(exist_ok=True, parents=True)
    _, data = palette(master.materials, "museum")
    physical = texture(samples, data, SIZE)
    for name in VARIANTS:
        output = options.output / f"{name}.glb"
        colors, _ = palette(master.materials, name)
        write_glb(parts, origin, texture(samples, colors, SIZE), physical, output)
        write_usdz(output, output.with_suffix(".usdz"))
        print(
            f"{name}: {output.stat().st_size} bytes GLB, {output.with_suffix('.usdz').stat().st_size} bytes USDZ",
            flush=True,
        )


if __name__ == "__main__":
    main()
