import * as THREE from './vendor/three.module.js';

const materials = new Map();
const sphere = new THREE.SphereGeometry(1, 14, 10);
const cylinder = new THREE.CylinderGeometry(1, 1, 1, 12);
const cone = new THREE.ConeGeometry(1, 1, 12);
function material(color, glow = false) {
  const key = `${color}-${glow}`;
  if (!materials.has(key)) materials.set(key, new THREE.MeshStandardMaterial({
    color, roughness: 0.76, metalness: 0.06,
    emissive: glow ? color : 0, emissiveIntensity: glow ? 1.5 : 0,
  }));
  return materials.get(key);
}
function part(parent, geometry, color, position, scale, glow = false) {
  const mesh = new THREE.Mesh(geometry, material(color, glow));
  mesh.position.set(...position);
  mesh.scale.set(...scale);
  mesh.castShadow = !glow;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}
function joint(parent, x, y, z) {
  const group = new THREE.Group();
  group.position.set(x, y, z);
  parent.add(group);
  return group;
}
function eyes(parent, y, z, color = 0xffdc8c, spacing = 0.075) {
  for (const x of [-spacing, spacing]) part(parent, sphere, color, [x,y,z], [0.025,0.036,0.02], true);
}

export function createMage() {
  const mage = new THREE.Group();
  const body = joint(mage, 0, 0, 0);
  const teal = 0x327d76;
  const dark = 0x173c42;
  const gold = 0xe3bd70;
  const legs = [-1,1].map(side => {
    const leg = joint(body, side * 0.11, 0.57, 0);
    part(leg, cylinder, dark, [0,-0.2,0], [0.085,0.4,0.085]);
    part(leg, sphere, 0x443d36, [0,-0.44,0.035], [0.1,0.1,0.16]);
    return leg;
  });
  part(body, cone, teal, [0,0.74,0], [0.34,0.65,0.27]);
  part(body, sphere, teal, [0,1.0,0], [0.24,0.31,0.19]);
  part(body, cylinder, gold, [0,0.81,0], [0.255,0.055,0.215]);
  part(body, sphere, gold, [0,0.82,0.224], [0.052,0.055,0.025]);
  const head = joint(body,0,1.31,0);
  part(head,sphere,dark,[0,0,0],[0.205,0.23,0.19]);
  part(head,sphere,0xc69d76,[0,-0.028,0.13],[0.135,0.145,0.08]);
  part(head,sphere,0x153039,[0,0.055,0.186],[0.14,0.065,0.023]);
  eyes(head,0.014,0.212,0xc9f8df,0.055);
  part(head,cylinder,teal,[0,0.17,0],[0.33,0.055,0.29]);
  const hat = part(head,cone,teal,[-0.028,0.34,-0.02],[0.22,0.39,0.21]);
  hat.rotation.z = 0.2;
  const tip = part(head,cone,teal,[-0.115,0.49,-0.02],[0.095,0.22,0.09]);
  tip.rotation.z = 0.75;
  part(head,cylinder,gold,[0,0.205,0],[0.205,0.055,0.2]);
  const arms = [-1,1].map(side => {
    const arm = joint(body,side * 0.25,1.05,0);
    part(arm,sphere,teal,[side * 0.02,-0.15,0],[0.105,0.24,0.105]);
    part(arm,sphere,0xdab48d,[side * 0.025,-0.35,0.02],[0.075,0.08,0.075]);
    arm.rotation.z = side * 0.13;
    return arm;
  });
  const staff = joint(arms[1],0.055,-0.31,0.04);
  part(staff,cylinder,0x785c38,[0,0.22,0],[0.024,1.25,0.024]);
  part(staff,cylinder,gold,[0,0.82,0],[0.07,0.1,0.07]);
  const crystal = part(staff,new THREE.OctahedronGeometry(0.105),0x9cffe4,[0,0.96,0],[1,1.5,1],true);
  mage.userData.staffTip = crystal;
  mage.userData.update = (time, casting = 0, moving = false, reduced = false) => {
    const stride = moving && !reduced ? Math.sin(time * 10) : 0;
    const cast = Math.min(1,Math.max(0,Number(casting)));
    legs[0].rotation.x = stride * 0.45;
    legs[1].rotation.x = -stride * 0.45;
    arms[0].rotation.x = -stride * 0.25;
    arms[1].rotation.x = -cast * 0.8;
    body.position.y = reduced ? 0 : Math.abs(stride) * 0.025;
    crystal.rotation.y = reduced ? 0 : time * 0.8;
  };
  return mage;
}

export function createEnemy(kind = 'spirit') {
  const actor = new THREE.Group();
  const body = joint(actor,0,0,0);
  const boss = /boss|guardian/.test(kind);
  const armored = /golem|tank|brute|armored/.test(kind) || boss;
  const archer = /archer|ranged|shooter/.test(kind);
  const healer = /healer/.test(kind);
  const swarm = /swarm|bat/.test(kind);
  const color = armored ? 0x64728b : archer ? 0xc47b43 : healer ? 0x6caa87 : 0x9273bf;
  const limbs = [];
  if (armored) {
    part(body,sphere,color,[0,0.7,0],[0.34,0.4,0.25]);
    part(body,sphere,0x39495c,[0,1.05,0],[0.24,0.23,0.23]);
    for (const side of [-1,1]) {
      const leg = joint(body,side*0.17,0.43,0);
      part(leg,cylinder,color,[0,-0.15,0],[0.12,0.3,0.12]);
      part(leg,sphere,0x39495c,[0,-0.34,0.04],[0.15,0.1,0.2]);
      limbs.push(leg);
      part(body,sphere,color,[side*0.39,0.69,0],[0.16,0.29,0.16]);
      part(body,cone,0xc6b783,[side*0.31,1.02,0],[0.12,0.26,0.12]);
    }
    eyes(body,1.06,0.222,0xffcc7a);
    part(body,new THREE.OctahedronGeometry(0.1),0xa9def4,[0,0.74,0.25],[1,1.4,0.4],true);
  } else {
    part(body,cone,color,[0,0.48,0],[0.29,0.74,0.25]);
    part(body,sphere,color,[0,0.86,0],[0.23,0.25,0.22]);
    part(body,sphere,0x30334b,[0,0.87,0.165],[0.16,0.13,0.07]);
    eyes(body,0.88,0.229,healer ? 0xd1ffd8 : 0xffdd9e);
    for (const side of [-1,1]) {
      const arm = joint(body,side*0.24,0.67,0);
      part(arm,sphere,color,[side*0.08,-0.08,0],[0.11,0.23,0.105]);
      limbs.push(arm);
      if (swarm) part(arm,cone,0x645180,[side*0.17,0.06,-0.04],[0.27,0.07,0.2]);
    }
    if (archer) {
      const bow = part(body,new THREE.TorusGeometry(0.25,0.023,6,18,Math.PI),0xe7bc75,[0.38,0.58,0.08],[1,1,1]);
      bow.rotation.z = -Math.PI/2;
    }
    if (healer) {
      part(body,cylinder,0x796246,[0.34,0.5,0],[0.025,0.9,0.025]);
      part(body,new THREE.OctahedronGeometry(0.09),0xaaffbf,[0.34,1,0],[1,1,1],true);
    }
  }
  if (boss) actor.scale.setScalar(1.62);
  if (swarm) actor.scale.setScalar(0.7);
  actor.userData.update = (time,reduced = false) => {
    const wave = reduced ? 0 : Math.sin(time * (swarm ? 12 : 3));
    body.position.y = armored ? 0 : 0.07 + wave * 0.035;
    for (let i=0;i<limbs.length;i++) {
      if (armored) limbs[i].rotation.x = wave * (i === 0 ? 0.12 : -0.12);
      else limbs[i].rotation.z = wave * (i === 0 ? 0.2 : -0.2);
    }
  };
  return actor;
}

export function createCompanion(kind = 'owl') {
  const pet = new THREE.Group();
  const dragon = kind === 'dragon';
  const spirit = kind === 'spirit';
  const color = dragon ? 0xd0a569 : spirit ? 0x9ce5d4 : 0xd8c7a3;
  part(pet,sphere,color,[0,0,0],[0.15,0.19,0.13],spirit);
  part(pet,sphere,color,[0,0.15,0.02],[0.16,0.13,0.13]);
  eyes(pet,0.17,0.145,0xffeb9e,0.065);
  const wings = [-1,1].map(side => {
    const wing = joint(pet,side*0.12,0.04,0);
    part(wing,sphere,dragon ? 0x9c7964 : color,[side*0.11,0,0],[0.17,0.035,0.1]);
    return wing;
  });
  if (dragon) part(pet,cone,color,[0,-0.06,-0.17],[0.065,0.25,0.065]).rotation.x = -1.1;
  pet.userData.update = (time,reduced = false) => {
    const flap = reduced ? 0 : Math.sin(time*9)*0.45;
    wings[0].rotation.z = flap;
    wings[1].rotation.z = -flap;
  };
  return pet;
}
