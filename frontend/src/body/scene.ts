import {
  ACESFilmicToneMapping,
  Box3,
  Color,
  DirectionalLight,
  DoubleSide,
  FrontSide,
  Group,
  MathUtils,
  Mesh,
  MeshPhysicalMaterial,
  PerspectiveCamera,
  PMREMGenerator,
  Raycaster,
  Scene,
  SRGBColorSpace,
  Vector2,
  Vector3,
  Vector4,
  WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { TISSUE, VIEWS, type OrganView, type Sex } from "./views";

export interface View {
  organ?: string;
  /** Height of the condition, 0 (crown) to 1 (soles): the fallback when the organ has no view of its own. */
  height?: number;
  /** Stand back, keep the body around the organ in view and draw the scan line. */
  follow?: boolean;
}

/** The part of the canvas the subject may use, as fractions: centre and size. */
interface Place {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface Part {
  mesh: Mesh;
  material: MeshPhysicalMaterial;
  glass: { value: number };
  /** Solid only inside this sphere (x, y, z, radius); 0 means everywhere. */
  spot: { value: Vector4 };
  target: number;
  box: Box3;
}

/** Organs that stay as faint outlines for orientation. The rest are not drawn at all unless they are in focus. */
const LANDMARKS = new Set(["skin", "brain", "lungs", "liver", "kidneys", "pelvis", "legs"]);
const FOV = 24;
const damp = (from: number, to: number, speed: number, dt: number) => from + (to - from) * (1 - Math.exp(-speed * dt));

/** Living tissue: baked creases, faint mottling and pores, a wet sheen. `glass` 1 leaves only the outline. */
function tissue(id: string, scan: { value: Vector2 }): Pick<Part, "material" | "glass" | "spot"> {
  const look = TISSUE[id] ?? TISSUE.colon;
  const glass = { value: 0 };
  const spot = { value: new Vector4() };
  const material = new MeshPhysicalMaterial({
    color: new Color(look.color),
    roughness: MathUtils.lerp(0.72, 0.42, look.wet),
    clearcoat: look.wet * 0.45,
    clearcoatRoughness: 0.32,
    sheen: 0.35,
    sheenRoughness: 0.55,
    sheenColor: new Color(look.color).lerp(new Color("#ffd9c8"), 0.6),
    vertexColors: true,
    forceSinglePass: true,
    side: id === "skin" ? FrontSide : DoubleSide,
  });
  const uniforms = { uGlass: glass, uScan: scan, uSpot: spot, uFat: { value: look.fat ?? 0 }, uSkin: { value: id === "skin" ? 1 : 0 }, uVein: { value: look.vein }, uOutline: { value: id === "skin" ? 0.5 : 0.1 } };
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vHere;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvHere = (modelMatrix * vec4(position, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
varying vec3 vHere;
uniform float uGlass, uVein, uOutline, uFat, uSkin;
uniform vec4 uSpot;
uniform vec2 uScan;
float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float noise(vec3 x) {
  vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float grain(vec3 p) { return noise(p * 90.0) * 0.55 + noise(p * 260.0) * 0.3 + noise(p * 900.0) * 0.15; }`,
      )
      .replace(
        "#include <color_fragment>",
        `float shade = vColor.r;
// Fine texture is the costly part, and cannot be seen on glass.
float texture0 = uGlass > 0.9 ? 0.5 : grain(vHere);
float mottle = texture0 - 0.5;
diffuseColor.rgb *= 1.0 + mottle * uVein * 3.0;
// Yellow fat gathers in patches, thickest in the grooves.
float fat = uFat == 0.0 || uGlass > 0.9 ? 0.0 : smoothstep(0.5, 0.72, noise(vHere * 42.0) * 0.6 + noise(vHere * 110.0) * 0.25 + (1.0 - shade) * 0.32);
diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.72, 0.46, 0.2) * (0.9 + mottle * 0.5), fat * uFat);
// Light scatters inside tissue, so creases go deep red rather than grey.
diffuseColor.rgb *= mix(vec3(0.42, 0.2, 0.18), vec3(1.0), smoothstep(0.05, 0.95, shade));`,
      )
      .replace(
        "#include <normal_fragment_maps>",
        `#include <normal_fragment_maps>
if (uGlass <= 0.9) {
  float e = texture0;
  vec3 dx = dFdx(vViewPosition), dy = dFdy(vViewPosition);
  float hx = dFdx(e), hy = dFdy(e);
  vec3 r1 = cross(dy, normal), r2 = cross(normal, dx);
  float det = dot(dx, r1);
  normal = normalize(abs(det) * normal + sign(det) * (hx * r1 + hy * r2) * 0.0009 * (uVein * 5.0 + 0.4));
}`,
      )
      .replace(
        "#include <opaque_fragment>",
        `float rim = pow(1.0 - abs(dot(normalize(vNormal), normalize(vViewPosition))), 2.2);
float away = uSpot.w > 0.0 ? smoothstep(uSpot.w * 0.7, uSpot.w, distance(vHere, uSpot.xyz)) : 0.0;
float clear = max(uGlass, away);
float outline = rim * uOutline + 0.012;
// Keep the outline of the groin plain.
outline *= mix(1.0, smoothstep(0.05, 0.12, distance(vHere * vec3(1.0, 1.0, 0.7), vec3(0.0, -0.08, 0.06))), uSkin);
diffuseColor.a = mix(1.0, outline, clear);
outgoingLight = mix(outgoingLight, mix(outgoingLight, vec3(0.36, 0.45, 0.5), 0.75), clear);
// The positioning laser of a scanner: a thin green line where its plane meets the body.
float off = abs(vHere.y - uScan.x);
float laser = (exp(-pow(off / 0.0016, 2.0)) + 0.16 * exp(-pow(off / 0.011, 2.0))) * uScan.y;
outgoingLight = mix(outgoingLight, vec3(0.0, 0.36, 0.2), clamp(laser, 0.0, 1.0));
diffuseColor.a = max(diffuseColor.a, clamp(laser, 0.0, 1.0) * mix(0.35, 0.95, uSkin));
#include <opaque_fragment>`,
      );
  };
  return { material, glass, spot };
}

export class AnatomyScene {
  onPick?: (organ: string) => void;
  private renderer: WebGLRenderer;
  private scene = new Scene();
  private camera = new PerspectiveCamera(FOV, 1, 0.05, 20);
  private bodies: Partial<Record<Sex, { group: Group; parts: Map<string, Part>; box: Box3 }>> = {};
  private loading: Partial<Record<Sex, Promise<void>>> = {};
  private loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  private sex: Sex = "male";
  private view: View = {};
  private place: Place = { x: 0.5, y: 0.5, w: 1, h: 1 };
  private scan = { value: new Vector2(2, 0) };
  private scanGoal = new Vector2(2, 0);
  private now = { target: new Vector3(0, 0, 0), distance: 6, turn: -0.5, lift: 0.06, x: 0.5, y: 0.5 };
  private goal = { target: new Vector3(0, 0, 0), distance: 4.8, turn: 0.35, lift: 0.04 };
  private hand = { turn: 0, lift: 0, spin: 0, held: false };
  private frame = 0;
  private last = 0;
  private started = false;
  private gone = false;
  private sharp = 1;
  /** Drawing at lower resolution because this machine fell behind; sharp again once still. */
  private soft = false;
  private slow = 0;
  private spare = 0;
  private still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

  constructor(
    private canvas: HTMLCanvasElement,
    private frameBox: HTMLElement = canvas,
  ) {
    this.renderer = new WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
    this.renderer.toneMapping = ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.05;
    this.renderer.outputColorSpace = SRGBColorSpace;
    const pmrem = new PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.05).texture;
    this.scene.environmentIntensity = 0.42;
    pmrem.dispose();
    const key = new DirectionalLight("#fff3e6", 2.6);
    key.position.set(-2.2, 3, 3);
    const rim = new DirectionalLight("#cfe4ff", 1.7);
    rim.position.set(2.5, 1.5, -3);
    this.camera.add(key, rim, key.target, rim.target);
    this.scene.add(this.camera);
    this.bind();
  }

  async show(view: View): Promise<void> {
    if (view.organ !== this.view.organ || !view.follow) this.settle();
    this.view = view;
    this.measure();
    const organ = view.organ ? VIEWS[view.organ] : undefined;
    const sex = organ?.sex ?? "male";
    await this.load(sex);
    if (this.view !== view) return; // a newer view arrived while loading
    this.sex = sex;
    for (const [key, body] of Object.entries(this.bodies)) body.group.visible = key === sex;
    this.aim(organ);
    if (!this.started) {
      this.started = true;
      Object.assign(this.now, { x: this.place.x, y: this.place.y });
      for (const p of this.bodies[sex]!.parts.values()) p.glass.value = p.target;
      this.spare = window.setTimeout(() => void this.prepare(sex === "male" ? "female" : "male"), 1500);
    }
    this.wake();
  }

  resize(width: number, height: number) {
    if (!width || !height) return;
    this.sharp = Math.min(window.devicePixelRatio || 1, 1.75);
    this.renderer.setPixelRatio(this.sharp);
    this.soft = false;
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.measure();
    this.aim(this.view.organ ? VIEWS[this.view.organ] : undefined);
    this.wake();
  }

  private measure() {
    const css = getComputedStyle(this.frameBox);
    const read = (name: string, or: number) => {
      const n = parseFloat(css.getPropertyValue(name));
      return Number.isFinite(n) ? n : or;
    };
    this.place = { x: read("--x", 0.5), y: read("--y", 0.5), w: read("--w", 0.9), h: read("--h", 0.84) };
  }

  dispose() {
    this.gone = true;
    clearTimeout(this.spare);
    cancelAnimationFrame(this.frame);
    this.canvas.onpointerdown = this.canvas.onpointermove = this.canvas.onpointerup = this.canvas.onpointercancel = null;
    for (const body of Object.values(this.bodies))
      for (const p of body.parts.values()) {
        p.mesh.geometry.dispose();
        p.material.dispose();
      }
    this.scene.environment?.dispose();
    this.renderer.dispose();
  }

  /** Fetches the other body and sends it to the graphics card while nothing is happening, so that moving to it is smooth. */
  private async prepare(sex: Sex) {
    if ((navigator as { connection?: { saveData?: boolean } }).connection?.saveData) return;
    await this.load(sex).catch(() => undefined);
    const body = this.bodies[sex];
    if (!body || this.gone || sex === this.sex) return;
    const others = Object.values(this.bodies).filter((b) => b !== body && b.group.visible);
    const target = new WebGLRenderTarget(4, 4);
    others.forEach((b) => (b.group.visible = false));
    body.group.visible = true;
    body.parts.forEach((p) => {
      p.mesh.visible = true;
      p.mesh.frustumCulled = false;
    });
    for (const see of [false, true]) {
      body.parts.forEach((p) => {
        p.material.transparent = see;
        p.material.needsUpdate = true;
      });
      this.renderer.setRenderTarget(target);
      this.renderer.render(this.scene, this.camera);
    }
    this.renderer.setRenderTarget(null);
    target.dispose();
    body.parts.forEach((p) => (p.mesh.frustumCulled = true));
    body.group.visible = false;
    others.forEach((b) => (b.group.visible = true));
  }

  private load(sex: Sex) {
    return (this.loading[sex] ??= this.loader.loadAsync(`/anatomy/${sex}.glb`).then((file) => {
      const group = new Group();
      const parts = new Map<string, Part>();
      file.scene.updateMatrixWorld(true);
      for (const node of [...file.scene.children]) {
        const mesh = (node as Mesh).isMesh ? (node as Mesh) : (node.children[0] as Mesh);
        const id = node.name;
        const look = tissue(id, this.scan);
        mesh.material = look.material;
        const box = new Box3().setFromObject(node);
        parts.set(id, { mesh, ...look, target: id === "skin" ? 1 : 0, box });
        mesh.userData.id = id;
        // Skin is drawn last, over everything inside it.
        mesh.renderOrder = id === "skin" ? 2 : 1;
        group.add(node);
      }
      group.visible = sex === this.sex;
      this.scene.add(group);
      this.bodies[sex] = { group, parts, box: parts.get("skin")!.box };
    }));
  }

  private aim(organ?: OrganView) {
    const body = this.bodies[this.sex];
    if (!body) return;
    const { min, max } = body.box;
    const tall = max.y - min.y;
    const box = new Box3();
    for (const [id, part] of body.parts) {
      const solid = organ ? organ.show.includes(id) : id !== "skin";
      part.target = solid ? 0 : 1;
      if (solid && organ && !organ.spot) box.union(part.box);
      if (id !== "skin" || !organ?.spot || !solid) part.spot.value.set(0, 0, 0, 0);
      else part.spot.value.set((min.x + max.x) / 2 + (organ.aside ?? 0), max.y - organ.spot[0] * tall, (min.z + max.z) / 2, organ.spot[1] * 0.7);
    }
    let size: Vector3;
    if (!organ) {
      box.copy(body.box);
      size = new Vector3(0.75, tall, 0.3);
    } else if (organ.spot) {
      const [height, metres] = organ.spot;
      box.setFromCenterAndSize(new Vector3((min.x + max.x) / 2 + (organ.aside ?? 0), max.y - height * tall, (min.z + max.z) / 2), new Vector3(metres * 0.7, metres, metres * 0.7));
      size = box.getSize(new Vector3());
    } else {
      size = box.getSize(new Vector3());
    }
    const across = organ?.spot ? size.x : Math.max(size.x, size.z * 0.8);
    const half = Math.tan(MathUtils.degToRad(FOV / 2));
    const { w, h } = this.place;
    let room = organ?.room ?? 1;
    if (organ && this.view.follow) {
      // From organ to organ: far enough back to see where it sits, never so far that it is a speck.
      const least = MathUtils.clamp(Math.max(size.y, across) * 1.9, 0.62, 1.05);
      size.y = Math.max(size.y, least);
      room = 1;
    }
    this.goal.distance = Math.max(size.y / 2 / half / h, across / 2 / half / (w * this.camera.aspect)) * room + size.z / 2;
    box.getCenter(this.goal.target);
    this.goal.turn = organ?.turn ?? 0.35;
    this.goal.lift = organ?.lift ?? 0.04;
    const level = organ ? box.getCenter(new Vector3()).y : max.y - (this.view.height ?? 0) * tall;
    if (this.scanGoal.y === 0) this.scan.value.x = level;
    this.scanGoal.set(level, this.view.follow ? 1 : 0);
  }

  private bind() {
    let from = { x: 0, y: 0, at: 0, moved: 0 };
    this.canvas.onpointerdown = (e) => {
      this.canvas.setPointerCapture(e.pointerId);
      from = { x: e.clientX, y: e.clientY, at: performance.now(), moved: 0 };
      this.hand.held = true;
      this.hand.spin = 0;
    };
    this.canvas.onpointermove = (e) => {
      if (!this.hand.held) return;
      const [dx, dy] = [e.clientX - from.x, e.clientY - from.y];
      from = { ...from, x: e.clientX, y: e.clientY, moved: from.moved + Math.abs(dx) + Math.abs(dy) };
      this.hand.turn -= dx * 0.008;
      this.hand.lift = MathUtils.clamp(this.hand.lift + dy * 0.005, -0.9, 1.1);
      this.hand.spin = -dx * 0.008 * 60;
      this.wake();
    };
    const release = (e: PointerEvent) => {
      if (!this.hand.held) return;
      this.hand.held = false;
      if (from.moved < 6 && e.type === "pointerup") this.pick(e);
      this.wake();
    };
    this.canvas.onpointerup = release;
    this.canvas.onpointercancel = release;
  }

  private pick(e: PointerEvent) {
    const body = this.bodies[this.sex];
    if (!body || !this.onPick) return;
    const r = this.canvas.getBoundingClientRect();
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), this.camera);
    const meshes = [...body.parts.values()].map((p) => p.mesh);
    const hit = ray.intersectObjects(meshes, false).find((h) => h.object.userData.id !== "skin");
    if (hit) this.onPick(hit.object.userData.id as string);
  }

  private wake() {
    if (!this.frame) {
      this.last = performance.now();
      this.frame = requestAnimationFrame(this.step);
    }
  }

  private step = (time: number) => {
    this.frame = 0;
    const dt = Math.min((time - this.last) / 1000, 0.1);
    this.last = time;
    this.slow = damp(this.slow, dt > 0.022 ? 1 : 0, 5, dt);
    const { now, goal, hand } = this;
    const speed = this.still ? 1000 : 3.6;

    if (!hand.held) {
      hand.turn += hand.spin * dt;
      hand.spin = damp(hand.spin, 0, 4, dt);
    }
    // Take the short way round.
    let turn = goal.turn;
    while (turn - now.turn > Math.PI) turn -= 2 * Math.PI;
    while (turn - now.turn < -Math.PI) turn += 2 * Math.PI;
    now.target.set(damp(now.target.x, goal.target.x, speed, dt), damp(now.target.y, goal.target.y, speed, dt), damp(now.target.z, goal.target.z, speed, dt));
    now.distance = damp(now.distance, goal.distance, speed * 0.9, dt);
    now.turn = damp(now.turn, turn, speed * 0.8, dt);
    now.lift = damp(now.lift, goal.lift, speed, dt);
    now.x = damp(now.x, this.place.x, speed, dt);
    now.y = damp(now.y, this.place.y, speed, dt);
    const scan = this.scan.value;
    scan.x = damp(scan.x, this.scanGoal.x, speed * 1.5, dt);
    scan.y = damp(scan.y, this.scanGoal.y, speed, dt);

    let busy = hand.held || Math.abs(hand.spin) > 0.01;
    busy ||= now.target.distanceTo(goal.target) > 0.0003 || Math.abs(now.distance - goal.distance) > 0.0008;
    busy ||= Math.abs(now.turn - turn) > 0.0008 || Math.abs(now.lift - goal.lift) > 0.0008 || Math.abs(now.x - this.place.x) + Math.abs(now.y - this.place.y) > 0.0005;
    busy ||= Math.abs(scan.x - this.scanGoal.x) > 0.0003 || Math.abs(scan.y - this.scanGoal.y) > 0.004;
    for (const p of this.bodies[this.sex]?.parts.values() ?? []) {
      p.glass.value = damp(p.glass.value, p.target, speed * 1.3, dt);
      if (Math.abs(p.glass.value - p.target) < 0.004) p.glass.value = p.target;
      else busy = true;
      const solid = p.glass.value < 0.02 && p.spot.value.w === 0;
      if (p.material.transparent === solid) {
        p.material.transparent = !solid;
        p.material.needsUpdate = true;
      }
      p.material.depthWrite = p.glass.value < 0.35;
      p.mesh.visible = p.glass.value < 1 || LANDMARKS.has(p.mesh.userData.id as string);
    }

    const angle = now.turn + hand.turn;
    const lift = MathUtils.clamp(now.lift + hand.lift, -1.2, 1.35);
    this.camera.position.set(Math.sin(angle) * Math.cos(lift), Math.sin(lift), Math.cos(angle) * Math.cos(lift)).multiplyScalar(now.distance).add(now.target);
    this.camera.lookAt(now.target);
    const size = this.renderer.getSize(new Vector2());
    this.camera.setViewOffset(size.x, size.y, (0.5 - now.x) * size.x, (0.5 - now.y) * size.y, size.x, size.y);
    this.renderer.render(this.scene, this.camera);
    if (busy) {
      if (!this.soft && this.slow > 0.6) this.sharpen(false);
      this.wake();
    } else if (this.soft) {
      this.sharpen(true);
      this.wake();
    }
  };

  private sharpen(on: boolean) {
    this.soft = !on;
    this.slow = 0;
    this.renderer.setPixelRatio(on ? this.sharp : Math.max(0.75, this.sharp * 0.65));
  }

  /** Lets go of any turning by hand, so the next view is seen from its own best angle. */
  private settle() {
    this.now.turn += this.hand.turn;
    this.now.lift += this.hand.lift;
    Object.assign(this.hand, { turn: 0, lift: 0, spin: 0 });
  }
}
