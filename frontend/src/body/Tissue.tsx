import { useEffect, useRef, type MutableRefObject } from "react";
import type { Act } from "./Body";
import { logger } from "../utils/logger";

const VERTEX = `attribute vec2 at; void main() { gl_Position = vec4(at, 0.0, 1.0); }`;

/** Soft folds, lit from where the body stands. One shape with two sets of colours: day above the scan line, night below it. */
const FRAGMENT = `
precision highp float;
uniform vec2 uSize, uLamp;
uniform float uTime, uLine, uTall;

float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fold(vec2 p) {
  vec2 q = p + 0.95 * vec2(noise(p * 0.8 + uTime * 0.035), noise(p * 0.8 + 9.0 - uTime * 0.03));
  float lie = noise(q * 0.85 + 3.0) * 2.0 + q.x * 0.35 - q.y * 0.22;
  return 0.5 + 0.5 * sin(lie * 5.2 + uTime * 0.05);
}

void main() {
  vec2 uv = gl_FragCoord.xy / uSize;
  float wide = uSize.x / uSize.y;
  vec2 p = vec2(uv.x * wide, uv.y) * 1.5;
  float e = 0.012;
  float h = fold(p);
  vec3 n = normalize(vec3(h - fold(p + vec2(e, 0.0)), h - fold(p + vec2(0.0, e)), e * 3.4));

  vec2 to = (uLamp - uv) * vec2(wide, 1.0);
  float far = length(to);
  vec3 light = normalize(vec3(to, 0.42));
  float lit = max(dot(n, light), 0.0);
  float shine = pow(max(dot(n, normalize(light + vec3(0.0, 0.0, 1.0))), 0.0), 22.0);
  float glow = exp(-far * far * 1.9);

  // Calm where the text stands: on the left, or on a phone below the body.
  float calm = uTall > 0.5 ? smoothstep(0.38, 0.62, uv.y) * 0.8 + 0.2 : smoothstep(0.3, 0.66, uv.x) * 0.85 + 0.15;

  float dim = mix(0.5, 1.0, calm);
  vec3 night = mix(vec3(0.010, 0.046, 0.050), vec3(0.020, 0.27, 0.235), lit * (0.20 + glow * 0.80) * dim);
  night += vec3(0.30, 0.72, 0.62) * shine * (0.10 + glow) * 0.24 * dim;
  night += vec3(0.02, 0.09, 0.13) * (1.0 - lit) * h * dim;

  vec3 day = vec3(0.933, 0.949, 0.945);
  day -= vec3(0.270, 0.125, 0.140) * (1.0 - lit) * calm * (0.45 + 0.55 * glow);
  day += vec3(0.055, 0.045, 0.045) * shine * calm;
  day += vec3(0.150, -0.020, -0.030) * h * (1.0 - lit) * glow * calm * 1.4;

  float y = (1.0 - uv.y) - uLine;
  vec3 color = mix(day, night, smoothstep(-0.001, 0.001, y));
  // The line lights the folds on both sides of it.
  color += vec3(0.02, 0.62, 0.48) * exp(-max(y, 0.0) * 16.0) * (0.12 + lit * 0.5) * step(0.0, y) * step(0.0, uLine);
  // Grain, so that slow gradients do not break into bands.
  color += (hash(gl_FragCoord.xy + fract(uTime)) - 0.5) / 128.0;
  gl_FragColor = vec4(color, 1.0);
}`;

/** The folds are soft, so half the pixels and half the frames look the same as all of them. */
const SCALE = 0.5;
const FRAME = 1000 / 30;

function start(canvas: HTMLCanvasElement) {
  const gl = canvas.getContext("webgl", { alpha: false, antialias: false, powerPreference: "low-power" });
  if (!gl) return;
  const program = gl.createProgram()!;
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]] as const) {
    const shader = gl.createShader(type)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    logger.warn("The background could not be drawn");
    return;
  }
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(gl.getAttribLocation(program, "at"), 2, gl.FLOAT, false, 0, 0);
  const [size, lamp, time, line, tall] = ["uSize", "uLamp", "uTime", "uLine", "uTall"].map((n) => gl.getUniformLocation(program, n));
  return (seconds: number, at: number) => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (canvas.width !== Math.ceil(w * SCALE) || canvas.height !== Math.ceil(h * SCALE)) {
      canvas.width = Math.ceil(w * SCALE);
      canvas.height = Math.ceil(h * SCALE);
      gl.viewport(0, 0, canvas.width, canvas.height);
    }
    const phone = w <= 860;
    gl.uniform2f(size, canvas.width, canvas.height);
    gl.uniform2f(lamp, phone ? 0.5 : 0.74, phone ? 0.66 : 0.56);
    gl.uniform1f(time, seconds);
    gl.uniform1f(line, at / h);
    gl.uniform1f(tall, phone ? 1 : 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}

/** What the homepage lies on, by night and by day. Without WebGL the plain colours behind it show instead. */
export function Tissue({ act, drawLine }: { act: Act; drawLine: MutableRefObject<((y: number) => void) | undefined> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const now = useRef(act);
  now.current = act;

  useEffect(() => {
    const el = canvas.current!;
    const draw = start(el);
    if (!draw) return;
    el.classList.add("on");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let last = -Infinity;
    let drawn = "";
    let frame = 0;
    const tick = (ms: number) => {
      frame = requestAnimationFrame(tick);
      const act = now.current;
      if (act === "dawn" || ms - last < FRAME - 2) return;
      const state = `${act} ${el.clientWidth} ${el.clientHeight}`;
      if (still && state === drawn) return;
      last = ms;
      drawn = state;
      draw(still ? 20 : 20 + ms / 1000, act === "night" ? -1 : el.clientHeight * 2);
    };
    frame = requestAnimationFrame(tick);
    // While the line runs, whoever moves it also draws this, so that both are always in the same place.
    drawLine.current = (y) => draw(20 + performance.now() / 1000, y);
    return () => {
      cancelAnimationFrame(frame);
      drawLine.current = undefined;
    };
  }, [drawLine]);

  return <canvas ref={canvas} className="tissue" aria-hidden="true" />;
}
