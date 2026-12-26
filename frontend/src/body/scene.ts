import {
  ACESFilmicToneMapping,
  Box3,
  CanvasTexture,
  Color,
  DirectionalLight,
  DoubleSide,
  FrontSide,
  Group,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  MeshPhysicalMaterial,
  PerspectiveCamera,
  PlaneGeometry,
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
import { makeCloud, type Cloud } from "./cloud";
import { ORGAN_OF, TISSUE, VIEWS, type OrganView, type Sex } from "./views";

export interface View {
  organ?: string;
  /** Height of the condition, 0 (crown) to 1 (soles): the fallback when the organ has no view of its own. */
  height?: number;
  /** Stand back, keep the body around the organ in view and draw the scan line. */
  follow?: boolean;
  /** Open with points of light that gather into the body, until `reveal` is called. */
  intro?: boolean;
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
  glow: { value: number };
  target: number;
  box: Box3;
}

/** Organs that stay as faint outlines for orientation. The rest are not drawn at all unless they are in focus. */
const LANDMARKS = new Set(["skin", "brain", "lungs", "liver", "kidneys", "pelvis", "legs"]);
/** Loose parts that look odd without their surroundings. They show when their organ is chosen. */
const UNSEEN = new Set(["skin", "eyes", "iris", "pupil", "mouth", "tonsils", "teeth", "arteries", "veins", "bladder"]);
const FOV = 24;
const damp = (from: number, to: number, speed: number, dt: number) => from + (to - from) * (1 - Math.exp(-speed * dt));

/** Living tissue: baked creases, faint mottling and pores, a wet sheen. `glass` 1 leaves only the outline. */
function tissue(id: string, scan: { value: Vector2 }, reveal: { value: Vector2 }): Pick<Part, "material" | "glass" | "spot" | "glow"> {
  const look = TISSUE[id] ?? TISSUE.colon;
  const glass = { value: 0 };
  const spot = { value: new Vector4() };
  const glow = { value: 0 };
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
  const uniforms = { uGlass: glass, uGlow: glow, uScan: scan, uReveal: reveal, uSpot: spot, uFat: { value: look.fat ?? 0 }, uSkin: { value: id === "skin" ? 1 : 0 }, uVein: { value: look.vein }, uOutline: { value: id === "skin" ? 0.95 : 0.1 } };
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
uniform float uGlass, uGlow, uVein, uOutline, uFat, uSkin;
uniform vec4 uSpot;
uniform vec2 uScan, uReveal;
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
        `if (vHere.y < uReveal.x) discard;
float shade = vColor.r;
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
float clear = max(uGlass, away) * (1.0 - 0.6 * uGlow);
outgoingLight *= 1.0 + 0.45 * uGlow;
float outline = rim * uOutline + 0.012;
// Keep the outline of the groin plain.
outline *= mix(1.0, smoothstep(0.05, 0.12, distance(vHere * vec3(1.0, 1.0, 0.7), vec3(0.0, -0.08, 0.06))), uSkin);
diffuseColor.a = mix(1.0, outline, clear);
outgoingLight = mix(outgoingLight, mix(outgoingLight, mix(vec3(0.36, 0.45, 0.5), vec3(0.2, 0.33, 0.4), uSkin), mix(0.75, 0.9, uSkin)), clear);
// The positioning laser of a scanner: a thin green line where its plane meets the body.
float off = abs(vHere.y - uScan.x);
float laser = (exp(-pow(off / 0.0016, 2.0)) + 0.16 * exp(-pow(off / 0.011, 2.0))) * uScan.y;
outgoingLight = mix(outgoingLight, vec3(0.0, 0.36, 0.2), clamp(laser, 0.0, 1.0));
diffuseColor.a = max(diffuseColor.a, clamp(laser, 0.0, 1.0) * mix(0.35, 0.95, uSkin));
#include <opaque_fragment>`,
      );
  };
  return { material, glass, spot, glow };
}

/** The body keeps turning, once around in this many seconds, and waits this long (ms) after a hand let go of it. */
const ROUND = 60;
const WAIT = 3000;
/** The opening, in seconds: the points gather, the body stands for a moment, and the scan line runs down the window. */
const GATHER = 3.1;
const STAND = 0.9;
const SWEEP = 1.9;

/** A soft shadow for the body to stand on. */
function shadow(): Mesh {
  const picture = document.createElement("canvas");
  picture.width = picture.height = 128;
  const pen = picture.getContext("2d")!;
  const fade = pen.createRadialGradient(64, 64, 0, 64, 64, 64);
  fade.addColorStop(0, "rgba(38, 60, 70, 0.42)");
  fade.addColorStop(0.45, "rgba(38, 60, 70, 0.16)");
  fade.addColorStop(1, "rgba(38, 60, 70, 0)");
  pen.fillStyle = fade;
  pen.fillRect(0, 0, 128, 128);
  const mesh = new Mesh(new PlaneGeometry(0.95, 0.62), new MeshBasicMaterial({ map: new CanvasTexture(picture), transparent: true, depthWrite: false, opacity: 0 }));
  mesh.rotation.x = -Math.PI / 2;
  mesh.renderOrder = 0;
  return mesh;
}

export class AnatomyScene {
  /** An organ was clicked, or nothing. */
  onPick?: (organ?: string) => void;
  /** The mouse is over an organ, at this place on the canvas. */
  onHover?: (organ: string | undefined, x: number, y: number) => void;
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
  /** Nothing is drawn while no page shows the body. */
  private asleep = false;
  private hovered?: string;
  private lit?: string;
  private looked = 0;
  /** The points have gathered and stood long enough. */
  onGathered?: () => void;
  /** Where the scan line crosses the window during the opening, in pixels from the top. */
  onLine?: (y: number) => void;
  private act: "none" | "gather" | "sweep" = "none";
  private acted = 0;
  private hurry = false;
  /** The graphics card has everything it needs to draw the real body. */
  private set = false;
  private cloud?: Cloud;
  /** The body is only drawn above this height. */
  private shown = { value: new Vector2(-10, 0) };
  /** How far it has turned by itself, and how fast: it stops dead under the mouse, so a click lands on what was pointed at. */
  private turned = 0;
  private pace = 0;
  private free = 0;
  /** One pixel in which every organ is drawn in a colour of its own. */
  private probe = new WebGLRenderTarget(1, 1);
  private paints: { material: MeshBasicMaterial; organ?: string }[] = [];
  private shadow = shadow();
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
    this.surround();
    const key = new DirectionalLight("#fff3e6", 2.6);
    key.position.set(-2.2, 3, 3);
    const rim = new DirectionalLight("#cfe4ff", 1.7);
    rim.position.set(2.5, 1.5, -3);
    this.camera.add(key, rim, key.target, rim.target);
    this.scene.add(this.camera, this.shadow);
    this.bind();
  }

  /** The light that comes from all around. */
  private surround() {
    const pmrem = new PMREMGenerator(this.renderer);
    this.scene.environment?.dispose();
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.42;
    pmrem.dispose();
  }

  /** A busy graphics card can drop everything it holds. Meshes come back by themselves, but this light was drawn on the card. */
  private restore = () => {
    if (this.gone) return;
    this.surround();
    this.wake();
  };

  async show(view: View): Promise<void> {
    if (view.organ !== this.view.organ || !view.follow) this.settle();
    this.view = view;
    this.asleep = false;
    this.measure();
    const organ = view.organ ? VIEWS[view.organ] : undefined;
    const sex = organ?.sex ?? "male";
    await this.load(sex);
    if (this.view !== view) return; // a newer view arrived while loading
    // The other body takes over exactly as this one looks now, so the change cannot be seen.
    if (sex !== this.sex)
      for (const [id, p] of this.bodies[sex]!.parts) {
        const same = this.bodies[this.sex]?.parts.get(id);
        p.glass.value = same?.glass.value ?? 1;
        p.glow.value = same?.glow.value ?? 0;
      }
    this.sex = sex;
    for (const [key, body] of Object.entries(this.bodies)) body.group.visible = key === sex;
    this.aim(organ);
    if (!this.started) {
      this.started = true;
      Object.assign(this.now, { x: this.place.x, y: this.place.y });
      for (const p of this.bodies[sex]!.parts.values()) p.glass.value = p.target;
      if (view.intro && !this.still && !this.hurry) this.gather();
      if (this.act === "none") this.later();
    }
    this.wake();
  }

  /** The body starts as a sea of light and rises out of it. */
  private gather() {
    const { group, parts, box } = this.bodies[this.sex]!;
    // The real body is prepared in the background, so the points never stop for it.
    for (const p of parts.values()) p.material.transparent = p.target > 0;
    const ready = () => {
      this.set = true;
      group.visible = true;
      if (this.hurry) this.reveal();
    };
    this.renderer.compileAsync(group, this.camera, this.scene).then(ready, ready);
    group.visible = false;
    const chosen = [...parts].filter(([id]) => id === "skin" || !UNSEEN.has(id));
    const count = window.innerWidth < 860 ? 26000 : 60000;
    const height = this.renderer.getDrawingBufferSize(new Vector2()).y;
    this.cloud = makeCloud(
      chosen.map(([id, p]) => ({ mesh: p.mesh, box: p.box, skin: id === "skin", color: id === "skin" ? "#7fe9d4" : (TISSUE[id] ?? TISSUE.colon).color })),
      box,
      this.shown,
      count,
      height * 0.0125,
    );
    this.scene.add(this.cloud.points);
    this.shown.value.x = 10;
    this.act = "gather";
    this.acted = 0;
    // Starts further back and drifts in.
    this.now.distance = this.goal.distance * 1.5;
    this.now.lift = 0.2;
  }

  /** The scan line runs down the window and leaves the real body behind it. */
  reveal() {
    this.hurry = true;
    if (this.act !== "gather" || !this.set) return;
    this.act = "sweep";
    this.acted = 0;
    this.wake();
  }

  private play(dt: number) {
    const cloud = this.cloud!;
    this.acted += dt;
    cloud.time.value += dt;
    // Leaves gently and arrives gently. In the sweep whatever is still under way hurries home.
    const t = Math.min(1, this.acted / GATHER);
    const goal = this.act === "gather" ? t * t * (3 - 2 * t) : 1;
    cloud.form.value = Math.max(cloud.form.value, this.act === "gather" ? goal : damp(cloud.form.value, 1, 6, dt));
    if (this.act === "gather") {
      if (this.set && this.acted > GATHER + STAND) {
        this.acted = -1e9;
        this.onGathered?.();
      }
      return;
    }
    const done = Math.min(1, this.acted / SWEEP);
    const line = done * done * (3 - 2 * done);
    const { now } = this;
    const high = 2 * Math.tan(MathUtils.degToRad(FOV / 2)) * now.distance;
    this.shown.value.x = now.target.y + (now.y - line) * high;
    this.scan.value.set(this.shown.value.x, 1);
    this.onLine?.(line * this.renderer.getSize(new Vector2()).y);
    if (done < 1) return;
    this.act = "none";
    this.shown.value.x = -10;
    this.scan.value.y = 0;
    this.scene.remove(cloud.points);
    cloud.dispose();
    this.cloud = undefined;
    this.later();
  }

  /** Gets the other body ready once nothing is going on, because that can hold up the picture. */
  private later() {
    this.spare = window.setTimeout(() => void this.prepare(this.sex === "male" ? "female" : "male"), 1500);
  }

  sleep() {
    this.asleep = true;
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
    // A new size empties the canvas too.
    if (this.started) this.renderer.render(this.scene, this.camera);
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
    this.canvas.removeEventListener("webglcontextrestored", this.restore);
    clearTimeout(this.spare);
    cancelAnimationFrame(this.frame);
    this.canvas.onpointerdown = this.canvas.onpointermove = this.canvas.onpointerup = this.canvas.onpointercancel = this.canvas.onpointerleave = null;
    this.probe.dispose();
    this.cloud?.dispose();
    this.paints.forEach((p) => p.material.dispose());
    this.shadow.geometry.dispose();
    (this.shadow.material as MeshBasicMaterial).map?.dispose();
    (this.shadow.material as MeshBasicMaterial).dispose();
    for (const body of Object.values(this.bodies))
      for (const p of body.parts.values()) {
        p.mesh.geometry.dispose();
        p.material.dispose();
      }
    this.scene.environment?.dispose();
    this.renderer.dispose();
  }

  /** Fetches the other body and gets its shaders ready while nothing is happening, so that moving to it is smooth. */
  private async prepare(sex: Sex) {
    if ((navigator as { connection?: { saveData?: boolean } }).connection?.saveData) return;
    await this.load(sex).catch(() => undefined);
    const body = this.bodies[sex];
    if (!body || this.gone || sex === this.sex) return;
    for (const see of [false, true]) {
      body.parts.forEach((p) => {
        p.material.transparent = see;
        p.material.needsUpdate = true;
      });
      // Off the main thread. Drawing it once instead would freeze the page for seconds.
      await this.renderer.compileAsync(body.group, this.camera, this.scene);
      if (this.gone || sex === this.sex) return;
    }
  }

  private load(sex: Sex) {
    return (this.loading[sex] ??= this.loader.loadAsync(`/anatomy/${sex}.glb`).then((file) => {
      const group = new Group();
      const parts = new Map<string, Part>();
      file.scene.updateMatrixWorld(true);
      for (const node of [...file.scene.children]) {
        const mesh = (node as Mesh).isMesh ? (node as Mesh) : (node.children[0] as Mesh);
        const id = node.name;
        const look = tissue(id, this.scan, this.shown);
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
      const solid = organ ? organ.show.includes(id) : !UNSEEN.has(id);
      part.target = solid ? 0 : 1;
      if (solid && organ && !organ.spot) box.union(part.box);
      if (id !== "skin" || !organ?.spot || !solid) part.spot.value.set(0, 0, 0, 0);
      else part.spot.value.set((min.x + max.x) / 2 + (organ.aside ?? 0), max.y - organ.spot[0] * tall, (min.z + max.z) / 2, organ.spot[1] * 0.7);
    }
    let size: Vector3;
    this.shadow.position.set((min.x + max.x) / 2, min.y - 0.004, (min.z + max.z) / 2);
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
      this.hover(undefined, 0, 0);
      this.hand.spin = 0;
    };
    this.canvas.onpointermove = (e) => {
      if (!this.hand.held) return this.look(e);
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
      this.free = performance.now() + (from.moved < 6 ? 0 : WAIT);
      if (from.moved < 6 && e.type === "pointerup" && this.act === "none") this.onPick?.(this.organAt(e));
      this.wake();
    };
    this.canvas.addEventListener("webglcontextrestored", this.restore);
    this.canvas.onpointerup = release;
    this.canvas.onpointercancel = release;
    this.canvas.onpointerleave = () => this.hover(undefined, 0, 0);
  }

  /** Lights up an organ from outside, such as a row in a list. */
  light(organ?: string) {
    this.lit = organ;
    this.wake();
  }

  private look(e: PointerEvent) {
    // Finding what is under the mouse takes time, so not on every move.
    if (e.pointerType !== "mouse" || !this.onPick || this.act !== "none" || e.timeStamp - this.looked < 70) return;
    this.looked = e.timeStamp;
    const { offsetX, offsetY } = e;
    void this.under(offsetX, offsetY).then((organ) => {
      if (!this.gone && !this.hand.held && this.looked === e.timeStamp) this.hover(organ, offsetX, offsetY);
    });
  }

  /** The organ at a point, read back from the graphics card without waiting for it. Checking every triangle here is too slow for hovering. */
  private async under(x: number, y: number): Promise<string | undefined> {
    const body = this.bodies[this.sex];
    if (!body) return undefined;
    const parts = [...body.parts.values()];
    const before = parts.map((p) => [p.mesh.material, p.mesh.visible] as const);
    parts.forEach((p, i) => {
      const paint = (this.paints[i] ??= { material: new MeshBasicMaterial({ side: DoubleSide, toneMapped: false }) });
      paint.organ = ORGAN_OF[p.mesh.userData.id as string];
      paint.material.color.setRGB((i + 1) / 255, 0, 0);
      p.mesh.material = paint.material;
      p.mesh.visible = this.reachable(p);
    });
    const ground = this.shadow.visible;
    this.shadow.visible = false;
    const size = this.renderer.getSize(new Vector2());
    const view = { ...this.camera.view! };
    this.camera.setViewOffset(size.x, size.y, view.offsetX + x, view.offsetY + y, 1, 1);
    this.renderer.setRenderTarget(this.probe);
    this.renderer.clear();
    this.renderer.render(this.scene, this.camera);
    this.renderer.setRenderTarget(null);
    this.camera.setViewOffset(size.x, size.y, view.offsetX, view.offsetY, size.x, size.y);
    this.shadow.visible = ground;
    parts.forEach((p, i) => ([p.mesh.material, p.mesh.visible] = before[i]));
    const pixel = new Uint8Array(4);
    await this.renderer.readRenderTargetPixelsAsync(this.probe, 0, 0, 1, 1, pixel);
    return pixel[3] ? this.paints[pixel[0] - 1]?.organ : undefined;
  }

  private hover(organ: string | undefined, x: number, y: number) {
    if (organ !== this.hovered) {
      this.hovered = organ;
      this.canvas.style.cursor = organ ? "pointer" : "";
      this.wake();
    } else if (!organ) return;
    this.onHover?.(organ, x, y);
  }

  private organAt(e: PointerEvent): string | undefined {
    const body = this.bodies[this.sex];
    if (!body) return undefined;
    const r = this.canvas.getBoundingClientRect();
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), this.camera);
    const meshes = [...body.parts.values()].filter((p) => this.reachable(p)).map((p) => p.mesh);
    const [hit] = ray.intersectObjects(meshes, false);
    return hit && ORGAN_OF[hit.object.userData.id as string];
  }

  /** On the resting body only what is drawn can be pointed at. Around a chosen organ, its unseen neighbours can too. */
  private reachable(p: Part) {
    return p.mesh.userData.id !== "skin" && (!!this.view.organ || p.target === 0);
  }

  private wake() {
    if (!this.frame) this.last = performance.now();
    this.next();
  }

  private next() {
    if (!this.frame && !this.gone && !this.asleep) this.frame = requestAnimationFrame(this.step);
  }

  private step = (time: number) => {
    this.frame = 0;
    const dt = MathUtils.clamp((time - this.last) / 1000, 0, 0.1);
    this.last = time;
    this.slow = damp(this.slow, dt > 0.022 ? 1 : 0, 5, dt);
    const { now, goal, hand } = this;
    const speed = this.still ? 1000 : this.act === "none" ? 3.6 : 0.95;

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

    const playing = this.act !== "none";
    if (playing) this.play(dt);
    const resting = !this.view.organ && !playing;
    const turning = !this.still && !hand.held && !this.hovered && time > this.free;
    this.pace = this.hovered || hand.held ? 0 : damp(this.pace, turning ? 1 : 0, 2, dt);
    this.turned += (this.pace * dt * 2 * Math.PI) / ROUND;
    const ground = this.shadow.material as MeshBasicMaterial;
    ground.opacity = damp(ground.opacity, resting ? 1 : 0, speed, dt);
    this.shadow.visible = ground.opacity > 0.01;

    let busy = playing || Math.abs(ground.opacity - Number(resting)) > 0.01 || hand.held || Math.abs(hand.spin) > 0.01;
    busy ||= now.target.distanceTo(goal.target) > 0.0003 || Math.abs(now.distance - goal.distance) > 0.0008;
    busy ||= Math.abs(now.turn - turn) > 0.0008 || Math.abs(now.lift - goal.lift) > 0.0008 || Math.abs(now.x - this.place.x) + Math.abs(now.y - this.place.y) > 0.0005;
    busy ||= Math.abs(scan.x - this.scanGoal.x) > 0.0003 || Math.abs(scan.y - this.scanGoal.y) > 0.004;
    const lit = this.hovered ?? this.lit;
    for (const p of this.bodies[this.sex]?.parts.values() ?? []) {
      const glow = lit && ORGAN_OF[p.mesh.userData.id as string] === lit ? 1 : 0;
      p.glow.value = damp(p.glow.value, glow, 9, dt);
      if (Math.abs(p.glow.value - glow) < 0.01) p.glow.value = glow;
      else busy = true;
      p.glass.value = damp(p.glass.value, p.target, speed * 1.3, dt);
      if (Math.abs(p.glass.value - p.target) < 0.004) p.glass.value = p.target;
      else busy = true;
      const solid = p.glass.value < 0.02 && p.spot.value.w === 0;
      if (p.material.transparent === solid) {
        p.material.transparent = !solid;
        p.material.needsUpdate = true;
      }
      p.material.depthWrite = p.glass.value < 0.35;
      p.mesh.visible = p.glass.value < 1 || p.glow.value > 0 || LANDMARKS.has(p.mesh.userData.id as string);
    }

    const angle = now.turn + hand.turn + this.turned;
    const lift = MathUtils.clamp(now.lift + hand.lift, -1.2, 1.35);
    this.camera.position.set(Math.sin(angle) * Math.cos(lift), Math.sin(lift), Math.cos(angle) * Math.cos(lift)).multiplyScalar(now.distance).add(now.target);
    this.camera.lookAt(now.target);
    const size = this.renderer.getSize(new Vector2());
    this.camera.setViewOffset(size.x, size.y, (0.5 - now.x) * size.x, (0.5 - now.y) * size.y, size.x, size.y);
    // Before drawing, because a change of sharpness empties the canvas.
    if (busy && !this.soft && this.slow > 0.6) this.sharpen(false);
    else if (!busy && this.soft) this.sharpen(true);
    this.renderer.render(this.scene, this.camera);
    if (busy || turning || this.free > time) this.next();
  };

  private sharpen(on: boolean) {
    this.soft = !on;
    this.slow = 0;
    this.renderer.setPixelRatio(on ? this.sharp : Math.max(0.75, this.sharp * 0.65));
  }

  /** Lets go of any turning by hand, so the next view is seen from its own best angle. */
  private settle() {
    this.now.turn += this.hand.turn + this.turned;
    this.turned = 0;
    this.now.lift += this.hand.lift;
    Object.assign(this.hand, { turn: 0, lift: 0, spin: 0 });
  }
}
