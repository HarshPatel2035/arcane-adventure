/** Instanced meadow scenery in the style of a sunlit storybook valley. x/z ground, y up. */
export function createWorld(THREE, scene) {
  const root = new THREE.Group();
  root.name = 'Meadow landscape';
  scene.add(root);
  const resources = new Set();
  const animated = [];
  const dummy = new THREE.Object3D();
  const tint = new THREE.Color();
  let seed = 854912;
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const between = (a, b) => a + random() * (b - a);
  const own = resource => { resources.add(resource); return resource; };
  const material = (color, options = {}) => own(new THREE.MeshStandardMaterial({ color, roughness: 1, ...options }));
  function mesh(geometry, surface, castShadow = true) {
    const object = new THREE.Mesh(geometry, surface);
    object.castShadow = castShadow;
    object.receiveShadow = true;
    root.add(object);
    return object;
  }
  function instances(geometry, surface, transforms, castShadow = false) {
    const object = new THREE.InstancedMesh(geometry, surface, transforms.length);
    transforms.forEach((entry, index) => {
      dummy.position.set(...entry.position);
      dummy.scale.set(...entry.scale);
      dummy.rotation.set(entry.tilt || 0, entry.angle || 0, entry.lean || 0);
      dummy.updateMatrix();
      object.setMatrixAt(index, dummy.matrix);
      if (entry.color !== undefined) object.setColorAt(index, tint.set(entry.color));
    });
    object.castShadow = castShadow;
    object.receiveShadow = true;
    object.computeBoundingSphere();
    root.add(object);
    return object;
  }
  // The arena (|x| < 9, |z| < 7) stays flat; hills rise gently beyond it.
  function elevation(x, z) {
    const edge = Math.max(Math.abs(x) - 9, Math.abs(z) - 7, 0);
    return -.06 + Math.min(edge / 9, 1) * (1.2 + .8 * Math.sin(x * .2 + z * .13) + .6 * Math.cos(z * .22));
  }
  const pathCenter = z => Math.sin(z * .16) * 1.5 - .45;
  const onPath = (x, z) => Math.abs(x - pathCenter(z)) < 1.15;

  // --- ground ----------------------------------------------------------------------------
  const groundGeometry = own(new THREE.PlaneGeometry(160, 160, 120, 120));
  groundGeometry.rotateX(-Math.PI / 2);
  const positions = groundGeometry.attributes.position;
  const colors = new Float32Array(positions.count * 3);
  for (let i = 0; i < positions.count; i++) {
    const x = positions.getX(i), z = positions.getZ(i);
    positions.setY(i, elevation(x, z));
    tint.setHSL(.25 + .02 * Math.sin(x * .14 + z * .05), .62, .22 + .04 * Math.sin(x * .18 + z * .15));
    tint.toArray(colors, i * 3);
  }
  groundGeometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  groundGeometry.computeVertexNormals();
  mesh(groundGeometry, material(0xffffff, { vertexColors: true }), false);

  // Warm dirt path winding from behind the camera into the woods.
  const pathVertices = [], pathColors = [], pathIndices = [];
  for (let i = 0; i <= 120; i++) {
    const z = -60 + i * .7;
    const center = pathCenter(z);
    const width = 1.0 + .18 * Math.sin(i * .25);
    for (const side of [-1, 1]) {
      const x = center + side * width;
      pathVertices.push(x, elevation(x, z) + .025, z);
      tint.set(0xb98d5b).offsetHSL(0, 0, (random() - .5) * .06);
      pathColors.push(tint.r, tint.g, tint.b);
    }
    if (i < 120) {
      const a = i * 2;
      pathIndices.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
    }
  }
  const pathGeometry = own(new THREE.BufferGeometry());
  pathGeometry.setAttribute('position', new THREE.Float32BufferAttribute(pathVertices, 3));
  pathGeometry.setAttribute('color', new THREE.Float32BufferAttribute(pathColors, 3));
  pathGeometry.setIndex(pathIndices);
  pathGeometry.computeVertexNormals();
  mesh(pathGeometry, material(0xffffff, { vertexColors: true }), false);

  // --- trees ------------------------------------------------------------------------------
  const sunward = new THREE.Vector3(-.6, .7, -.4).normalize();  // matches the main light
  const blob = own(new THREE.IcosahedronGeometry(1, 2));
  // Lumpy canopy clusters: push each vertex in or out so no two bulges look alike.
  const lumpy = own(new THREE.IcosahedronGeometry(1, 3));
  {
    const p = lumpy.attributes.position, v = new THREE.Vector3();
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i);
      const n = Math.sin(v.x * 5.1 + v.y * 3.7) * Math.cos(v.z * 4.3 - v.y * 2.9);
      v.multiplyScalar(1 + .14 * n + .06 * Math.sin(v.x * 13 + v.z * 11));
      p.setXYZ(i, v.x, v.y, v.z);
    }
    lumpy.computeVertexNormals();
  }
  // Painted leaf texture: hundreds of small light and dark leaf dabs on a green ground.
  const leafTexture = (() => {
    const size = 256, canvas = document.createElement('canvas');
    canvas.width = canvas.height = size;
    const g = canvas.getContext('2d');
    g.fillStyle = '#f4f8e6';  // near white: the tree's own green shows through
    g.fillRect(0, 0, size, size);
    for (let i = 0; i < 1400; i++) {
      const x = random() * size, y = random() * size, r = between(3, 8);
      const l = between(-0.35, 0.3);
      g.fillStyle = l > 0 ? `rgba(255,255,220,${l})` : `rgba(40,70,20,${-l * .8})`;
      g.beginPath();
      g.ellipse(x, y, r, r * .55, random() * Math.PI, 0, Math.PI * 2);
      g.fill();
    }
    const texture = own(new THREE.CanvasTexture(canvas));
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.set(3, 2);
    texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  })();
  const trunkGeometry = own(new THREE.CylinderGeometry(.16, .32, 1, 8));
  const coneGeometry = own(new THREE.ConeGeometry(1, 1, 9));
  const trunks = [], crowns = [], pines = [], shrubs = [], stones = [];
  const dark = new THREE.Color(0x3f7a2c), light = new THREE.Color(0xb9d752);
  function broadleaf(x, z, scale) {
    const y = elevation(x, z);
    const height = between(3.8, 6.2) * scale, spread = between(1.8, 2.6) * scale;
    trunks.push({ position: [x, y + height * .5, z], scale: [scale, height, scale], lean: between(-.06, .06) });
    for (let n = 0; n < 16; n++) {
      const offset = new THREE.Vector3(between(-1, 1), between(-.55, .75), between(-1, 1)).normalize()
        .multiplyScalar(spread * between(.45, .95));
      const lit = Math.max(0, offset.clone().normalize().dot(sunward)) * .75 + (offset.y / spread + .5) * .35;
      const shade = dark.clone().lerp(light, Math.min(1, lit));
      const r = spread * between(.38, .58);
      crowns.push({ position: [x + offset.x, y + height + offset.y, z + offset.z], scale: [r, r * .9, r],
        angle: random() * 6.28, color: shade.getHex() });
    }
  }
  function pine(x, z, scale) {
    const y = elevation(x, z);
    trunks.push({ position: [x, y + 1 * scale, z], scale: [.6 * scale, 2 * scale, .6 * scale] });
    for (let level = 0; level < 4; level++) {
      const r = (1.7 - level * .35) * scale;
      pines.push({ position: [x, y + (1.8 + level * 1.15) * scale, z], scale: [r, 2.1 * scale, r],
        color: new THREE.Color(0x2e5a3a).offsetHSL(0, 0, level * .025).getHex() });
    }
  }
  const treeSpots = [
    [-11, -9], [-6, -14], [2, -17], [9, -13], [13, -6], [-15, -2], [16, -1], [-14, 9], [17, 8],
    [-21, -15], [20, -19], [-25, -6], [25, -9], [-27, 5], [27, 6], [-12, -24], [11, -27],
    [-3, -29], [-30, -24], [31, -22], [35, -10], [-36, -8], [6, -38], [-18, -36], [22, -34],
  ];
  treeSpots.forEach(([x, z]) => broadleaf(x, z, between(.9, 1.25)));
  for (let i = 0; i < 40; i++) {  // a darker pine forest on the far slopes
    const angle = between(-2.9, -.25), distance = between(30, 55);
    pine(Math.cos(angle) * distance, Math.sin(angle) * distance, between(1.1, 1.8));
  }
  for (let i = 0; i < 110; i++) {
    const angle = random() * Math.PI * 2, distance = between(10, 34);
    const x = Math.cos(angle) * distance, z = Math.sin(angle) * distance * .8;
    if (onPath(x, z)) continue;
    const size = between(.4, 1.0);
    shrubs.push({ position: [x, elevation(x, z) + size * .35, z], scale: [size * 1.4, size * .85, size * 1.1],
      color: dark.clone().lerp(light, between(.1, .55)).getHex() });
    if (i % 4 === 0) stones.push({ position: [x + 1.2, elevation(x + 1.2, z) + .15, z],
      scale: [size * .8, size * .55, size * .9], angle: random() * 6.28, color: i % 2 ? 0x9a9c90 : 0xb3b5a6 });
  }
  instances(trunkGeometry, material(0x6e5238), trunks, true);
  instances(lumpy, material(0xffffff, { map: leafTexture }), crowns, true);
  instances(coneGeometry, material(0xffffff), pines, true);
  instances(lumpy, material(0xffffff, { map: leafTexture }), shrubs, true);
  instances(own(new THREE.DodecahedronGeometry(1, 0)), material(0xffffff, { flatShading: true }), stones, true);

  // --- grass --------------------------------------------------------------------------------
  // One curved, tapering blade; wind and a gentle bend run in the vertex shader.
  const bladeVertices = [], bladeColors = [], bladeNormals = [];
  const SEGMENTS = 3;
  for (let s = 0; s <= SEGMENTS; s++) {
    const t = s / SEGMENTS, width = .055 * (1 - t * .92), bend = t * t * .22;
    bladeVertices.push(-width, t, bend, width, t, bend);
    const shade = [.16 + .7 * t ** 1.4, .30 + .66 * t ** 1.2, .07 + .26 * t ** 1.5];
    bladeColors.push(...shade, ...shade);
    bladeNormals.push(0, .8, -.6, 0, .8, -.6);
  }
  const bladeIndex = [];
  for (let s = 0; s < SEGMENTS; s++) {
    const a = s * 2;
    bladeIndex.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
  }
  const bladeGeometry = own(new THREE.BufferGeometry());
  bladeGeometry.setAttribute('position', new THREE.Float32BufferAttribute(bladeVertices, 3));
  bladeGeometry.setAttribute('color', new THREE.Float32BufferAttribute(bladeColors, 3));
  bladeGeometry.setAttribute('normal', new THREE.Float32BufferAttribute(bladeNormals, 3));
  bladeGeometry.setIndex(bladeIndex);
  const grassMaterial = material(0xffffff, { side: THREE.DoubleSide, vertexColors: true });
  const wind = { value: 0 };
  grassMaterial.onBeforeCompile = shader => {
    shader.uniforms.meadowTime = wind;
    shader.vertexShader = 'uniform float meadowTime;\n' + shader.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      vec2 at = instanceMatrix[3].xz;
      float gust = sin(meadowTime * 1.1 + at.x * .35 + at.y * .25) * .5 + .5;
      float sway = sin(meadowTime * 2.3 + at.x * 1.7 + at.y * 1.3) * .08 + gust * .16;
      transformed.x += sway * position.y * position.y;
      transformed.z += sway * .5 * position.y * position.y;`);
  };
  grassMaterial.customProgramCacheKey = () => 'meadow-grass-wind-v2';
  animated.push(wind);
  const grass = [];
  const tones = [0x8fcf47, 0x7cc23c, 0xa2d955, 0x6db13a, 0xb5e063];
  for (let i = 0; i < 85000; i++) {
    // Denser near the camera, where single blades are visible; sparser far away.
    const x = between(-34, 34), z = 18 - 52 * random() ** 1.35;
    if (onPath(x, z)) continue;
    const arena = Math.abs(x) < 9 && Math.abs(z) < 7;
    if (arena && random() > .55) continue;
    const height = arena ? between(.28, .5) : between(.55, 1.25);
    grass.push({ position: [x, elevation(x, z), z], scale: [between(.8, 1.3), height, 1],
      angle: random() * 6.28, color: tones[i % tones.length] });
  }
  instances(bladeGeometry, grassMaterial, grass);

  // --- flowers in clumps ----------------------------------------------------------------------
  const petalGeometry = own(new THREE.CylinderGeometry(1, .7, .35, 7));
  const heads = [], centers = [], stems = [];
  const palettes = [[0x4a6df0, 0x5d7ff5, 0x3f5fe0], [0xf6f3e8, 0xfffdf5], [0xf2a2c6, 0xe58db5], [0x8d7be6, 0x7a68d8]];
  for (let clump = 0; clump < 70; clump++) {
    const cx = between(-30, 30), cz = between(-26, 16);
    if (Math.abs(cx) < 8 && Math.abs(cz) < 6) continue;  // keep the duel ground readable
    const palette = palettes[clump % 5 === 0 ? 2 : clump % 3 === 0 ? 1 : clump % 7 === 0 ? 3 : 0];
    const count = Math.floor(between(18, 55)), radius = between(1.2, 3.2);
    for (let n = 0; n < count; n++) {
      const angle = random() * 6.28, distance = Math.sqrt(random()) * radius;
      const x = cx + Math.cos(angle) * distance, z = cz + Math.sin(angle) * distance;
      if (onPath(x, z)) continue;
      const h = between(.45, .85), y = elevation(x, z);
      const size = between(.07, .11);
      stems.push({ position: [x, y + h * .5, z], scale: [.012, h, .012], color: 0x5e9a3c });
      heads.push({ position: [x, y + h, z], scale: [size, size * .6, size], angle: random() * 6.28,
        color: palette[n % palette.length] });
      if (palette === palettes[1]) centers.push({ position: [x, y + h + .025, z], scale: [size * .35, size * .3, size * .35], color: 0xf3c94b });
    }
  }
  instances(trunkGeometry, material(0xffffff), stems);
  instances(petalGeometry, material(0xffffff, { emissive: 0x111122 }), heads);
  instances(petalGeometry, material(0xffffff), centers);

  // --- distant landscape ----------------------------------------------------------------------
  const hills = [];
  for (let i = 0; i < 22; i++) {
    const angle = i / 22 * Math.PI * 2, radius = between(52, 72);
    hills.push({ position: [Math.cos(angle) * radius, between(-1, 1.5), Math.sin(angle) * radius],
      scale: [between(12, 22), between(6, 13), between(10, 18)], color: [0x6f9a55, 0x7aa35c, 0x86ab65][i % 3] });
  }
  instances(blob, material(0xffffff), hills);
  const mountain = mesh(own(new THREE.ConeGeometry(70, 52, 24, 1)), material(0x8fa4c6), false);
  mountain.position.set(18, 18, -150);
  const shoulder = mesh(own(new THREE.ConeGeometry(55, 34, 20, 1)), material(0x9db0cc), false);
  shoulder.position.set(-60, 10, -135);
  const snow = mesh(own(new THREE.ConeGeometry(17, 13, 24, 1)), material(0xf1f4fa), false);
  snow.position.set(18, 37.6, -150);

  return {
    update(time, reduced = false) {
      const seconds = reduced ? 0 : Number.isFinite(time) ? time : 0;
      animated.forEach(uniform => { uniform.value = seconds; });
    },
    dispose() {
      scene.remove(root);
      root.traverse(object => { if (object.isInstancedMesh) object.dispose(); });
      resources.forEach(resource => resource.dispose());
      resources.clear();
    },
  };
}
