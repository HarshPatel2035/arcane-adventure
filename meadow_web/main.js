/**
 * Browser renderer for Arcane Adventure. Python runs the rules, gestures and webcam
 * (meadow_game.py) and serves the game state at /state; this page only draws it and
 * sends keys and clicks back to /input. World space: x right, y up, z toward camera.
 */
import * as THREE from './vendor/three.module.js';
import { createWorld } from './world.js';
import { createPost } from './post.js';
import { createCompanion, createEnemy, createMage } from './actors.js';

const PX_PER_M = 48;          // simulation pixels per metre
const CENTER_X = 435, CENTER_Y = 330;
const SPELLS = ['Fireball', 'Shield', 'Lightning', 'Telekinesis', 'Ultimate'];
const SPELL_COLORS = { Fireball: 0xff8b45, Shield: 0x59b7ff, Lightning: 0xfddf64,
  Telekinesis: 0x57e8c0, Ultimate: 0xc08dff };
const PHASE_COLORS = { crystal: 0xd7a9ff, mirror: 0x80ebf5, storm: 0xffa268 };
const SPELL_LIGHTS = 6;

const world = (p, y = 0) => new THREE.Vector3((p[0] - CENTER_X) / PX_PER_M, y, (p[1] - CENTER_Y) / PX_PER_M);
const rgb = c => new THREE.Color(c[0] / 255, c[1] / 255, c[2] / 255);

// --- renderer, sky and light ---------------------------------------------------------------

const canvas = document.getElementById('view');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.25));  // the 3D scene; the HTML HUD stays Retina-sharp
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
const HORIZON = new THREE.Color(0xc8dced);
scene.fog = new THREE.Fog(HORIZON, 40, 175);
const camera = new THREE.PerspectiveCamera(52, 1, 0.1, 400);

const sky = new THREE.Mesh(
  new THREE.SphereGeometry(300, 32, 16),
  new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { top: { value: new THREE.Color(0x1f5fd0) }, horizon: { value: HORIZON },
      sun: { value: new THREE.Vector3(-0.5, 0.35, -0.8).normalize() } },
    vertexShader: 'varying vec3 dir; void main(){ dir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.); }',
    fragmentShader: `uniform vec3 top; uniform vec3 horizon; uniform vec3 sun; varying vec3 dir;
      void main(){ float h = clamp(dir.y, 0., 1.);
        vec3 c = mix(horizon, top, pow(h, .38));
        float glow = pow(max(dot(dir, sun), 0.), 24.);
        c += vec3(1., .82, .55) * glow * .55 + vec3(1., .9, .7) * pow(max(dot(dir, sun), 0.), 600.);
        gl_FragColor = vec4(c, 1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }));
scene.add(sky);

scene.add(new THREE.HemisphereLight(0xbfd9ff, 0x5c7a34, 1.35));
const sun = new THREE.DirectionalLight(0xffe4b5, 3.2);
sun.position.set(-18, 20, -12);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -26, right: 26, top: 26, bottom: -26, near: 1, far: 80 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.03;
scene.add(sun);
// Pooled point lights so fireballs and orbs light the grass around them.
const spellLights = Array.from({ length: SPELL_LIGHTS }, () => {
  const light = new THREE.PointLight(0xffffff, 0, 6, 1.6);
  scene.add(light);
  return light;
});

const meadow = createWorld(THREE, scene);

// Soft clouds: flattened white blobs far away, unlit so they glow in the sun.
{
  const cloud = new THREE.MeshBasicMaterial({ color: 0xffffff, fog: false, transparent: true, opacity: 0.92 });
  const blob = new THREE.IcosahedronGeometry(1, 3);
  for (let i = 0; i < 12; i++) {
    const group = new THREE.Group();
    const angle = -2.6 + i * 0.42;
    group.position.set(Math.cos(angle) * 170, 52 + (i % 4) * 9, Math.sin(angle) * 170);
    for (let n = 0; n < 5; n++) {
      const puff = new THREE.Mesh(blob, cloud);
      puff.position.set((n - 2) * 9 + Math.sin(i * 3 + n) * 4, Math.cos(n * 2 + i) * 2.5, Math.sin(n + i) * 3);
      puff.scale.set(9 + (n % 3) * 3, 4.5 + (n % 2) * 2, 7);
      group.add(puff);
    }
    group.lookAt(0, group.position.y, 0);
    scene.add(group);
  }
}

// --- glow sprites ----------------------------------------------------------------------------

const glowTexture = (() => {
  const size = 128, c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d');
  const gradient = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  gradient.addColorStop(0, 'rgba(255,255,255,1)');
  gradient.addColorStop(0.18, 'rgba(255,255,255,0.75)');
  gradient.addColorStop(0.45, 'rgba(255,255,255,0.22)');
  gradient.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gradient;
  g.fillRect(0, 0, size, size);
  return new THREE.CanvasTexture(c);
})();
function glow(color, size, opacity = 1) {
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTexture, color, blending: THREE.AdditiveBlending, depthWrite: false,
    transparent: true, opacity, fog: false,
  }));
  sprite.scale.setScalar(size);
  return sprite;
}

// --- persistent actors -----------------------------------------------------------------------

const mage = createMage();
mage.traverse(o => { if (o.isMesh) o.castShadow = true; });
scene.add(mage);
const staffGlow = glow(0x8cffe0, 0.9);
scene.add(staffGlow);
const footGlow = glow(0x5fd3b4, 2.4, 0.35);
scene.add(footGlow);
let companion = null, companionKind = null;

const shield = new THREE.Mesh(new THREE.SphereGeometry(1.05, 32, 20), new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
  uniforms: { color: { value: new THREE.Color() }, strength: { value: 1 }, time: { value: 0 } },
  vertexShader: `varying vec3 n; varying vec3 v; varying float h;
    void main(){ n = normalize(normalMatrix * normal); vec4 p = modelViewMatrix * vec4(position,1.);
      v = normalize(-p.xyz); h = position.y; gl_Position = projectionMatrix * p; }`,
  fragmentShader: `uniform vec3 color; uniform float strength; uniform float time;
    varying vec3 n; varying vec3 v; varying float h;
    void main(){ float rim = pow(1. - abs(dot(n, v)), 2.4);
      float bands = .5 + .5 * sin(h * 26. - time * 5.);
      gl_FragColor = vec4(color * (rim * 1.3 + .08 + bands * .08) * strength, 1.);
      #include <colorspace_fragment>
    }`,
}));
shield.visible = false;
scene.add(shield);

const bossDome = new THREE.Mesh(shield.geometry, shield.material.clone());
bossDome.visible = false;
scene.add(bossDome);

let heartTree = null;
function makeHeartTree() {
  const tree = new THREE.Group();
  const bark = new THREE.MeshStandardMaterial({ color: 0x6d5236, roughness: 1 });
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.5, 3.2, 8), bark);
  trunk.position.y = 1.6;
  tree.add(trunk);
  const leaves = new THREE.MeshStandardMaterial({ color: 0x6fb34e, roughness: 0.9, emissive: 0x1d4a20, emissiveIntensity: 0.6 });
  for (let i = 0; i < 7; i++) {
    const crown = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 2), leaves);
    const a = i * 0.9;
    crown.position.set(Math.cos(a) * 0.9, 3.4 + (i % 3) * 0.5, Math.sin(a) * 0.9);
    crown.scale.setScalar(1.1 + (i % 2) * 0.35);
    tree.add(crown);
  }
  tree.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  tree.userData.light = glow(0x8cf08f, 6, 0.5);
  tree.userData.light.position.y = 3.5;
  tree.add(tree.userData.light);
  return tree;
}

// --- pools for things that come and go -------------------------------------------------------

class Pool {
  constructor(make) { this.make = make; this.items = new Map(); }
  sync(list, key = (item, i) => item.id ?? i) {
    const live = new Set();
    list.forEach((item, i) => {
      const id = key(item, i);
      live.add(id);
      if (!this.items.has(id)) { const obj = this.make(item); scene.add(obj); this.items.set(id, obj); }
      this.items.get(id).userData.seen = item;
    });
    for (const [id, obj] of this.items) {
      if (!live.has(id)) { scene.remove(obj); this.items.delete(id); }
    }
    return [...this.items.values()];
  }
}

function makeEnemy(data) {
  const kind = data.kind === 'boss_crystal' ? 'crystal' : data.kind;
  if (kind === 'crystal') {
    const group = new THREE.Group();
    const gem = new THREE.Mesh(new THREE.OctahedronGeometry(0.45), new THREE.MeshStandardMaterial({
      color: 0xd8b0ff, emissive: 0x9b5cff, emissiveIntensity: 1.4, roughness: 0.2, metalness: 0.1 }));
    gem.scale.y = 2;
    gem.position.y = 1.2;
    gem.castShadow = true;
    group.add(gem, glow(0xb57cff, 3.2, 0.8));
    group.children[1].position.y = 1.2;
    group.userData.gem = gem;
    return group;
  }
  const actor = createEnemy(kind);
  actor.traverse(o => { if (o.isMesh) o.castShadow = true; });
  const tint = { archer: 0xffc070, healer: 0x9cffc0, golem: 0xffcd70, swarm: 0xc6a0ff }[kind] ?? 0xb497ff;
  actor.userData.aura = glow(tint, 1.7, 0.55);
  actor.userData.aura.position.y = 0.85;
  actor.add(actor.userData.aura);
  actor.userData.flash = [];
  actor.traverse(o => { if (o.isMesh) actor.userData.flash.push(o.material); });
  return actor;
}

function makeBolt(color, size, trail) {
  const group = new THREE.Group();
  const core = glow(0xffffff, size * 0.42);
  group.add(glow(color, size), core);
  group.userData.trail = Array.from({ length: trail }, (_, i) => {
    const s = glow(color, size * (0.85 - i * 0.1), 0.75 - i * 0.09);
    group.add(s);
    return s;
  });
  return group;
}

function makeProp(data) {
  const group = new THREE.Group();
  if (data.kind === 'rock') {
    const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(0.34, 0),
      new THREE.MeshStandardMaterial({ color: 0x9a9d90, roughness: 1, flatShading: true }));
    rock.castShadow = rock.receiveShadow = true;
    group.add(rock);
  } else {
    const color = data.kind === 'seed' ? 0xffa046 : 0x64f0d7;
    const gem = new THREE.Mesh(new THREE.OctahedronGeometry(0.22), new THREE.MeshStandardMaterial({
      color, emissive: color, emissiveIntensity: 1.2, roughness: 0.3 }));
    gem.scale.y = 1.6;
    gem.castShadow = true;
    group.add(gem, glow(color, 1.5, 0.7));
  }
  return group;
}

function makePortal() {
  const group = new THREE.Group();
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.95, 0.08, 10, 48),
    new THREE.MeshStandardMaterial({ color: 0xd6a8ff, emissive: 0xa060ff, emissiveIntensity: 2, roughness: 0.3 }));
  const core = new THREE.Mesh(new THREE.CircleGeometry(0.9, 40), new THREE.MeshBasicMaterial({
    color: 0x1a0830, transparent: true, opacity: 0.85, side: THREE.DoubleSide }));
  const swirl = new THREE.Mesh(new THREE.RingGeometry(0.15, 0.86, 48, 1, 0, Math.PI * 1.3), new THREE.MeshBasicMaterial({
    color: 0xb07cff, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false }));
  group.add(core, swirl, ring, glow(0xa070ff, 4.2, 0.6));
  group.userData = { ring, core, swirl, light: group.children[3] };
  return group;
}

function makeRing() {
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 64), new THREE.MeshBasicMaterial({
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false }));
  ring.rotation.x = -Math.PI / 2;
  return ring;
}

const pools = {
  enemies: new Pool(makeEnemy),
  shots: new Pool(() => makeBolt(0xff8a3c, 1.25, 6)),
  orbs: new Pool(() => makeBolt(0xff5aa8, 1.0, 4)),
  props: new Pool(makeProp),
  portals: new Pool(makePortal),
  rings: new Pool(makeRing),
  drops: new Pool(() => glow(0x8cffdc, 0.8)),
};
let boss = null;

// Sparks and bursts: one Points cloud rebuilt each frame.
const MAX_SPARKS = 400;
const sparkGeometry = new THREE.BufferGeometry();
sparkGeometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(MAX_SPARKS * 3), 3));
sparkGeometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(MAX_SPARKS * 3), 3));
const sparks = new THREE.Points(sparkGeometry, new THREE.PointsMaterial({
  size: 0.22, map: glowTexture, vertexColors: true, transparent: true, depthWrite: false,
  blending: THREE.AdditiveBlending, fog: false }));
sparks.frustumCulled = false;
scene.add(sparks);

// Fireflies drifting over the meadow.
const FIREFLIES = 70;
const flyGeometry = new THREE.BufferGeometry();
flyGeometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(FIREFLIES * 3), 3));
const fireflies = new THREE.Points(flyGeometry, new THREE.PointsMaterial({
  size: 0.16, map: glowTexture, color: 0xffe39a, transparent: true, depthWrite: false,
  blending: THREE.AdditiveBlending }));
fireflies.frustumCulled = false;
scene.add(fireflies);

const bolts = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({
  color: 0xdfe8ff, transparent: true, blending: THREE.AdditiveBlending, fog: false }));
bolts.frustumCulled = false;
scene.add(bolts);
const boltGlow = new THREE.LineSegments(bolts.geometry, new THREE.LineBasicMaterial({
  color: 0x6f8dff, transparent: true, opacity: 0.6, blending: THREE.AdditiveBlending, fog: false, linewidth: 3 }));
boltGlow.frustumCulled = false;
scene.add(boltGlow);

const blast = glow(0xc79dff, 1, 0);
scene.add(blast);

const safeLane = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({
  color: 0x7dffae, transparent: true, opacity: 0.25, depthWrite: false, blending: THREE.AdditiveBlending }));
safeLane.rotation.x = -Math.PI / 2;
safeLane.visible = false;
scene.add(safeLane);

const cursor = new THREE.Mesh(new THREE.RingGeometry(0.22, 0.3, 32), new THREE.MeshBasicMaterial({
  color: 0xfff6c8, transparent: true, opacity: 0.8, depthWrite: false }));
cursor.rotation.x = -Math.PI / 2;
cursor.visible = false;
scene.add(cursor);

// --- syncing the state into the scene ------------------------------------------------------

let state = null;
let lastTick = -1;
let receivedAt = performance.now();

function updateScene(s, now) {
  const t = s.elapsed;
  const player = world(s.player);
  // Third-person camera that leans with the wizard.
  const desired = new THREE.Vector3(player.x * 0.75 + 0.9, 2.9, player.z + 5.8);  // low, over the shoulder
  camera.position.lerp(desired, 0.12);
  camera.lookAt(player.x * 0.75 + 0.3, 1.55, player.z - 8);

  const moving = Math.abs(mage.position.x - player.x) > 0.004;
  mage.position.copy(player);
  mage.rotation.y = Math.PI;
  const lastCast = Math.max(...Object.values(s.cooldowns).map((c, i) => 0));
  const castAge = Math.min(...SPELLS.map(n => (s.cooldowns[n] > 0 ? 0 : 9)));
  mage.userData.update(now / 1000, castAge === 0 ? 0.6 : 0, moving);
  const tip = new THREE.Vector3();
  mage.userData.staffTip.getWorldPosition(tip);
  staffGlow.position.copy(tip);
  staffGlow.scale.setScalar(0.9 + 0.1 * Math.sin(now / 200));
  footGlow.position.set(player.x, 0.05, player.z);

  if (companionKind !== s.companion) {
    if (companion) scene.remove(companion);
    companion = createCompanion(s.companion);
    companion.traverse(o => { if (o.isMesh) o.castShadow = true; });
    scene.add(companion);
    companionKind = s.companion;
  }
  companion.position.set(player.x + 0.85, 1.55 + Math.sin(now / 400) * 0.12, player.z - 0.2);
  companion.rotation.y = Math.PI;
  companion.userData.update(now / 1000);

  // Shield dome: gold while it can reflect a shot.
  const shieldOn = t < s.shield_until;
  shield.visible = shieldOn;
  if (shieldOn) {
    shield.position.set(player.x, 0.95, player.z);
    shield.material.uniforms.color.value.set(t < s.perfect_until ? 0xffd27a : 0x6fd9ff);
    shield.material.uniforms.strength.value = Math.min(1, (s.shield_until - t) / 0.3);
    shield.material.uniforms.time.value = now / 1000;
  }

  for (const actor of pools.enemies.sync(s.enemies)) {
    const e = actor.userData.seen;
    const p = world(e.position);
    actor.position.copy(p);
    if (actor.userData.gem) {
      actor.userData.gem.rotation.y = now / 700;
      continue;
    }
    actor.rotation.y = Math.atan2(player.x - p.x, player.z - p.z);
    actor.userData.update(now / 1000 + p.x);
    const hit = t < e.hit_until;
    for (const m of actor.userData.flash) m.emissive?.setScalar(hit ? 0.9 : 0);
    actor.userData.aura.material.opacity = 0.45 + (e.charge > 0 ? 0.5 : 0) + (hit ? 0.5 : 0);
  }

  if (s.boss) {
    if (!boss) {
      boss = createEnemy('guardian');
      boss.traverse(o => { if (o.isMesh) o.castShadow = true; });
      boss.userData.aura = glow(0xd7a9ff, 6, 0.6);
      boss.userData.aura.position.y = 1.6;
      boss.add(boss.userData.aura);
      scene.add(boss);
    }
    const p = world(s.boss.position);
    boss.position.copy(p);
    boss.rotation.y = Math.atan2(player.x - p.x, player.z - p.z);
    boss.userData.update(now / 1000);
    const color = PHASE_COLORS[s.boss_phase] ?? 0xd7a9ff;
    boss.userData.aura.material.color.set(t < s.boss.hit_until ? 0xffffff : color);
    const shielded = s.boss_phase !== 'storm' && t >= s.boss_exposed_until;
    bossDome.visible = shielded;
    if (shielded) {
      bossDome.position.set(p.x, 1.7, p.z);
      bossDome.scale.setScalar(2.4);
      bossDome.material.uniforms.color.value.set(color);
      bossDome.material.uniforms.time.value = now / 1000;
    }
  } else if (boss) {
    scene.remove(boss);
    boss = null;
    bossDome.visible = false;
  }

  const treeStage = s.mode === 'adventure' && s.stage === 2;
  if (treeStage && !heartTree) {
    heartTree = makeHeartTree();
    heartTree.position.copy(world([435, 440]));
    scene.add(heartTree);
  }
  if (heartTree) {
    heartTree.visible = treeStage;
    heartTree.userData.light.material.opacity = 0.25 + 0.4 * (s.tree_health / 100);
  }

  // Bright things: shots, orbs and the lights they cast on the meadow.
  const lit = [];
  for (const shot of pools.shots.sync(s.projectiles)) {
    const d = shot.userData.seen;
    shot.position.copy(world(d.position, 1.0));
    const v = d.velocity ? new THREE.Vector3(d.velocity[0], 0, d.velocity[1]).normalize() : new THREE.Vector3(0, 0, -1);
    shot.userData.trail.forEach((s, i) => s.position.copy(v).multiplyScalar(-0.2 * (i + 1)));
    lit.push([shot.position, 0xff8a3c]);
  }
  for (const orb of pools.orbs.sync(s.hostile_orbs)) {
    const d = orb.userData.seen;
    orb.position.copy(world(d.position, 1.0));
    const v = d.velocity ? new THREE.Vector3(d.velocity[0], 0, d.velocity[1]).normalize() : new THREE.Vector3(0, 0, 1);
    orb.userData.trail.forEach((s, i) => s.position.copy(v).multiplyScalar(-0.18 * (i + 1)));
    lit.push([orb.position, 0xff5aa8]);
  }
  spellLights.forEach((light, i) => {
    const source = lit[i];
    light.intensity = source ? 6 : 0;
    if (source) { light.position.copy(source[0]); light.color.set(source[1]); }
  });

  for (const prop of pools.props.sync(s.objects)) {
    const d = prop.userData.seen;
    prop.position.copy(world(d.position, d.held ? 1.2 : 0.3));
    prop.rotation.y = d.held ? now / 300 : 0;
  }
  for (const portal of pools.portals.sync(s.portals, (_, i) => i)) {
    const d = portal.userData.seen;
    const sealed = d.progress >= 1;
    portal.position.copy(world(d.position, 1.25));
    const tint = sealed ? 0x7df0a8 : 0xb07cff;
    portal.userData.ring.material.emissive.set(sealed ? 0x40c070 : 0xa060ff);
    portal.userData.swirl.material.color.set(tint);
    portal.userData.swirl.rotation.z = -now / 300;
    portal.userData.light.material.color.set(tint);
    portal.userData.light.scale.setScalar(3.8 + 0.5 * Math.sin(now / 300) + 1.5 * d.progress);
  }
  for (const ring of pools.rings.sync(s.rings, (_, i) => i)) {
    const d = ring.userData.seen;
    ring.position.copy(world(d.position, 0.12));
    ring.scale.setScalar(Math.max(0.1, Math.min(16, d.radius / PX_PER_M)));
    ring.material.color.copy(rgb(d.color));
    ring.material.opacity = Math.max(0, Math.min(1, d.life * 2));
  }
  pools.drops.sync(s.mana_drops, (_, i) => i).forEach(drop => {
    drop.position.copy(world(drop.userData.seen.position, 0.45 + 0.1 * Math.sin(now / 250)));
  });

  // Sparks
  const positions = sparkGeometry.attributes.position.array, colors = sparkGeometry.attributes.color.array;
  const count = Math.min(MAX_SPARKS, s.particles.length);
  for (let i = 0; i < count; i++) {
    const p = s.particles[i];
    const left = p.life / p.total_life;
    const w = world(p.position, 0.7 + 0.6 * (1 - left));
    positions.set([w.x, w.y, w.z], i * 3);
    colors.set([p.color[0] / 255 * left * 1.4, p.color[1] / 255 * left * 1.4, p.color[2] / 255 * left * 1.4], i * 3);
  }
  sparkGeometry.setDrawRange(0, count);
  sparkGeometry.attributes.position.needsUpdate = sparkGeometry.attributes.color.needsUpdate = true;

  // Lightning: a fresh jagged path each frame makes it crackle.
  const segments = [];
  for (const bolt of s.bolts) {
    for (let i = 0; i + 1 < bolt.points.length; i++) {
      const a = world(bolt.points[i], 1.2), b = world(bolt.points[i + 1], 1.2);
      if (i === 0) a.copy(tip);
      const steps = Math.max(3, Math.round(a.distanceTo(b) / 0.45));
      let prev = a;
      for (let k = 1; k <= steps; k++) {
        const q = a.clone().lerp(b, k / steps);
        if (k < steps) q.add(new THREE.Vector3((Math.random() - .5) * .45, (Math.random() - .5) * .45, (Math.random() - .5) * .45));
        segments.push(prev.x, prev.y, prev.z, q.x, q.y, q.z);
        prev = q;
      }
    }
  }
  bolts.geometry.setAttribute('position', new THREE.Float32BufferAttribute(segments, 3));
  bolts.visible = boltGlow.visible = segments.length > 0;

  // Ultimate: an expanding flash of light around the wizard.
  const flash = Math.max(0, 1 - (t - (s.ultimate_at ?? -9)) / 0.45);
  blast.material.opacity = flash;
  blast.position.set(player.x, 1.8, player.z);
  blast.scale.setScalar(3 + 26 * (1 - flash));

  if (s.safe_x !== null && s.safe_x !== undefined) {
    const center = world([s.safe_x, 525], 0.06);
    safeLane.position.copy(center);
    safeLane.scale.set(160 / PX_PER_M, 150 / PX_PER_M, 1);
    safeLane.material.opacity = 0.18 + 0.12 * Math.sin(now / 120);
  }
  safeLane.visible = s.safe_x !== null && s.safe_x !== undefined;
  cursor.visible = !!s.cursor;
  if (s.cursor) cursor.position.copy(world(s.cursor, 0.05));

  const fly = flyGeometry.attributes.position.array;
  for (let i = 0; i < FIREFLIES; i++) {
    const a = i * 12.9898, b = i * 78.233, time = now / 1000;
    fly[i * 3] = Math.sin(a) * 22 + Math.sin(time * 0.3 + i) * 1.6;
    fly[i * 3 + 1] = 0.5 + (i % 5) * 0.35 + Math.sin(time * 0.8 + i * 3) * 0.3;
    fly[i * 3 + 2] = Math.cos(b) * 18 - 4 + Math.cos(time * 0.25 + i * 2) * 1.6;
  }
  flyGeometry.attributes.position.needsUpdate = true;
  fireflies.material.opacity = 0.55 + 0.45 * Math.sin(now / 700);
  meadow.update(now / 1000);
}

// --- HUD --------------------------------------------------------------------------------------

const $ = id => document.getElementById(id);
const spellCards = SPELLS.map((name, i) => {
  const card = document.createElement('div');
  card.className = 'spell';
  card.style.setProperty('--spell', '#' + SPELL_COLORS[name].toString(16).padStart(6, '0'));
  card.innerHTML = `<b>${name}</b><small></small><kbd>${i + 1}</kbd><i class="cool"></i>`;
  card.onclick = () => send({ action: 'spell', spell: name });
  $('spells').append(card);
  return card;
});
const COOLDOWNS = { Fireball: 0.45, Shield: 2.0, Lightning: 1.2, Telekinesis: 0.8, Ultimate: 3.0 };
const popupNodes = [];
let cameraFrame = 0;

function updateHud(s) {
  const playing = ['playing', 'upgrade', 'paused'].includes(s.state);
  $('hud').hidden = !playing;
  $('menu').hidden = s.state !== 'start';
  $('upgrade').hidden = s.state !== 'upgrade';
  $('paused').hidden = s.state !== 'paused';
  $('ending').hidden = !['gameover', 'victory'].includes(s.state);

  $('score').textContent = String(s.score).padStart(4, '0');
  $('chain').textContent = s.kill_streak > 1 ? `chain ×${s.kill_streak}` : '';
  $('health').style.width = `${s.health}%`;
  $('health-ghost').style.width = `${s.health}%`;
  $('health-text').textContent = Math.round(s.health);
  $('mana').style.width = `${s.mana}%`;
  $('mana-text').textContent = Math.round(s.mana);
  $('stage-name').textContent = s.mode === 'endless' ? 'Endless grove' : `${s.stage + 1}/5 · ${s.stage_name}`;
  $('objective').textContent = s.objective;
  $('boss-bar').hidden = !s.boss;
  if (s.boss) $('boss-hp').style.width = `${100 * s.boss.hp / s.boss.max_hp}%`;
  const message = s.combo_name || s.message;
  $('message').textContent = message;
  $('message').classList.toggle('show', !!message && s.state === 'playing');

  SPELLS.forEach((name, i) => {
    const card = spellCards[i];
    const cool = s.cooldowns[name];
    const ready = cool <= 0 && s.mana >= s.costs[name];
    card.classList.toggle('ready', ready && s.state === 'playing');
    card.querySelector('small').textContent = cool > 0 ? `${cool.toFixed(1)}s` : `${s.costs[name]} mana`;
    card.querySelector('.cool').style.width = cool > 0 ? `${100 * (1 - cool / COOLDOWNS[name])}%` : '0';
  });

  $('gesture').textContent = s.camera.gesture
    ? `${s.camera.gesture} · ${Math.round(100 * s.camera.confidence)}%`
    : s.camera.error ? 'Camera unavailable: keys 1-5' : s.camera.status || 'Keyboard ready';
  if (s.camera.fresh && ++cameraFrame % 4 === 0) {
    $('camera').src = `/camera.jpg?${s.tick}`;
    $('camera').hidden = false;
  }

  document.querySelectorAll('[data-action="mode"]').forEach(b => b.classList.toggle('on', b.dataset.value === s.mode));
  document.querySelectorAll('[data-action="companion"]').forEach(b => b.classList.toggle('on', b.dataset.value === s.companion));
  $('motion-toggle').textContent = s.motion_enabled ? 'On' : 'Off';
  $('motion-toggle').classList.toggle('on', s.motion_enabled);

  if (s.state === 'upgrade') {
    const box = $('upgrade-options');
    const key = s.upgrade_options.map(o => o.name).join('|');
    if (box.dataset.key !== key) {
      box.dataset.key = key;
      box.replaceChildren(...s.upgrade_options.map((o, i) => {
        const b = document.createElement('button');
        b.className = 'option';
        b.innerHTML = `<b>${i + 1}. ${o.name}</b><small>${o.description}</small>`;
        b.onclick = () => send({ action: 'upgrade', value: i });
        return b;
      }));
    }
    [...box.children].forEach((b, i) => b.classList.toggle('picked', i === s.upgrade_index));
  }
  if (['gameover', 'victory'].includes(s.state)) {
    $('ending-title').textContent = s.state === 'victory' ? 'The grove is safe!' : 'The spirits won';
    $('ending-detail').textContent = `Score ${s.score} · best ${Math.max(s.best_score, s.profile.best ?? 0)}`;
  }

  // Floating numbers, projected from the world to the screen.
  s.combat_popups.forEach((p, i) => {
    let node = popupNodes[i];
    if (!node) { node = document.createElement('div'); node.className = 'popup'; $('popups').append(node); popupNodes[i] = node; }
    const v = world(p.position, 1.7 + (0.9 - p.life) * 1.2).project(camera);
    node.style.left = `${(v.x + 1) / 2 * innerWidth}px`;
    node.style.top = `${(1 - v.y) / 2 * innerHeight - i * 0}px`;
    node.style.opacity = Math.min(1, p.life * 2.5);
    node.style.color = `rgb(${p.color.join(',')})`;
    node.textContent = p.text;
    node.hidden = false;
  });
  for (let i = s.combat_popups.length; i < popupNodes.length; i++) popupNodes[i].hidden = true;
}

// --- input ------------------------------------------------------------------------------------

function send(command) {
  fetch('/input', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(command) })
    .catch(() => {});
}
document.querySelectorAll('[data-action]').forEach(b => {
  b.addEventListener('click', () => send({ action: b.dataset.action, value: b.dataset.value }));
});
const held = new Set();
addEventListener('keydown', event => {
  if (event.repeat) return;
  const key = event.key.toLowerCase();
  held.add(key);
  const s = state?.state;
  if (key === ' ' && (s === 'start' || s === 'upgrade')) send({ action: 'start' });
  else if (key === 'r' && (s === 'gameover' || s === 'victory')) send({ action: 'restart' });
  else if (key === 'p' || key === 'escape') send({ action: 'pause' });
  else if (key === 'o') send({ action: 'motion' });
  else if (key === 'm') send({ action: 'mute' });
  else if (key === 'f') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
  else if (s === 'upgrade' && '123'.includes(key) && key) send({ action: 'upgrade', value: Number(key) - 1 });
  else if (s === 'playing' && '12345'.includes(key) && key) send({ action: 'spell', spell: SPELLS[Number(key) - 1] });
  else if (s === 'playing' && 'zxv'.includes(key) && key) send({ action: 'motion_spell', value: { z: 'sweep', x: 'circle', v: 'charge' }[key] });
});
addEventListener('keyup', event => held.delete(event.key.toLowerCase()));
addEventListener('blur', () => held.clear());
setInterval(() => {  // the bridge expects a fresh move command at least every 0.25 s
  const axis = (held.has('d') || held.has('arrowright') ? 1 : 0) - (held.has('a') || held.has('arrowleft') ? 1 : 0);
  if (axis) send({ action: 'move', value: axis });
}, 90);

// --- main loop ----------------------------------------------------------------------------------

async function poll() {
  try {
    const response = await fetch('/state', { cache: 'no-store' });
    if (response.ok) {
      const next = await response.json();
      if (next.tick !== lastTick) {
        // The Ultimate's flash: note when its cooldown restarts.
        if (state && next.cooldowns.Ultimate > state.cooldowns.Ultimate + 0.5) next.ultimate_at = next.elapsed;
        else next.ultimate_at = state?.ultimate_at;
        state = next;
        lastTick = next.tick;
        receivedAt = performance.now();
      }
    }
  } catch { /* the game may be restarting; keep trying */ }
  setTimeout(poll, 14);
}
poll();

const post = createPost(renderer, scene, camera);
post.focus = 9;
function resize() {
  renderer.setSize(innerWidth, innerHeight, false);
  post.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);
resize();
camera.position.set(0, 4.4, 12);

renderer.setAnimationLoop(now => {
  if (state) {
    updateScene(state, now);
    updateHud(state);
  }
  post.render();
});
window.__meadow = { scene, renderer, camera, get state() { return state; }, receivedAt: () => receivedAt };
