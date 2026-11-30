/** Original, instanced meadow scenery. World space is x/z, with y vertical. */
export function createWorld(THREE, scene) {
  const root = new THREE.Group();
  root.name = 'Meadow landscape';
  scene.add(root);
  const resources = new Set();
  const animatedMaterials = [];
  const dummy = new THREE.Object3D();
  const tint = new THREE.Color();
  let seed = 854912;
  function random() {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  }
  const between = (a, b) => a + random() * (b - a);
  function own(resource) { resources.add(resource); return resource; }
  function material(color, options = {}) {
    return own(new THREE.MeshStandardMaterial({ color, roughness: 1, ...options }));
  }
  function mesh(geometry, surface, x, y, z, scale = [1, 1, 1]) {
    const object = new THREE.Mesh(geometry, surface);
    object.position.set(x, y, z);
    object.scale.set(...scale);
    object.castShadow = true;
    object.receiveShadow = true;
    root.add(object);
    return object;
  }
  function instances(geometry, surface, transforms, shadow = false) {
    const object = new THREE.InstancedMesh(geometry, surface, transforms.length);
    transforms.forEach((entry, index) => {
      dummy.position.set(...entry.position);
      dummy.scale.set(...entry.scale);
      dummy.rotation.set(0, entry.angle || 0, entry.tilt || 0);
      dummy.updateMatrix();
      object.setMatrixAt(index, dummy.matrix);
      if (entry.color) object.setColorAt(index, tint.set(entry.color));
    });
    object.castShadow = shadow;
    object.receiveShadow = true;
    object.computeBoundingSphere();
    root.add(object);
    return object;
  }
  function elevation(x, z) {
    const edge = Math.max(Math.abs(x) - 9, Math.abs(z) - 7, 0);
    return -.06 + Math.min(edge / 8, 1) *
      (1.2 + .7 * Math.sin(x * .2 + z * .13) + .6 * Math.cos(z * .22));
  }
  const groundGeometry = own(new THREE.PlaneGeometry(115, 115, 90, 90));
  groundGeometry.rotateX(-Math.PI / 2);
  const positions = groundGeometry.attributes.position;
  const colors = new Float32Array(positions.count * 3);
  for (let i = 0; i < positions.count; i++) {
    const x = positions.getX(i), z = positions.getZ(i);
    positions.setY(i, elevation(x, z));
    tint.setHSL(.24 + .02 * Math.sin(x * .14), .55,
      .30 + .05 * Math.sin(x * .18 + z * .15) + .03 * Math.cos(z * .8));
    tint.toArray(colors, i * 3);
  }
  groundGeometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  groundGeometry.computeVertexNormals();
  mesh(groundGeometry, material(0xffffff, { vertexColors: true }), 0, 0, 0).castShadow = false;

  // A single curved strip stays flush with the terrain throughout the clearing.
  const pathVertices = [], pathIndices = [];
  function pathCenter(z) { return Math.sin(z * .16) * 1.5 - .45; }
  for (let i = 0; i <= 96; i++) {
    const z = -36 + i * .75;
    const center = pathCenter(z);
    const width = 1.05 + .15 * Math.sin(i * .25);
    for (const side of [-1, 1]) {
      const x = center + side * width;
      pathVertices.push(x, elevation(x, z) + .022, z);
    }
    if (i < 96) {
      const a = i * 2;
      pathIndices.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
    }
  }
  const pathGeometry = own(new THREE.BufferGeometry());
  pathGeometry.setAttribute('position', new THREE.Float32BufferAttribute(pathVertices, 3));
  pathGeometry.setIndex(pathIndices);
  pathGeometry.computeVertexNormals();
  mesh(pathGeometry, material(0xb7b77d), 0, 0, 0).castShadow = false;

  const sphere = own(new THREE.IcosahedronGeometry(1, 2));
  const rockGeometry = own(new THREE.DodecahedronGeometry(1, 0));
  const bark = material(0x71694c);
  const leaf = material(0xffffff);
  const trunkGeometry = own(new THREE.CylinderGeometry(.18, .3, 1, 7));
  const trunks = [], crowns = [], shrubs = [], stones = [];
  const treeSpots = [
    [-12, -6], [-10, -12], [-5, -15], [1, -18], [8, -14], [13, -7],
    [-16, 2], [16, 1], [-15, 12], [19, 10], [-20, -17], [18, -18],
    [-26, -8], [25, -10], [-29, 7], [28, 8], [-13, -24], [12, -28],
    [-4, -30], [-29, -26], [29, -24], [35, -10], [-37, -7],
  ];
  const foliage = [0x81a945, 0x759f43, 0x93b74e, 0x648f42, 0xa2bd55];
  treeSpots.forEach(([x, z]) => {
    const y = elevation(x, z);
    const height = between(3.7, 6.5), spread = between(1.5, 2.1);
    trunks.push({ position: [x, y + height * .5, z], scale: [1, height, 1] });
    for (let n = 0; n < 5; n++) {
      const angle = n * 2.4;
      crowns.push({
        position: [x + Math.cos(angle) * spread * .48, y + height + between(-.3, .5),
          z + Math.sin(angle) * spread * .48],
        scale: [spread * .8, spread * between(.85, 1.25), spread * .8],
        color: foliage[Math.floor(random() * foliage.length)],
      });
    }
    crowns.push({ position: [x, y + height + spread * .65, z],
      scale: [spread * .8, spread, spread * .8], color: foliage[2] });
  });
  instances(trunkGeometry, bark, trunks, true);
  instances(sphere, leaf, crowns, true);
  for (let i = 0; i < 90; i++) {
    const angle = random() * Math.PI * 2;
    const distance = between(10, 30);
    const x = Math.cos(angle) * distance, z = Math.sin(angle) * distance * .8;
    const size = between(.35, .9);
    shrubs.push({ position: [x, elevation(x,z) + size * .45, z],
      scale: [size * 1.4, size, size], color: foliage[i % foliage.length] });
    if (i % 3 === 0) stones.push({
      position: [x + 1, elevation(x + 1,z) + .18, z],
      scale: [size * .7, size * .6, size], angle: random() * 6.28,
      color: i % 2 ? 0x949986 : 0xadb09a,
    });
  }
  instances(sphere, leaf, shrubs, true);
  instances(rockGeometry, material(0xffffff), stones, true);

  // Wind runs in the vertex shader, keeping the per-frame CPU work constant.
  const grassMaterial = material(0xffffff, { side: THREE.DoubleSide, vertexColors: true });
  const wind = { value: 0 };
  grassMaterial.onBeforeCompile = shader => {
    shader.uniforms.meadowTime = wind;
    shader.vertexShader = 'uniform float meadowTime;\n' + shader.vertexShader;
    shader.vertexShader = shader.vertexShader.replace('#include <begin_vertex>', `
      #include <begin_vertex>
      float phase = instanceMatrix[3].x * .7 + instanceMatrix[3].z * .5;
      transformed.x += sin(meadowTime * 1.3 + phase) * .13 * position.y * position.y;
    `);
  };
  grassMaterial.customProgramCacheKey = () => 'meadow-grass-wind-v1';
  animatedMaterials.push(wind);
  const grassGeometry = own(new THREE.BufferGeometry());
  grassGeometry.setAttribute('position', new THREE.Float32BufferAttribute([
    -.07,0,0, .07,0,0, .02,.5,0,
    0,0,-.07, 0,0,.07, .03,.4,.01,
    -.05,0,.04, .05,0,-.04, -.025,.44,.02,
  ],3));
  // Dark roots, bright tips: reads as dense, sunlit grass from above.
  const rootShade = [.32,.42,.16], tipShade = [1.15,1.2,.8];
  grassGeometry.setAttribute('color', new THREE.Float32BufferAttribute([
    ...rootShade, ...rootShade, ...tipShade, ...rootShade, ...rootShade, ...tipShade, ...rootShade, ...rootShade, ...tipShade,
  ],3));
  grassGeometry.setAttribute('normal', new THREE.Float32BufferAttribute(Array(27).fill(0).map((_, i) => i % 3 === 1 ? 1 : 0),3));
  const grass = [], flowerHeads = [], flowerCenters = [], stems = [];
  for (let i = 0; i < 42000; i++) {
    const x = between(-31,31), z = between(-29,27);
    const inside = Math.abs(x) < 8.5 && Math.abs(z) < 6.5;
    if (Math.abs(x - pathCenter(z)) < 1.1 || (inside && random() > .3)) continue;
    const y = elevation(x,z);
    const size = inside ? between(.35,.7) : between(.7,1.6);
    grass.push({ position:[x,y,z], scale:[size,size,size], angle: random()*6.28,
      color: [0x9ccf4f,0x86c043,0x74ad3c,0xb3d65e][i%4] });
    if (!inside && i % 19 === 0 && Math.abs(x) < 24 && z < 18) {
      const h = between(.24,.45);
      stems.push({ position:[x,y+h*.5,z],scale:[.05,h,.05] });
      for (let p = 0; p < 4; p++) {
        const angle = p * Math.PI / 2;
        flowerHeads.push({ position:[x+Math.cos(angle)*.065,y+h,z+Math.sin(angle)*.065],
          scale:[.085,.06,.085], color: [0x5f7df2,0xf4f1e6,0x8f7be0,0xf2a6c8][i%4] });
      }
      flowerCenters.push({ position:[x,y+h+.025,z],scale:[.035,.03,.035] });
    }
  }
  instances(grassGeometry,grassMaterial,grass);
  const petal = own(new THREE.IcosahedronGeometry(1,0));
  instances(trunkGeometry,material(0x6c964e),stems);
  instances(petal,material(0xffffff),flowerHeads);
  instances(petal,material(0xf3dc96),flowerCenters);

  // Rounded ridge silhouettes read through the scene's atmospheric fog.
  const hills = [];
  for (let i = 0; i < 19; i++) {
    const angle = i / 19 * Math.PI * 2;
    const radius = between(48,65);
    hills.push({position:[Math.cos(angle)*radius,between(-1,2),Math.sin(angle)*radius],
      scale:[between(10,19),between(7,15),between(10,16)],
      color:[0x8da7a3,0x94aca8,0xa0b3ad][i%3]});
  }
  instances(sphere,material(0xffffff),hills);

  return {
    update(time, reduced = false) {
      const seconds = reduced ? 0 : Number.isFinite(time) ? time : 0;
      animatedMaterials.forEach(uniform => { uniform.value = seconds; });
    },
    dispose() {
      scene.remove(root);
      root.traverse(object => {
        if (object.isInstancedMesh) object.dispose();
      });
      resources.forEach(resource => resource.dispose());
      resources.clear();
    },
  };
}
