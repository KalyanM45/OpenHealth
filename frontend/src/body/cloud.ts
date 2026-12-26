import { BufferAttribute, BufferGeometry, Color, Points, ShaderMaterial, Vector3, type Box3, type Mesh } from "three";
import { MeshSurfaceSampler } from "three/addons/math/MeshSurfaceSampler.js";

export interface CloudPart {
  mesh: Mesh;
  color: string;
  box: Box3;
  skin: boolean;
}

export interface Cloud {
  points: Points;
  /** 0: a sea of light. 1: the points stand as a body. */
  form: { value: number };
  time: { value: number };
  dispose: () => void;
}

const VERTEX = /* glsl */ `
attribute vec3 tint;
attribute vec4 seed;
uniform float uForm, uTime, uSize, uFeet, uTall;
uniform vec2 uReveal;
varying vec4 vTint;

void main() {
  // The sea: a wide sheet of slow waves at the height of the feet.
  vec2 at = (seed.xy - 0.5) * vec2(7.0, 5.0);
  float wave = sin(at.x * 1.7 + uTime * 0.9) * 0.07 + sin(at.y * 2.3 - uTime * 0.7 + at.x) * 0.06 + sin((at.x + at.y) * 4.1 + uTime * 1.3) * 0.018;
  vec3 sea = vec3(at.x, uFeet + 0.02 + wave, at.y);

  // Feet first, head last, each point a little early or late.
  float height = (position.y - uFeet) / uTall;
  float go = clamp((uForm * 1.75 - height * 0.5 - seed.z * 0.25), 0.0, 1.0);
  float e = go * go * (3.0 - 2.0 * go);

  // On the way they wind around the body once.
  float turn = (1.0 - e) * (1.0 - e) * 2.4;
  vec3 near = mix(sea, position, e);
  near.xz = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * near.xz;
  near.y += sin(e * 3.14159) * 0.16 * (seed.w - 0.3);
  vec3 here = mix(sea, near, smoothstep(0.0, 0.25, e));
  here += sin(uTime * 1.6 + seed.wzy * 30.0) * 0.0022 * e;

  vec4 view = modelViewMatrix * vec4(here, 1.0);
  gl_Position = projectionMatrix * view;
  gl_PointSize = uSize * (0.55 + seed.w * 0.9) * mix(1.5, 1.0, e) / -view.z;

  // Above the scan line the real body has taken over.
  float below = 1.0 - smoothstep(uReveal.x - 0.01, uReveal.x + 0.05, here.y);
  float twinkle = 0.75 + 0.25 * sin(uTime * 2.0 + seed.z * 40.0);
  float far = smoothstep(7.5, 3.5, -view.z);
  vec3 deep = mix(vec3(0.02, 0.55, 0.45), vec3(0.62, 0.95, 0.86), seed.x * seed.x);
  vTint = vec4(mix(deep, tint, smoothstep(0.35, 1.0, e)), mix(0.8 * twinkle * far, 0.8, e) * below);
}`;

const FRAGMENT = /* glsl */ `
varying vec4 vTint;
void main() {
  float away = length(gl_PointCoord - 0.5);
  float dot = smoothstep(0.5, 0.12, away);
  if (dot * vTint.a < 0.01) discard;
  gl_FragColor = vec4(vTint.rgb, vTint.a * dot);
  #include <colorspace_fragment>
}`;

/** Points spread evenly over the surface of a body, that can also lie as a sea of light. */
export function makeCloud(parts: CloudPart[], box: Box3, reveal: { value: unknown }, count: number, pixels: number): Cloud {
  const places = new Float32Array(count * 3);
  const tints = new Float32Array(count * 3);
  const seeds = new Float32Array(count * 4);
  const area = (p: CloudPart) => (p.skin ? 0 : p.box.getSize(new Vector3()).lengthSq());
  const all = parts.reduce((n, p) => n + area(p), 0);
  const spot = new Vector3();
  let i = 0;
  for (const part of parts) {
    const share = part.skin ? 0.4 : (0.6 * area(part)) / all;
    const until = Math.min(count, i + Math.floor(share * count));
    const sampler = new MeshSurfaceSampler(part.mesh).build();
    const color = new Color(part.color);
    // Lighter than the tissue itself, because light glows and flesh does not.
    if (!part.skin) color.lerp(new Color("#ffffff"), 0.18);
    for (; i < until; i++) {
      do {
        sampler.sample(spot);
        spot.applyMatrix4(part.mesh.matrixWorld);
        // The groin stays plain here too.
      } while (part.skin && Math.hypot(spot.x, spot.y + 0.08, spot.z * 0.7 - 0.06) < 0.1);
      spot.toArray(places, i * 3);
      color.toArray(tints, i * 3);
      seeds.set([Math.random(), Math.random(), Math.random(), Math.random()], i * 4);
    }
  }
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(places.subarray(0, i * 3), 3));
  geometry.setAttribute("tint", new BufferAttribute(tints.subarray(0, i * 3), 3));
  geometry.setAttribute("seed", new BufferAttribute(seeds.subarray(0, i * 4), 4));
  const form = { value: 0 };
  const time = { value: 0 };
  const material = new ShaderMaterial({
    vertexShader: VERTEX,
    fragmentShader: FRAGMENT,
    transparent: true,
    depthWrite: false,
    uniforms: { uForm: form, uTime: time, uReveal: reveal, uSize: { value: pixels }, uFeet: { value: box.min.y }, uTall: { value: box.max.y - box.min.y } },
  });
  const points = new Points(geometry, material);
  points.frustumCulled = false;
  points.renderOrder = 3;
  return {
    points,
    form,
    time,
    dispose: () => {
      geometry.dispose();
      material.dispose();
    },
  };
}
