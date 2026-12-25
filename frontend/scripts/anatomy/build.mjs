/**
 * Turns a Human Reference Atlas body (240-370 MB, ~900 parts) into one small file with a mesh per organ.
 *
 *   curl -o male.glb https://cdn.humanatlas.io/digital-objects/ref-organ/united-male/latest/assets/3d-vh-m-united.glb
 *   node build.mjs male.glb ../../public/anatomy/male.glb
 *
 * Source: Browne K, Schlehlein H. 3D Reference Organ Set, Human Reference Atlas. CC BY 4.0.
 */
import { Document, NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { meshopt } from "@gltf-transform/functions";
import { MeshoptDecoder, MeshoptEncoder, MeshoptSimplifier } from "meshoptimizer";
import { BufferAttribute, BufferGeometry, DoubleSide, Ray, Vector3 } from "three";
import { MeshBVH } from "three-mesh-bvh";

// organ, matching part of the node path, triangle budget. The first match wins.
const ORGANS = [
  ["skin", /_skin$/, 90_000],
  ["breast", /mammary_lobes|lactiferous/, 40_000],
  ["brain", /brain/, 70_000],
  ["pupil", /pupil/, 1_200],
  ["iris", /_iris/, 8_000],
  ["eyes", /sclera_[LR]|bulbar_conj|sclera$/, 12_000],
  // The rest of the eye sits inside and would only show through.
  [null, /_eyes/, 0],
  ["cord", /spinal_cord/, 6_000],
  ["teeth", /tooth|teeth|molar|incisor|canine|dentition/i, 14_000],
  ["mouth", /_mouth/, 24_000],
  ["tonsils", /tonsil/, 3_000],
  ["larynx", /larynx|hyoid/, 8_000],
  ["airway", /tracheobronchial/, 34_000],
  ["lungs", /_lungs/, 19_000],
  ["heart-arteries", /blood_vasculature_of_heart\/.*arteries_of/, 26_000],
  ["heart-veins", /blood_vasculature_of_heart\/.*veins_of/, 20_000],
  ["heart", /_heart/, 24_000],
  ["arteries", /blood_vasculature_of.*arter/, 36_000],
  ["veins", /blood_vasculature_of/, 36_000],
  ["liver", /_liver/, 18_000],
  ["gallbladder", /gallbladder|biliary/, 6_000],
  ["pancreas", /pancreas/, 9_000],
  ["spleen", /spleen/, 5_000],
  ["kidneys", /upper_urinary/, 24_000],
  ["bladder", /urinary_bladder|urethra/, 6_000],
  ["small-bowel", /small_intestine/, 20_000],
  ["colon", /_colon/, 20_000],
  ["prostate", /prostate/, 6_000],
  ["ovaries", /ovary|fallopian/, 8_000],
  ["uterus", /uterus$|vagina/, 14_000],
  ["spine", /vertebral|sternum|manubrium/, 80_000],
  ["pelvis", /pelvis/, 18_000],
  ["legs", /lower_limb/, 30_000],
];
/** How far, in metres, a surface can shade itself. */
const REACH = { skin: 0.08, brain: 0.02, eyes: 0.01, "heart-arteries": 0.012, "heart-veins": 0.012, arteries: 0.012, veins: 0.012, mouth: 0.015 };
const SKIP = /adipose|mammary_gland.*(fat|areola|nipple|ligament)|VH_F_(fat|areola|nipple|suspensory)|genital_duct|placenta|ligaments|lymph|muscles_of_eye|nerves_of_eye|thymus|Yao_/;

await Promise.all([MeshoptDecoder.ready, MeshoptEncoder.ready, MeshoptSimplifier.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ "meshopt.decoder": MeshoptDecoder, "meshopt.encoder": MeshoptEncoder });
const [, , input, output] = process.argv;
const source = await io.read(input);

const groups = new Map(ORGANS.filter(([id]) => id).map(([id]) => [id, { positions: [], indices: [], base: 0 }]));
const v = [0, 0, 0];
function collect(node, path) {
  const here = `${path}/${node.getName().replace(/^.*:/, "")}`;
  const names = here.split("/");
  const mesh = node.getMesh();
  if (mesh && !SKIP.test(here)) {
    const organ = ORGANS.find(([, pattern]) => names.some((n) => pattern.test(n)) || pattern.test(here));
    if (organ?.[0]) {
      const g = groups.get(organ[0]);
      const m = node.getWorldMatrix();
      const flipped = m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9]) + m[8] * (m[1] * m[6] - m[2] * m[5]) < 0;
      for (const prim of mesh.listPrimitives()) {
        const p = prim.getAttribute("POSITION");
        const idx = prim.getIndices();
        for (let i = 0; i < p.getCount(); i++) {
          p.getElement(i, v);
          for (let k = 0; k < 3; k++) g.positions.push(m[k] * v[0] + m[4 + k] * v[1] + m[8 + k] * v[2] + m[12 + k]);
        }
        for (let i = 0; i < idx.getCount(); i += 3) {
          const [a, b, c] = [idx.getScalar(i), idx.getScalar(i + 1), idx.getScalar(i + 2)];
          g.indices.push(g.base + a, g.base + (flipped ? c : b), g.base + (flipped ? b : c));
        }
        g.base += p.getCount();
      }
    } else if (!organ) console.log("unused:", here);
  }
  for (const child of node.listChildren()) collect(child, here);
}
for (const node of source.getRoot().listScenes()[0].listChildren()) collect(node, "");

/** Joins vertices at the same place, so simplification does not tear seams open. */
function weld(positions, indices) {
  const seen = new Map();
  const remap = new Uint32Array(positions.length / 3);
  const kept = [];
  for (let i = 0; i < remap.length; i++) {
    const key = `${Math.round(positions[i * 3] * 2e4)},${Math.round(positions[i * 3 + 1] * 2e4)},${Math.round(positions[i * 3 + 2] * 2e4)}`;
    let at = seen.get(key);
    if (at === undefined) {
      at = kept.length / 3;
      seen.set(key, at);
      kept.push(positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]);
    }
    remap[i] = at;
  }
  const out = [];
  for (let i = 0; i < indices.length; i += 3) {
    const [a, b, c] = [remap[indices[i]], remap[indices[i + 1]], remap[indices[i + 2]]];
    if (a !== b && b !== c && a !== c) out.push(a, b, c);
  }
  return [new Float32Array(kept), new Uint32Array(out)];
}

function normalsOf(p, idx) {
  const n = new Float32Array(p.length);
  for (let i = 0; i < idx.length; i += 3) {
    const [a, b, c] = [idx[i] * 3, idx[i + 1] * 3, idx[i + 2] * 3];
    const [ux, uy, uz] = [p[b] - p[a], p[b + 1] - p[a + 1], p[b + 2] - p[a + 2]];
    const [wx, wy, wz] = [p[c] - p[a], p[c + 1] - p[a + 1], p[c + 2] - p[a + 2]];
    const [x, y, z] = [uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx];
    for (const o of [a, b, c]) (n[o] += x), (n[o + 1] += y), (n[o + 2] += z);
  }
  for (let i = 0; i < n.length; i += 3) {
    const l = Math.hypot(n[i], n[i + 1], n[i + 2]) || 1;
    (n[i] /= l), (n[i + 1] /= l), (n[i + 2] /= l);
  }
  return n;
}

/** How open the space above each vertex is, 0 to 255: folds and creases come out dark. */
function occlusion(p, n, idx, reach, rays = 28) {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(p.slice(), 3));
  geometry.setIndex(new BufferAttribute(new Uint32Array(idx), 1));
  const bvh = new MeshBVH(geometry);
  const ray = new Ray();
  const [normal, tangent, side, up] = [new Vector3(), new Vector3(), new Vector3(), new Vector3()];
  const out = new Uint8Array((p.length / 3) * 4).fill(255);
  for (let i = 0; i < p.length / 3; i++) {
    normal.fromArray(n, i * 3);
    up.set(Math.abs(normal.y) < 0.9 ? 0 : 1, Math.abs(normal.y) < 0.9 ? 1 : 0, 0);
    tangent.crossVectors(up, normal).normalize();
    side.crossVectors(normal, tangent);
    let open = 0;
    for (let k = 0; k < rays; k++) {
      const radius = Math.sqrt((k + 0.5) / rays);
      const angle = k * 2.399963 + i * 1.7;
      ray.direction
        .copy(normal)
        .multiplyScalar(Math.sqrt(1 - radius * radius))
        .addScaledVector(tangent, radius * Math.cos(angle))
        .addScaledVector(side, radius * Math.sin(angle));
      ray.origin.fromArray(p, i * 3).addScaledVector(normal, reach * 0.02);
      const hit = bvh.raycastFirst(ray, DoubleSide, 0, reach);
      open += hit ? hit.distance / reach : 1;
    }
    out.fill(Math.round((255 * open) / rays), i * 4, i * 4 + 3);
  }
  return out;
}

const doc = new Document();
const buffer = doc.createBuffer();
const scene = doc.createScene();
for (const [id, , budget] of ORGANS) {
  const g = groups.get(id);
  if (!g?.indices.length) continue;
  const [positions, indices] = weld(g.positions, g.indices);
  let [idx] = MeshoptSimplifier.simplify(indices, positions, 3, Math.min(indices.length, budget * 3), 0.02, ["LockBorder"]);
  if (idx.length > budget * 3 * 1.3) [idx] = MeshoptSimplifier.simplify(indices, positions, 3, budget * 3, 0.05);
  const [remap, count] = MeshoptEncoder.reorderMesh(idx, true, true);
  const p = new Float32Array(count * 3);
  remap.forEach((to, from) => to !== 0xffffffff && p.set(positions.subarray(from * 3, from * 3 + 3), to * 3));
  const n = normalsOf(p, idx);
  const shade = occlusion(p, n, idx, REACH[id] ?? 0.03);
  const prim = doc
    .createPrimitive()
    .setAttribute("POSITION", doc.createAccessor().setType("VEC3").setArray(p).setBuffer(buffer))
    .setAttribute("NORMAL", doc.createAccessor().setType("VEC3").setArray(n).setBuffer(buffer))
    .setAttribute("COLOR_0", doc.createAccessor().setType("VEC4").setNormalized(true).setArray(shade).setBuffer(buffer))
    .setIndices(doc.createAccessor().setType("SCALAR").setArray(new Uint32Array(idx)).setBuffer(buffer));
  scene.addChild(doc.createNode(id).setMesh(doc.createMesh(id).addPrimitive(prim)));
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < p.length; i++) (min[i % 3] = Math.min(min[i % 3], p[i])), (max[i % 3] = Math.max(max[i % 3], p[i]));
  console.log(id.padEnd(12), String(g.indices.length / 3).padStart(8), "->", String(idx.length / 3).padStart(6), min.map((x) => x.toFixed(2)).join(" "), "|", max.map((x) => x.toFixed(2)).join(" "));
}
await doc.transform(meshopt({ encoder: MeshoptEncoder, level: "high", quantizePosition: 14, quantizeNormal: 8 }));
await io.write(output, doc);
