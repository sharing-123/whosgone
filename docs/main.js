import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import * as build from './scenes.js';

const data = await fetch('evidence.json').then(r => r.json());
await Promise.all(['400 40px "Bodoni Moda"', 'italic 400 40px "Bodoni Moda"', '500 20px "IBM Plex Mono"', '500 20px "Hanken Grotesk"'].map(f => document.fonts.load(f)));
const $ = s => document.querySelector(s), { ease } = build, num = x => x.toLocaleString('en'), pct = (x, d = 0) => (x * 100).toFixed(d) + '%';
const pair = (a, la, b, lb) => `<div class="pair"><div><b class="rose">${a}</b><span>${la}</span></div><div><b class="gold">${b}</b><span>${lb}</span></div></div>`;
const [enrol, drop] = data.demo.steps, old = drop.groups.find(g => g.label.startsWith('75')), adults = data.nhanes.steps.at(-1), school = adults.groups.find(g => g.label === 'below 9th grade');
const sim = data.simulation, blind = sim.mnar[0], worst = Math.max(...sim.mcar.map(r => r.rate));

const CHAPTERS = [
  { id: 'stairs', seconds: 11, html: () => `<h2>Two filters, and somebody <em>stays behind</em> at each</h2><p>A synthetic cohort climbs through a mask and a <code>dropna()</code>. Every figure is one person. Champagne marks those of 75 or over.</p>` },
  { id: 'ages', seconds: 8, html: () => `<h2><code>dropna()</code> took ${pct(drop.lost / drop.in)} of the rows and ${pct(old.rate)} of the <em>oldest</em></h2><p>The paler figures went. The share of people who had a fall slid from ${pct(data.demo.fell_before, 1)} to ${pct(data.demo.fell_after, 1)}, and pandas said nothing.</p>` },
  { id: 'library', seconds: 9, html: () => `<h2>The same thing in a <em>real</em> survey</h2><p>NHANES 2017 to 2018, one book per adult examined. Dropping incomplete rows removes those with the least schooling most often.</p>${pair(pct(school.rate), 'of adults below 9th grade', pct(school.rest), 'of everyone else')}` },
  { id: 'bells', seconds: 7, html: () => `<h2>Forty data sets with <em>nothing</em> wrong</h2><p>Values went missing at random, so every bell that rings is a false alarm. Across ${num(sim.reps)} larger simulations per setting, whosgone rang ${pct(worst, 1)} of the time at worst.</p>` },
  { id: 'columns', seconds: 8, html: () => `<h2>Small groups need <em>more rows</em></h2><p>How often a real gap is caught when the group is 4% of the data. With 300 rows a gap of 15 points is usually missed.</p>` },
  { id: 'lamps', seconds: 8, html: () => `<h2>What it <em>cannot</em> see</h2><p>Four times the value itself decides whether it is recorded, and the mean slips by ${Math.abs(blind.bias_sd).toFixed(2)} standard deviations. Unless that value is tied to a column you watch, the lamp stays dark.</p>` },
  { id: 'flow', seconds: 8, html: () => `<h2>The flow diagram <em>draws itself</em></h2><p><code>w.save("flow.svg")</code> writes the figure that CONSORT and STROBE ask for, with the exclusions counted for you.</p>` },
];

const capture = location.search.includes('capture');
const renderer = new THREE.WebGLRenderer({ canvas: $('#gl'), antialias: true, preserveDrawingBuffer: capture, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
const INK = new THREE.Color(0x12060c), scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(34, 1, 0.5, 190), GAP = 64;
scene.background = INK; scene.fog = new THREE.Fog(INK, 26, 74);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.62;

const key = new THREE.SpotLight(0xffe2bf, 900, 60, 0.62, 0.9, 1.7), rim = new THREE.DirectionalLight(0xff8fa8, 0.8), fill = new THREE.HemisphereLight(0xffd9c9, 0x2a0a18, 0.5);
key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -0.0004; key.shadow.normalBias = 0.03; key.shadow.radius = 7; key.shadow.camera.near = 6; key.shadow.camera.far = 50;
scene.add(key, key.target, rim, rim.target, fill);

// A polished floor: a true reflection, dimmed, with the soft shadows laid over it.
const floor = new Reflector(new THREE.PlaneGeometry(110, 640), { textureWidth: 1024, textureHeight: 1024, clipBias: 0.003, multisample: 4 });
floor.material.fragmentShader = `uniform sampler2D tDiffuse; varying vec4 vUv; varying float vDepth;
  void main(){ vec2 q = vUv.xy / vUv.w; vec3 c = vec3(0.0); float w = 0.0;
    for (int i = -3; i <= 3; i++) for (int j = -3; j <= 3; j++) { float k = exp(-float(i * i + j * j) * 0.16); c += texture2D(tDiffuse, q + vec2(float(i), float(j)) * 0.0016).rgb * k; w += k; }
    vec3 ink = vec3(${INK.toArray().join(',')}); float far = smoothstep(24.0, 66.0, vDepth);
    gl_FragColor = vec4(mix(ink * 1.25 + c / w * 0.2, ink, far), 1.0); }`;
floor.material.vertexShader = 'uniform mat4 textureMatrix; varying vec4 vUv; varying float vDepth; void main(){ vUv = textureMatrix * vec4(position, 1.0); vec4 m = modelViewMatrix * vec4(position, 1.0); vDepth = -m.z; gl_Position = projectionMatrix * m; }';
floor.rotation.x = -Math.PI / 2; floor.position.set(0, -0.02, -GAP * 3);
const shade = new THREE.Mesh(new THREE.PlaneGeometry(110, 640), new THREE.ShadowMaterial({ opacity: 0.5 })); shade.rotation.x = -Math.PI / 2; shade.position.set(0, -0.005, -GAP * 3); shade.receiveShadow = true;
scene.add(floor, shade);

// Velvet: a wide glow behind whatever is on stage.
const velvet = new THREE.Mesh(new THREE.PlaneGeometry(150, 70), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, fog: false,
  vertexShader: 'varying vec2 p; void main(){ p = uv - 0.5; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `varying vec2 p; float n(vec2 q){ return fract(sin(dot(q, vec2(12.9898, 78.233))) * 43758.5453); }
    void main(){ float r = length(p * vec2(2.0, 2.6)); float fold = 0.82 + 0.18 * sin(p.x * 95.0 + 2.0 * sin(p.x * 23.0)); vec3 c = vec3(0.115, 0.022, 0.046) * exp(-r * r * 3.2) * fold; gl_FragColor = vec4(c + (n(gl_FragCoord.xy) - 0.5) * 0.004, smoothstep(1.0, 0.45, r)); }` }));
scene.add(velvet);
const dust = new Float32Array(1400 * 3).map((_, i) => { const h = Math.abs(Math.sin(i * 91.7 + 3) * 43758.5) % 1; return [h * 34 - 17, h * 11, 20 - h * (GAP * 6 + 40)][i % 3]; });
const disc = Object.assign(document.createElement('canvas'), { width: 64, height: 64 }), pen = disc.getContext('2d'), soft = pen.createRadialGradient(32, 32, 0, 32, 32, 32);
soft.addColorStop(0, '#fff'); soft.addColorStop(0.3, '#ffffff99'); soft.addColorStop(1, '#fff0'); pen.fillStyle = soft; pen.fillRect(0, 0, 64, 64);
const dot = new THREE.CanvasTexture(disc);
const motes = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(dust, 3)), new THREE.PointsMaterial({ color: 0xffd7a6, size: 0.07, map: dot, transparent: true, opacity: 0.6, depthWrite: false, blending: THREE.AdditiveBlending })); scene.add(motes);

const sets = CHAPTERS.map((c, i) => { const s = build[c.id](data); s.group.position.z = -GAP * i; scene.add(s.group); return s; });
const gateMetal = new THREE.MeshPhysicalMaterial({ color: 0xe8c48c, metalness: 1, roughness: 0.25 });
for (let i = 1; i < CHAPTERS.length; i++) { const a = build.arch(9, 6.5, gateMetal, 0.6); a.position.set(0, 0, -GAP * i + 38); scene.add(a); }

const small = () => innerWidth <= 820;
const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }));
const lens = new BokehPass(scene, camera, { focus: 18, aperture: 0.0009, maxblur: 0.006 }), bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.32, 0.6, 0.88);
composer.addPass(new RenderPass(scene, camera)); composer.addPass(lens); composer.addPass(bloom); composer.addPass(new OutputPass());
let detail = 1;
function size() { const r = Math.min(devicePixelRatio, small() ? 1.5 : 2) * detail; renderer.setPixelRatio(r); composer.setPixelRatio(r); renderer.setSize(innerWidth, innerHeight, false); composer.setSize(innerWidth, innerHeight); }
addEventListener('resize', size); size();

const box = $('#tags'), v = new THREE.Vector3(), pointer = { x: 0, y: 0 };
let owner = -1, nodes = [];
function tags(i, u, alpha) {
  if (owner !== i) { box.innerHTML = ''; owner = i; nodes = sets[i].tags.map(t => { const d = document.createElement('div'); d.textContent = t.text; d.className = 't ' + (t.cls || ''); return box.appendChild(d); }); }
  sets[i].tags.forEach((t, k) => { v.copy(t.at).add(sets[i].group.position).project(camera); nodes[k].style.opacity = t.show(u) * alpha; nodes[k].style.transform = `translate(${((v.x + 1) / 2 * innerWidth).toFixed(1)}px, ${((1 - v.y) / 2 * innerHeight).toFixed(1)}px) translate(-50%, -50%)`; });
}

const side = i => i % 2 ? 'right' : 'left';
function pose(i, u) {
  const s = sets[i], z = -GAP * i, aspect = innerWidth / innerHeight, back = small() ? 2.62 : Math.max(1.16, 2.2 / aspect), look = new THREE.Vector3(...s.look), at = new THREE.Vector3(...s.camera).sub(look).multiplyScalar(back).add(look);
  at.applyAxisAngle(new THREE.Vector3(0, 1, 0), Math.sin(u * Math.PI * 2) * 0.035);
  return { at: at.add(new THREE.Vector3(0, 0, z)), look: look.add(new THREE.Vector3(0, 0, z)), shift: small() ? 0 : side(i) === 'left' ? 0.2 : -0.2 };
}
function draw(p, i, u, alpha, near) {
  const w = innerWidth, h = innerHeight;
  sets.forEach((s, k) => { s.group.visible = near.includes(k); });
  sets[i].update(u);
  camera.aspect = w / h; camera.position.copy(p.at); camera.position.x += pointer.x * 0.9; camera.position.y += pointer.y * 0.5; camera.lookAt(p.look);
  camera.setViewOffset(w, h, -p.shift * w, small() ? h * 0.2 : 0, w, h); camera.updateProjectionMatrix();
  key.position.set(p.look.x - 7, 17, p.look.z + 13); key.target.position.copy(p.look); rim.position.set(p.look.x + 9, 7, p.look.z - 14); rim.target.position.copy(p.look);
  velvet.position.set(p.look.x, 9, (p.stage ?? p.look.z) - 26); motes.position.z = 0;
  const far = camera.position.distanceTo(p.look); lens.uniforms.focus.value = far; scene.fog.near = far + 8; scene.fog.far = far + 56; motes.position.y = Math.sin(u * Math.PI * 2) * 0.25;
  camera.updateMatrixWorld(); tags(i, u, alpha); composer.render();
}
const panel = $('#panel');
let shown = '';
function write(html, cls, opacity = 1) { if (html !== shown) { panel.innerHTML = html; shown = html; } panel.className = cls; panel.style.opacity = opacity; }
function chapter(i, u) { document.body.className = side(i); draw(pose(i, u), i, u, 1, [i]); write(CHAPTERS[i].html(), side(i)); }

// One unbroken camera move. Between two chapters it flies over the first and through the gate to the next.
const HOLD = 0.72;
function travel(s, u) {
  const i = Math.min(CHAPTERS.length - 1, Math.max(0, Math.floor(s))), d = s - i, last = i === CHAPTERS.length - 1, t = last ? 0 : ease(d, HOLD, 1);
  if (!t) { chapterInJourney(i, u(i)); return; }
  const a = pose(i, u(i)), b = pose(i + 1, u(i + 1)), top = Math.max(sets[i].top, 5.2);
  const path = new THREE.CatmullRomCurve3([a.at, new THREE.Vector3(0, top, -GAP * i + 2), new THREE.Vector3(0, 4.6, -GAP * (i + 1) + 38.3), b.at], false, 'centripetal'), eye = new THREE.CatmullRomCurve3([a.look, new THREE.Vector3(0, 3.6, -GAP * i - 18), new THREE.Vector3(0, 3.6, -GAP * (i + 1) + 8), b.look], false, 'centripetal');
  const next = t > 0.5, p = { at: path.getPoint(t), look: eye.getPoint(t), shift: THREE.MathUtils.lerp(a.shift, b.shift, t), stage: b.look.z };
  sets[next ? i : i + 1].update(u(next ? i : i + 1));
  document.body.className = side(next ? i + 1 : i);
  draw(p, next ? i + 1 : i, u(next ? i + 1 : i), 0, [i, i + 1]);
  write(CHAPTERS[next ? i + 1 : i].html(), side(next ? i + 1 : i), next ? ease(t, 0.86, 1) : 1 - ease(t, 0, 0.12));
}
function chapterInJourney(i, u) { document.body.className = side(i); draw(pose(i, u), i, u, 1, [i]); write(CHAPTERS[i].html(), side(i)); }
sets.forEach(s => { s.group.updateWorldMatrix(true, true); s.update(0.5); s.top = new THREE.Box3().setFromObject(s.group).max.y + 1.2; if (!isFinite(s.top) || s.top > 14) s.top = 9; });

window.shot = {
  chapters: CHAPTERS.map(c => ({ id: c.id, seconds: c.seconds })),
  clip(id, u) { chapter(CHAPTERS.findIndex(c => c.id === id), u); },
  journey(t) { const end = CHAPTERS.length - 1 + HOLD, s = t * end * 0.99999; travel(s, i => Math.min(0.93, Math.max(0.06, 0.06 + 0.87 * (s - i + 0.12) / (HOLD + 0.2)))); },
  banner(u) { document.body.className = 'banner'; const p = pose(0, u); p.shift = 0.17; p.at.set(4.6 + Math.sin(u * Math.PI * 2) * 0.5, 6.4, 16.6); p.look.set(1.9, 2.3, -3.2); draw(p, 0, u, 0, [0]); write('<h1>whos<em>gone</em></h1><p>Tells you who disappears each time pandas drops rows.</p>', ''); },
};
if (!capture) {
  $('#scroll').style.height = CHAPTERS.length * 190 + 'vh';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let at = 0, before = 0, slow = 0;
  addEventListener('pointermove', e => { if (!still) { pointer.tx = e.clientX / innerWidth - 0.5; pointer.ty = 0.5 - e.clientY / innerHeight; } });
  const tick = now => {
    // Give up some sharpness, then the depth of field, if frames keep taking longer than 30 ms.
    slow = Math.max(0, slow + (now - before > 30 ? 1 : -1)); before = now;
    if (slow > 24 && (detail > 0.6 || lens.enabled)) { slow = 0; if (detail > 0.6) { detail -= 0.2; size(); } else lens.enabled = false; }
    const target = scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight) * (CHAPTERS.length - 1 + HOLD);
    at += (still ? 1 : 0.08) * (target - at); if (still) at = Math.floor(target + 0.15);
    pointer.x += ((pointer.tx || 0) - pointer.x) * 0.05; pointer.y += ((pointer.ty || 0) - pointer.y) * 0.05;
    travel(at, i => still ? 0.85 : now / 1000 / CHAPTERS[i].seconds % 1); requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
window.ready = true;
