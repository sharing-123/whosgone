// Every scene is a pure function of u in [0, 1), so each one loops and can be recorded frame by frame.
// One figure is one person, one book is one person, one bell is one simulated data set.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const TAU = Math.PI * 2, mix = THREE.MathUtils.lerp;
const V = (x, y, z) => new THREE.Vector3(x, y, z), C = x => new THREE.Color(x);
const clamp = x => Math.min(1, Math.max(0, x));
export const ease = (u, a, b) => { const x = clamp((u - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10); };
const hash = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
const during = (a, b) => u => ease(u, a, a + 0.05) * (1 - ease(u, b - 0.04, b));
const pct = x => Math.round(x * 100) + '%', num = x => x.toLocaleString('en');
const CHAMPAGNE = C(0xf2c987), ROSE = C(0x8d3f55), PALE = C(0xe9c3c4), GHOST = C(0xffa9bb);

const metal = (color = 0xe8c48c, o = {}) => new THREE.MeshPhysicalMaterial({ color, metalness: 1, roughness: 0.24, clearcoat: 0.6, ...o });
const stone = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0x2a0f1b, metalness: 0.1, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.12, ...o });
const crystal = (o = {}) => new THREE.MeshPhysicalMaterial({ metalness: 0.15, roughness: 0.2, clearcoat: 1, clearcoatRoughness: 0.1, iridescence: 0.35, iridescenceIOR: 1.5, ...o });
// Real refraction: the scene behind is bent and split into colours.
const glass = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xfff2ee, transmission: 1, thickness: 0.7, ior: 1.5, dispersion: 4, roughness: 0.03, metalness: 0, clearcoat: 1, attenuationColor: C(0xf0b8c0), attenuationDistance: 5, ...o });
const mist = (o = {}) => new THREE.MeshBasicMaterial({ transparent: true, opacity: 0.42, depthWrite: false, blending: THREE.AdditiveBlending, ...o });

function mesh(geometry, material, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geometry, material); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; return m;
}
const slab = (w, h, d, x, y, z, m = stone()) => mesh(new RoundedBoxGeometry(w, h, d, 3, Math.min(w, h, d) * 0.18), m, x, y, z);
const person = new THREE.LatheGeometry([[0, 0], [0.30, 0], [0.31, 0.05], [0.19, 0.34], [0.23, 0.56], [0.13, 0.66], [0.07, 0.7], [0.14, 0.78], [0.15, 0.86], [0.09, 0.96], [0, 1]].map(p => new THREE.Vector2(...p)), 10);

function many(count, geometry, material) {
  const it = new THREE.InstancedMesh(geometry, material, count), o = new THREE.Object3D();
  it.frustumCulled = false; it.castShadow = !material.transparent; it.receiveShadow = !material.transparent;
  for (let i = 0; i < count; i++) it.setColorAt(i, PALE);
  it.put = (i, x, y, z, s, c, rx = 0, ry = 0, rz = 0, sy = s, sz = s) => { o.position.set(x, y, z); o.scale.set(Math.max(s, 1e-4), Math.max(sy, 1e-4), Math.max(sz, 1e-4)); o.rotation.set(rx, ry, rz); o.updateMatrix(); it.setMatrixAt(i, o.matrix); if (c) it.setColorAt(i, c); };
  it.done = () => { it.instanceMatrix.needsUpdate = true; it.instanceColor.needsUpdate = true; };
  return it;
}

export function arch(w, h, m = metal(), depth = 0.34) {
  const r = w / 2, t = 0.16, s = new THREE.Shape();
  s.moveTo(-r - t, 0); s.lineTo(-r - t, h); s.absarc(0, h, r + t, Math.PI, 0, true); s.lineTo(r + t, 0); s.lineTo(r, 0); s.lineTo(r, h); s.absarc(0, h, r, 0, Math.PI, false); s.lineTo(-r, 0);
  return mesh(new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: true, bevelSize: 0.03, bevelThickness: 0.03, bevelSegments: 3, curveSegments: 48 }), m);
}

// Gives each person a group, and whether each step lost them, in a fixed shuffled order.
function crowd(demo) {
  const [first, second] = demo.steps, ages = s => s.groups.filter(g => g.column === 'age'), people = [];
  ages(first).forEach((g, k) => { const n2 = ages(second)[k]; for (let j = 0; j < g.n; j++) people.push({ old: k === 2, k, gone: j < g.lost ? 1 : j < g.lost + n2.lost ? 2 : 0 }); });
  return people.map((p, i) => [hash(i, 9), p]).sort((a, b) => a[0] - b[0]).map(x => x[1]);
}

// ------------------------------------------------------------ 1. everybody climbs, some stop at each door
export function stairs({ demo }) {
  const g = new THREE.Group(), people = crowd(demo), n = people.length, [a, b] = demo.steps;
  const solid = many(n, person, crystal()), ghosts = many(a.lost + b.lost, person, mist({ opacity: 0.15 }));
  g.add(solid, ghosts);
  const level = [{ y: 0.02, z: 4.4 }, { y: 1.55, z: -1.9 }, { y: 3.1, z: -8.2 }], wide = 13;
  g.add(slab(wide + 1, 1.5, 6.0, 0, 0.78, -1.9), slab(wide + 1, 3.05, 6.0, 0, 1.55, -8.2));
  for (const k of [1, 2]) for (let s = 0; s < 3; s++) g.add(slab(6.4, 0.38 * (3 - s), 0.26, 0, level[k - 1].y + 0.19 * (3 - s), level[k].z + 3.14 + s * 0.24, stone({ color: 0x4a1f30 })));
  for (const k of [1, 2]) { const d = arch(5.2, 1.5); d.position.set(0, level[k].y - 0.03, level[k].z + 2.75); g.add(d); }
  const cols = 100, slot = (k, i, total) => { const rows = Math.ceil(total / cols), r = Math.floor(i / cols); return [(i % cols - (cols - 1) / 2) * 0.128 + (r % 2) * 0.05, level[k].y, level[k].z + 2.3 - r * (4.9 / rows)]; };
  const ledge = [6.75, 6.75];
  const seat = (k, j, total) => { const c = 14, r = Math.floor(j / c); return [7.5 + (j % c) * 0.2, level[k].y - 0.02, level[k].z + 2.6 - r * 0.145]; };
  g.add(slab(3.1, 1.5, 5.6, 8.8, 0.76, -1.75, stone({ color: 0x1d0a13 })), slab(3.1, 3.05, 5.6, 8.8, 1.53, -8.05, stone({ color: 0x1d0a13 })));
  const count = [0, 0, 0], lost = [0, 0, 0];
  people.forEach((p, i) => { p.s0 = slot(0, i, n); if (p.gone !== 1) p.s1 = slot(1, count[1]++, a.out); if (!p.gone) p.s2 = slot(2, count[2]++, b.out); if (p.gone) p.seat = seat(p.gone, lost[p.gone]++, 0); });
  // The old stand together at the front of each ledge, so their share can be seen.
  for (const k of [1, 2]) { const mine = people.filter(p => p.gone === k), seats = mine.map(p => p.seat); mine.sort((x, y) => y.old - x.old).forEach((p, j) => { p.seat = seats[j]; }); }
  let gi = 0; people.forEach(p => { if (p.gone) p.gi = gi++; });
  const old = b.groups.find(x => x.label.startsWith('75')), lostOld = old.lost;
  const tags = [
    { text: `${num(n)} people`, cls: 'big', at: V(0, 0.15, 8.2), show: during(0.02, 0.2) },
    { text: `${a.lost} not enrolled`, cls: 'rose', at: V(8.0, 0.5, 2.2), show: during(0.36, 0.95) },
    { text: `${b.lost} without a walking test`, cls: 'rose', at: V(7.0, 5.0, -7), show: during(0.68, 0.95) },
    { text: `${lostOld} of them aged 75 or over`, cls: 'gold', at: V(7.0, 6.1, -7), show: during(0.74, 0.95) },
    { text: `${num(b.out)} left`, cls: 'big', at: V(-5.5, 4.9, -7), show: during(0.72, 0.95) }];
  const c = C(0), size = 0.27;
  const walk = (p, from, to, t) => { const e = ease(t, 0, 1), squeeze = 1 - 0.62 * Math.sin(Math.PI * e) ** 2; return [mix(from[0], to[0], e) * squeeze, mix(from[1], to[1], ease(e, 0.3, 0.7)) + Math.abs(Math.sin(e * 26 + p.k)) * 0.035 * Math.sin(Math.PI * e), mix(from[2], to[2], e)]; };
  return { group: g, tags, camera: [1.9, 9.9, 24.0], look: [1.35, 1.5, -1.6], update(u) {
    const vanish = ease(u, 0.955, 0.995), appear = ease(u, 0, 0.035);
    people.forEach((p, i) => {
      const d = 0.16 * (p.s0[2] < 2 ? 0 : (p.s0[2] - 2) / 5) + 0.05 * hash(i, 2), t1 = clamp((u - 0.12 - d * 0.7) / 0.16), t2 = clamp((u - 0.44 - d * 0.7) / 0.16);
      let [x, y, z] = p.s0, s = size * appear * (1 - vanish), ghost = 0, lift = 0;
      if (p.gone === 1) { [x, y, z] = walk(p, p.s0, [p.s0[0] * 0.4, level[0].y, level[1].z + 3.9], t1); ghost = ease(u, 0.3, 0.36 + 0.04 * hash(i, 4)); }
      else { [x, y, z] = walk(p, p.s0, p.s1, t1); if (p.gone === 2) { if (t2) [x, y, z] = walk(p, p.s1, [p.s1[0] * 0.4, level[1].y, level[2].z + 3.9], t2); ghost = ease(u, 0.62, 0.68 + 0.04 * hash(i, 4)); } else if (t2) [x, y, z] = walk(p, p.s1, p.s2, t2); }
      c.copy(p.old ? CHAMPAGNE : ROSE).lerp(PALE, p.old ? 0 : 0.12 * hash(i, 3));
      solid.put(i, x, y, z, s * (1 - ghost), c, 0, hash(i, 1) * TAU);
      if (p.gone) { const q = p.seat, h = Math.sin(Math.PI * ghost); ghosts.put(p.gi, mix(x, q[0], ghost), mix(y, q[1], ghost) + h * (1.2 + hash(i, 5)), mix(z, q[2], ghost), ghost > 0.001 ? size * 1.05 * (1 - vanish) * (1 - 0.55 * h) : 0, p.old ? CHAMPAGNE : GHOST, 0, h * 5); }
    });
    solid.done(); ghosts.done();
  } };
}

// ------------------------------------------------------------ 2. the three age groups, and the part of each that went
export function ages({ demo }) {
  const g = new THREE.Group(), step = demo.steps[1], groups = step.groups.filter(x => x.column === 'age'), total = step.in;
  const solid = many(total - step.lost, person, crystal()), ghosts = many(step.lost, person, mist({ opacity: 0.16 })), tags = [];
  g.add(solid, ghosts);
  const seats = []; let x0 = -6.35;
  // Equal width per block, so depth shows how many people there are and the pale part how many went.
  groups.forEach((q, k) => {
    const cols = 36, gap = 0.108, w = cols * gap, rows = Math.ceil(q.n / cols), x = x0 + w / 2;
    g.add(slab(w + 0.3, 0.36, rows * 0.108 + 0.4, x, 0.18, 3.4 - rows * 0.054, stone({ color: k === 2 ? 0x47271f : 0x2a0f1b })));
    for (let i = 0; i < q.n; i++) seats.push({ k, gone: i < q.lost, x: x0 + (i % cols + 0.5) * gap, z: 3.4 - (Math.floor(i / cols) + 0.5) * 0.108 });
    tags.push({ text: q.label.replace('to under 75', 'to 74'), cls: '', at: V(x, 0.0, 4.35), show: during(0.04, 0.96) });
    tags.push({ text: `${pct(q.rate)} lost`, cls: 'big ' + (k === 2 ? 'gold' : 'rose'), at: V(x, -0.0, 5.35), show: during(0.34 + k * 0.07, 0.95) });
    x0 += w + 0.36;
  });
  let a = 0, b = 0; seats.forEach(s => { s.i = s.gone ? b++ : a++; });
  return { group: g, tags, camera: [0.3, 9.6, 16.2], look: [0.25, 0.1, 0.6], update(u) {
    const vanish = ease(u, 0.96, 0.995), rise = u2 => ease(u, 0.0 + u2, 0.1 + u2);
    seats.forEach((s, i) => {
      const wave = 0.05 * (s.x + 7) / 14, size = 0.235 * rise(wave) * (1 - vanish);
      if (!s.gone) solid.put(s.i, s.x, 0.36, s.z, size, s.k === 2 ? CHAMPAGNE : ROSE, 0, hash(i) * TAU);
      else { const t = ease(u, 0.24 + s.k * 0.07 + hash(i, 1) * 0.1, 0.4 + s.k * 0.07 + hash(i, 1) * 0.12); ghosts.put(s.i, s.x, 0.36 + t * 1.25 + 0.05 * Math.sin(u * TAU + i) * t, s.z, size * (1 + 0.1 * t), s.k === 2 ? CHAMPAGNE : GHOST, 0, t * 3); }
    });
    solid.done(); ghosts.done();
  } };
}

// ------------------------------------------------------------ 3. NHANES, one book for each adult examined
export function library({ nhanes }) {
  const g = new THREE.Group(), step = nhanes.steps.at(-1), tags = [], order = ['below 9th grade', '9th to 11th grade', 'high school', 'some college', 'college degree'];
  const groups = order.map(l => step.groups.find(x => x.label === l)), cols = 44, bw = 0.05, shelf = 0.185, books = [], frame = metal(0xc79a63, { roughness: 0.35 });
  groups.forEach((q, k) => {
    const w = cols * bw, x = (k - 2) * (w + 0.42), rows = Math.ceil(q.n / cols), h = rows * shelf;
    g.add(slab(w + 0.2, h + 0.12, 0.08, x, h / 2 + 0.08, -0.32, stone({ color: 0x1b0911 })));
    for (const s of [-1, 1]) g.add(slab(0.07, h + 0.2, 0.52, x + s * (w / 2 + 0.07), h / 2 + 0.08, -0.08, frame));
    for (let r = 0; r <= rows; r++) g.add(slab(w + 0.1, 0.018, 0.46, x, r * shelf + 0.05, -0.1, frame));
    const seat = [...Array(q.n).keys()].map(i => [hash(i + k * 5000, 6), i]).sort((a, b) => a[0] - b[0]).map(p => p[1]);
    seat.forEach((i, j) => books.push({ k, gone: j < q.lost, x: x - w / 2 + (i % cols + 0.5) * bw, y: Math.floor(i / cols) * shelf + 0.062, h: 0.115 + 0.035 * hash(i, 2), t: hash(i, 3) }));
    tags.push({ text: ['below 9th', '9th to 11th', 'high school', 'some college', 'degree'][k], cls: 'tight', at: V(x, -0.32, 0.6), show: during(0.03, 0.96) });
    tags.push({ text: pct(q.rate), cls: 'big ' + (q.flagged ? 'gold' : 'rose'), at: V(x, h + 0.5, 0), show: during(0.5 + k * 0.03, 0.95) });
  });
  const box = new THREE.BoxGeometry(1, 1, 1); box.translate(0, 0.5, 0);
  const it = many(books.length, box, crystal({ roughness: 0.42, iridescence: 0 })), shades = [0x7c2f47, 0x5b2036, 0x9a5264, 0x6e4a3a, 0xb98a5e].map(C), c = C(0);
  g.add(it);
  return { group: g, tags, camera: [0.8, 4.3, 18.4], look: [0, 3.5, 0], update(u) {
    const back = ease(u, 0.955, 0.998);
    books.forEach((b, i) => {
      const t = b.gone ? ease(u, 0.1 + 0.32 * b.t, 0.24 + 0.32 * b.t) * (1 - back) : 0;
      c.copy(shades[Math.floor(hash(i, 4) * 5)]).lerp(GHOST, Math.min(1, t * 2));
      const s = t > 0.55 ? 1 - (t - 0.55) / 0.45 : 1;
      it.put(i, b.x, b.y + (t > 0.4 ? (t - 0.4) * 1.0 : 0), -0.1 + t * 1.7, bw * 0.84 * s, c, 0, 0, t * 0.5, b.h * s, 0.3 * s);
    });
    it.done();
  } };
}

// ------------------------------------------------------------ 4. forty harmless data sets, twice. A bell rings for a false alarm
export function bells({ novelty, simulation }) {
  const g = new THREE.Group(), n = novelty.runs, rings = [novelty.SimilarRemovalProbabilitiesFor, simulation.same_as_mlinspect.whosgone], tags = [];
  const shape = new THREE.LatheGeometry([[0, 0], [0.09, -0.01], [0.17, -0.07], [0.2, -0.2], [0.23, -0.36], [0.33, -0.5], [0.335, -0.53], [0.3, -0.52], [0.2, -0.36], [0.16, -0.2], [0, -0.08]].map(p => new THREE.Vector2(...p)), 40);
  const quiet = metal(0x9d7b70, { side: THREE.DoubleSide, roughness: 0.3 }), loud = metal(0xffb27a, { side: THREE.DoubleSide, emissive: C(0xc2304f), emissiveIntensity: 0 });
  const all = [];
  rings.forEach((r, k) => {
    const cx = k ? 3.55 : -3.55, frame = metal(0xd9b27a);
    for (let row = 0; row < 5; row++) g.add(mesh(new THREE.CylinderGeometry(0.03, 0.03, 6.3, 12).rotateZ(Math.PI / 2), frame, cx, 5.9 - row * 1.02, 0));
    for (const s of [-1, 1]) { g.add(mesh(new THREE.CylinderGeometry(0.06, 0.09, 6.3, 20), frame, cx + s * 3.15, 3.1, 0)); g.add(mesh(new THREE.SphereGeometry(0.13, 24, 16), frame, cx + s * 3.15, 6.32, 0)); }
    const order = [...Array(n).keys()].map(i => [hash(i, 11 + k), i]).sort((a, b) => a[0] - b[0]).map(p => p[1]);
    order.forEach((i, j) => { const rung = j < r, b = mesh(shape, rung ? loud : quiet, cx - 2.66 + (i % 8) * 0.76, 5.88 - Math.floor(i / 8) * 1.02, 0); const clap = mesh(new THREE.SphereGeometry(0.055, 14, 10), b.material, 0, -0.55, 0); b.add(clap); b.userData = { rung, p: hash(i, 13) }; g.add(b); all.push(b); });
    tags.push({ text: k ? 'whosgone' : 'removal ratio, mlinspect', cls: '', at: V(cx, 6.95, 0), show: during(0.03, 0.97) });
    tags.push({ text: `${r} of ${n}`, cls: 'big ' + (k ? 'gold' : 'rose'), at: V(cx, 0.15, 1), show: during(0.3, 0.95) });
  });
  return { group: g, tags, camera: [0, 4.0, 19.4], look: [0, 3.4, 0], update(u) {
    const on = ease(u, 0.14, 0.26) * (1 - ease(u, 0.9, 0.98));
    loud.emissiveIntensity = on * 0.95;
    for (const b of all) b.rotation.z = b.userData.rung ? on * 0.5 * Math.sin(u * TAU * 9 + b.userData.p * 6) : 0;
  } };
}

// ------------------------------------------------------------ 5. how often a real gap is caught, for a group of 4%
export function columns({ simulation }) {
  const g = new THREE.Group(), rows = simulation.mar.filter(r => r.group === '4% group'), sizes = [300, 1000, 5000], extras = [0.05, 0.1, 0.15, 0.2, 0.3], tags = [], fills = [];
  const tall = 3.0;
  rows.forEach(r => {
    const i = sizes.indexOf(r.n), j = extras.indexOf(r.extra), x = (j - 2) * 2.05, z = 2.4 - i * 2.5, y = i * 1.5;
    if (!j) g.add(slab(11, 0.3 + y, 2.2, 0, (0.3 + y) / 2, z, stone({ color: [0x1f0b14, 0x2a0f1b, 0x3a1626][i] })));
    g.add(mesh(new THREE.CylinderGeometry(0.42, 0.42, tall, 48), glass({ thickness: 0.25, dispersion: 2 }), x, 0.3 + y + tall / 2, z));
    for (const e of [0, 1]) { const o = mesh(new THREE.TorusGeometry(0.43, 0.035, 12, 60).rotateX(Math.PI / 2), metal(), x, 0.32 + y + e * tall, z); g.add(o); }
    const f = mesh(new THREE.CylinderGeometry(0.34, 0.34, 1, 40).translate(0, 0.5, 0), crystal({ color: C(0x8d2f4c).lerp(C(0xf5c67e), r.caught), emissive: C(0x5c1026).lerp(C(0xa8621c), r.caught), emissiveIntensity: 0.55 }), x, 0.32 + y, z); g.add(f); fills.push([f, r.caught, i * 0.05 + j * 0.03]);
    tags.push({ text: pct(r.caught), cls: r.caught > 0.8 ? 'gold' : '', at: V(x, 0.3 + y + tall + 0.38, z), show: during(0.36 + i * 0.05 + j * 0.02, 0.95) });
    if (!i) tags.push({ text: `+${Math.round(r.extra * 100)} pts`, cls: 'dim', at: V(x, -0.45, z + 1.7), show: during(0.04, 0.97) });
    if (!j) tags.push({ text: `${num(r.n)} rows`, cls: 'dim', at: V(-6.5, 0.35 + y, z + 0.6), show: during(0.04, 0.97) });
  });
  return { group: g, tags, camera: [-2.0, 8.2, 18.6], look: [-0.5, 3.1, -0.4], update(u) {
    for (const [f, h, d] of fills) f.scale.y = Math.max(0.004, h * tall * ease(u, 0.08 + d, 0.36 + d) * (1 - ease(u, 0.95, 0.995)));
  } };
}

// ------------------------------------------------------------ 6. the same bias four times. The lamp shows how often it is seen
export function lamps({ simulation }) {
  const g = new THREE.Group(), tags = [{ text: 'loss reported in', cls: 'dim', at: V(0, 5.65, 0), show: during(0.4, 0.95) }], lit = [];
  simulation.mnar.forEach((r, k) => {
    const x = (k - 1.5) * 2.75, body = new THREE.CylinderGeometry(0.86, 0.62, 2.5, 6);
    g.add(slab(1.95, 0.5, 2.1, x, 0.25, 0), mesh(new THREE.CylinderGeometry(0.75, 0.95, 0.3, 6), metal(0x6b4636, { roughness: 0.45 }), x, 0.65, 0));
    const pane = mesh(body, glass({ thickness: 0.9, dispersion: 6, flatShading: true }), x, 2.05, 0); pane.castShadow = false; g.add(pane);
    g.add(mesh(new THREE.ConeGeometry(1.0, 0.8, 6), metal(0xa87f58, { roughness: 0.4 }), x, 3.7, 0), mesh(new THREE.TorusGeometry(0.17, 0.035, 12, 40), metal(), x, 4.25, 0));
    const core = mesh(new THREE.OctahedronGeometry(0.4, 0), new THREE.MeshStandardMaterial({ color: 0x3a1622, emissive: 0xffb869, emissiveIntensity: 0, roughness: 0.5 }), x, 2.05, 0); core.castShadow = false; g.add(core);
    const light = new THREE.PointLight(0xffb060, 0, 7); light.position.set(x, 2.1, 0.4); g.add(light); lit.push([core, light, r.caught, k]);
    // A ruler of one standard deviation, with the bead at the measured shift.
    g.add(slab(2.25, 0.05, 0.12, x, 0.62, 1.75, metal(0xb98a5e)));
    for (let i = 0; i <= 4; i++) g.add(slab(0.03, i % 2 ? 0.12 : 0.22, 0.05, x - 1.1 + i * 0.55, 0.72, 1.75, metal()));
    const bead = mesh(new THREE.SphereGeometry(0.14, 32, 20), crystal({ color: 0xe0607f, emissive: 0x6d1530 }), x, 0.86, 1.8); g.add(bead); lit[k].push(bead, x, r.bias_sd);
    tags.push({ text: pct(r.caught), cls: 'big ' + (r.caught ? 'gold' : 'rose'), at: V(x, 4.95, 0), show: during(0.4 + k * 0.05, 0.95) });
    tags.push({ text: `age link ${r.link}`, cls: '', at: V(x, 0.12, 2.6), show: during(0.03, 0.97) });
  });
  return { group: g, tags, camera: [0, 4.0, 17.2], look: [0, 2.6, 0], update(u) {
    for (const [core, light, caught, k, bead, x, bias] of lit) {
      const t = ease(u, 0.3 + k * 0.05, 0.46 + k * 0.05) * (1 - ease(u, 0.94, 0.995));
      core.material.emissiveIntensity = t * caught * 5; light.intensity = t * caught * 26; core.rotation.y = u * TAU;
      bead.position.x = x + bias * 2.2 * ease(u, 0.06, 0.24) * (1 - ease(u, 0.94, 0.995));
    }
  } };
}

// ------------------------------------------------------------ 7. the flow diagram, as plates of glass
export function flow({ demo }) {
  const g = new THREE.Group(), [a, b] = demo.steps, tags = [], plates = [];
  const plate = (x, y, w, h, d, lines, flagged) => {
    const p = new THREE.Group(); p.position.set(x, y, 0);
    const pane = mesh(new RoundedBoxGeometry(w, h, 0.22, 5, 0.1), glass({ thickness: 0.5, color: flagged ? 0xffcf8e : 0xf3b6c2, attenuationColor: C(flagged ? 0xf0a03c : 0xe8a3b2), attenuationDistance: 2.4, emissive: flagged ? 0x6b3a12 : 0x4a1626, emissiveIntensity: 0.55 })); p.add(pane);
    const edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w + 0.02, h + 0.02, 0.24)), new THREE.LineBasicMaterial({ color: flagged ? 0xf6cf92 : 0xb77f8d })); p.add(edge);
    g.add(p); plates.push([p, d, y]);
    lines.forEach(([text, cls], i) => tags.push({ text, cls, at: V(x, y + ((lines.length - 1) / 2 - i) * 0.56, 0.3), show: during(d + 0.05, 0.95) }));
  };
  plate(-2.6, 6.2, 3.7, 1.35, 0.03, [['People assessed', ''], [num(a.in), 'big']]);
  plate(2.5, 4.75, 4.3, 1.3, 0.14, [['Not enrolled', ''], [`${a.lost} lost`, 'rose']]);
  plate(-2.6, 3.3, 3.7, 1.35, 0.25, [['Remaining', ''], [num(a.out), 'big']]);
  plate(2.5, 1.95, 4.3, 1.85, 0.36, [['No walking test', ''], [`${b.lost} lost`, 'rose'], [`75 and over lost ${pct(b.groups.find(x => x.label.startsWith('75')).rate)}`, 'gold']], true);
  plate(-2.6, 0.75, 3.7, 1.35, 0.47, [['Analysed', ''], [num(b.out), 'big']]);
  // Beads behind the glass, so that it has something to bend.
  const beads = many(150, new THREE.IcosahedronGeometry(0.11, 2), crystal({ emissive: 0x3a1020 })); g.add(beads);
  const gold = metal(0xf0cf9a, { emissive: 0x5a3a18 }), rods = [];
  const rod = (x, y, len, across, d) => { const geo = new THREE.CylinderGeometry(0.03, 0.03, 1, 12); geo.translate(0, -0.5, 0); const m = mesh(geo, gold, x, y, 0); if (across) m.rotation.z = Math.PI / 2; g.add(m); rods.push([m, len, d]); };
  rod(-2.6, 5.52, 1.54, false, 0.12); rod(-2.6, 4.75, 2.95, true, 0.14); rod(-2.6, 2.62, 1.19, false, 0.34); rod(-2.6, 1.95, 2.95, true, 0.36);
  return { group: g, tags, camera: [-2.4, 4.3, 16.8], look: [0, 3.35, 0], update(u) {
    const out = 1 - ease(u, 0.955, 0.995);
    for (const [p, d, y] of plates) { const t = ease(u, d, d + 0.12) * out; p.scale.setScalar(Math.max(t, 1e-3)); p.rotation.y = (1 - t) * 1.2 + 0.05 * Math.sin(u * TAU + y); }
    for (let i = 0; i < 150; i++) beads.put(i, (hash(i, 1) - 0.5) * 17, (hash(i, 2) * 8.5 + u * (i % 2 ? 8.5 : 17)) % 8.5, -3.5 - hash(i, 3) * 5, (0.5 + hash(i, 4)) * Math.sin(Math.PI * ((hash(i, 2) * 8.5 + u * (i % 2 ? 8.5 : 17)) % 8.5) / 8.5), i % 7 ? ROSE : CHAMPAGNE);
    beads.done();
    for (const [m, len, d] of rods) m.scale.y = Math.max(1e-3, len * ease(u, d, d + 0.1) * out);
  } };
}
