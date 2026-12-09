const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

test("P0 cube fixture is a self-contained glTF 2.0 asset", () => {
  const file = path.join(__dirname, "..", "assets", "cube.gltf");
  const gltf = JSON.parse(fs.readFileSync(file, "utf8"));
  assert.equal(gltf.asset.version, "2.0");
  assert.equal(gltf.meshes[0].name, "Blue Test Cube");
  assert.equal(gltf.buffers.length, 1);
  assert.match(gltf.buffers[0].uri, /^data:application\/octet-stream;base64,/);
  const encoded = gltf.buffers[0].uri.split(",")[1];
  assert.equal(Buffer.from(encoded, "base64").length, gltf.buffers[0].byteLength);
  assert.equal(gltf.accessors[0].count, 24);
  assert.equal(gltf.accessors[1].count, 24);
  assert.equal(gltf.accessors[2].count, 36);
});
