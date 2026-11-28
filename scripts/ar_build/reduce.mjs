// Build-time only. Keep original surface vertices, six extremal points and the interface planes.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [modulePath, target] = process.argv.slice(2);
assert.equal(JSON.parse(readFileSync(resolve(modulePath, 'package.json'))).version, '1.0.1');
const { MeshoptSimplifier } = await import(
  pathToFileURL(resolve(modulePath, 'meshopt_simplifier.js'))
);
await MeshoptSimplifier.ready;
const data = Uint8Array.from(readFileSync(0)).buffer;
const [vertexCount, faceCount] = new Uint32Array(data, 0, 2);
const positions = new Float32Array(data, 8, vertexCount * 3);
const indices = new Uint32Array(data, 8 + positions.byteLength, faceCount * 3);
const locks = new Uint8Array(vertexCount);
for (let axis = 0; axis < 3; axis++) {
  let min = 0;
  let max = 0;
  for (let i = 1; i < vertexCount; i++) {
    if (positions[3 * i + axis] < positions[3 * min + axis]) min = i;
    if (positions[3 * i + axis] > positions[3 * max + axis]) max = i;
  }
  locks[min] = 1;
  locks[max] = 1;
}
const [triangles] = MeshoptSimplifier.simplifyWithAttributes(
  indices,
  positions,
  3,
  new Float32Array(vertexCount),
  1,
  [0],
  locks,
  Number(target) * 3,
  0.12,
);
process.stdout.write(Buffer.from(triangles.buffer, triangles.byteOffset, triangles.byteLength));
