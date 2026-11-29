/**
 * Continuous 3D Blender-Style Story World: "Why Airplane Windows Have That Tiny Hole"
 * High-contrast dark studio + stratosphere lighting, zero transmission washout,
 * crisp 9:16 framing, real 3D tube cracks, glowing airflow streams & exploded panes.
 */
import * as THREE from 'three';

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const smoothstep = (t) => { const x = clamp(t); return x * x * (3 - 2 * x); };
const lerp = (a, b, t) => a + (b - a) * t;

function makeOvalShape(rx, ry) {
  const shape = new THREE.Shape();
  const segs = 72;
  for (let i = 0; i <= segs; i++) {
    const a = (i / segs) * Math.PI * 2;
    const ca = Math.cos(a), sa = Math.sin(a);
    const x = Math.sign(ca) * Math.pow(Math.abs(ca), 0.72) * rx;
    const y = Math.sign(sa) * Math.pow(Math.abs(sa), 0.72) * ry;
    if (i === 0) shape.moveTo(x, y);
    else shape.lineTo(x, y);
  }
  return shape;
}

function makeOvalRing(outerRx, outerRy, innerRx, innerRy, depth) {
  const shape = makeOvalShape(outerRx, outerRy);
  const hole = new THREE.Path();
  const segs = 72;
  for (let i = 0; i <= segs; i++) {
    const a = (i / segs) * Math.PI * 2;
    const ca = Math.cos(a), sa = Math.sin(a);
    const x = Math.sign(ca) * Math.pow(Math.abs(ca), 0.72) * innerRx;
    const y = Math.sign(sa) * Math.pow(Math.abs(sa), 0.72) * innerRy;
    if (i === 0) hole.moveTo(x, y);
    else hole.lineTo(x, y);
  }
  shape.holes.push(hole);
  const geom = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: 0.032,
    bevelSize: 0.028,
    bevelSegments: 4,
    curveSegments: 56,
  });
  geom.center();
  return geom;
}

function makeOvalPane(rx, ry, depth, withBreatherHole = false) {
  const shape = makeOvalShape(rx, ry);
  if (withBreatherHole) {
    const pinhole = new THREE.Path();
    pinhole.absarc(0, -ry * 0.65, 0.095, 0, Math.PI * 2, true);
    shape.holes.push(pinhole);
  }
  const geom = new THREE.ExtrudeGeometry(shape, {
    depth,
    bevelEnabled: true,
    bevelThickness: 0.022,
    bevelSize: 0.018,
    bevelSegments: 3,
    curveSegments: 56,
  });
  geom.center();
  return geom;
}

function makeTubeFromPoints(pts, radius, material) {
  const curve = new THREE.CatmullRomCurve3(pts);
  return new THREE.Mesh(new THREE.TubeGeometry(curve, 16, radius, 8, false), material);
}

export function createAirplaneWorld(scene, camera) {
  scene.background = new THREE.Color('#050a16');
  scene.fog = new THREE.FogExp2('#050a16', 0.022);

  const root = new THREE.Group();
  scene.add(root);

  // Dramatic Blender-style 3-point + rim lighting
  const keyLight = new THREE.DirectionalLight('#fff4e0', 3.2);
  keyLight.position.set(10, 12, 14);
  scene.add(keyLight);

  const rimCyan = new THREE.DirectionalLight('#38bdf8', 3.0);
  rimCyan.position.set(-12, 5, -10);
  scene.add(rimCyan);

  const warmCabinLight = new THREE.PointLight('#ff9500', 4.5, 22);
  warmCabinLight.position.set(3.2, 0.8, 4.0);
  scene.add(warmCabinLight);

  const holeGlowLight = new THREE.PointLight('#00e5ff', 0.0, 8);
  holeGlowLight.position.set(0, -0.92, 0.3);
  scene.add(holeGlowLight);

  // === STRATOSPHERE STARS + SUNLIT CLOUD DECK ===
  const starPos = new Float32Array(450 * 3);
  for (let i = 0; i < 450; i++) {
    starPos[i * 3] = (Math.random() - 0.5) * 75;
    starPos[i * 3 + 1] = 1.5 + Math.random() * 32;
    starPos[i * 3 + 2] = -26 - Math.random() * 24;
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
  root.add(new THREE.Points(starGeo, new THREE.PointsMaterial({ color: '#e0f2fe', size: 0.18, transparent: true, opacity: 0.85 })));

  // Golden horizon band
  const horizon = new THREE.Mesh(
    new THREE.PlaneGeometry(90, 16),
    new THREE.MeshBasicMaterial({ color: '#f59e0b', transparent: true, opacity: 0.18, depthWrite: false })
  );
  horizon.position.set(0, -7.2, -25);
  root.add(horizon);

  // Drifting 3D clouds far below fuselage
  const cloudMat = new THREE.MeshStandardMaterial({
    color: '#e2e8f0',
    emissive: '#334155',
    emissiveIntensity: 0.35,
    roughness: 0.9,
    transparent: true,
    opacity: 0.85,
  });
  const cloudPuffs = [];
  for (let i = 0; i < 38; i++) {
    const puff = new THREE.Mesh(new THREE.IcosahedronGeometry(1.3 + Math.random() * 1.5, 2), cloudMat);
    puff.scale.set(2.1, 0.48, 1.3);
    puff.position.set((Math.random() - 0.5) * 52, -5.5 - Math.random() * 3.8, -14 - Math.random() * 14);
    puff.userData.speed = 1.8 + Math.random() * 1.4;
    root.add(puff);
    cloudPuffs.push(puff);
  }

  // === SLEEK CURVED-LOOK AIRPLANE FUSELAGE SECTION ===
  const fuselageGroup = new THREE.Group();
  root.add(fuselageGroup);

  const aluMat = new THREE.MeshStandardMaterial({
    color: '#475569',
    metalness: 0.88,
    roughness: 0.28,
    
    transparent: true,
    opacity: 1.0,
  });

  const wallShape = new THREE.Shape();
  wallShape.moveTo(-11, -4.6);
  wallShape.lineTo(11, -4.6);
  wallShape.lineTo(11, 4.6);
  wallShape.lineTo(-11, 4.6);
  wallShape.closePath();

  for (const wx of [-3.9, 0, 3.9]) {
    const h = new THREE.Path();
    for (let i = 0; i <= 56; i++) {
      const a = (i / 56) * Math.PI * 2;
      const ca = Math.cos(a), sa = Math.sin(a);
      const x = wx + Math.sign(ca) * Math.pow(Math.abs(ca), 0.72) * 1.18;
      const y = Math.sign(sa) * Math.pow(Math.abs(sa), 0.72) * 1.56;
      if (i === 0) h.moveTo(x, y);
      else h.lineTo(x, y);
    }
    wallShape.holes.push(h);
  }

  const fuselageWall = new THREE.Mesh(new THREE.ExtrudeGeometry(wallShape, { depth: 0.34, bevelEnabled: false }), aluMat);
  fuselageWall.position.set(0, 0, -0.45);
  fuselageGroup.add(fuselageWall);

  const stripeMat = new THREE.MeshStandardMaterial({
    color: '#0ea5e9',
    emissive: '#0284c7',
    emissiveIntensity: 0.65,
    metalness: 0.5,
    roughness: 0.25,
    transparent: true,
    opacity: 1.0,
  });
  const stripe = new THREE.Mesh(new THREE.BoxGeometry(22, 0.30, 0.06), stripeMat);
  stripe.position.set(0, -2.4, -0.09);
  fuselageGroup.add(stripe);

  const ribMat = new THREE.MeshStandardMaterial({ color: '#334155', metalness: 0.85, roughness: 0.35, transparent: true, opacity: 1.0 });
  for (const rx of [-1.95, 1.95, -5.85, 5.85]) {
    const rib = new THREE.Mesh(new THREE.BoxGeometry(0.18, 9.0, 0.52), ribMat);
    rib.position.set(rx, 0, -0.25);
    fuselageGroup.add(rib);
  }

  // === HERO 3-PANE WINDOW ASSEMBLY (Explodes cleanly along Z!) ===
  // Z < 0 = OUTSIDE STRATOSPHERE, Z > 0 = INSIDE PRESSURIZED CABIN
  const windowAsm = new THREE.Group();
  root.add(windowAsm);

  const ringMatOuter = new THREE.MeshStandardMaterial({ color: '#94a3b8', metalness: 0.92, roughness: 0.20, clearcoat: 0.8 });
  const ringMatMid = new THREE.MeshStandardMaterial({ color: '#64748b', metalness: 0.88, roughness: 0.24 });
  const ringMatInner = new THREE.MeshStandardMaterial({ color: '#cbd5e1', metalness: 0.45, roughness: 0.35 });

  // 1) OUTER STRUCTURAL PANE
  const outerGroup = new THREE.Group();
  const outerGlassMat = new THREE.MeshStandardMaterial({
    color: '#38bdf8',
    emissive: '#0284c7',
    emissiveIntensity: 0.28,
    roughness: 0.08,
    metalness: 0.15,
    
    transparent: true,
    opacity: 0.34,
    depthWrite: false,
  });
  const outerPane = new THREE.Mesh(makeOvalPane(1.06, 1.42, 0.14, false), outerGlassMat);
  const outerRing = new THREE.Mesh(makeOvalRing(1.26, 1.64, 1.04, 1.40, 0.24), ringMatOuter);
  const outerRimMat = new THREE.MeshBasicMaterial({ color: '#ffb020', transparent: true, opacity: 0.25 });
  const outerRimGlow = new THREE.Mesh(makeOvalRing(1.11, 1.47, 1.04, 1.40, 0.18), outerRimMat);
  outerGroup.add(outerPane, outerRing, outerRimGlow);

  // REAL 3D TUBULAR SPIDERWEB FRACTURE CRACKS ON OUTER PANE (blazing red-orange!)
  const crackGroup = new THREE.Group();
  const crackMat = new THREE.MeshStandardMaterial({
    color: '#ff3b1f',
    emissive: '#ff2a00',
    emissiveIntensity: 3.2,
    transparent: true,
    opacity: 0.0,
  });
  const cCenter = new THREE.Vector3(0.06, 0.08, -0.09);
  for (let r = 0; r < 14; r++) {
    const ang = (r / 14) * Math.PI * 2 + (r % 2) * 0.14;
    const pts = [cCenter.clone()];
    for (let s = 1; s <= 4; s++) {
      const dist = s * 0.24;
      const jit = Math.sin(r * 5.7 + s * 2.9) * 0.09;
      pts.push(new THREE.Vector3(
        clamp(cCenter.x + Math.cos(ang + jit) * dist, -0.98, 0.98),
        clamp(cCenter.y + Math.sin(ang + jit) * dist * 1.28, -1.32, 1.32),
        -0.09
      ));
    }
    crackGroup.add(makeTubeFromPoints(pts, 0.009, crackMat));
  }
  for (const rad of [0.24, 0.50, 0.78]) {
    const pts = [];
    for (let i = 0; i <= 16; i++) {
      const a = (i / 16) * Math.PI * 2;
      const jr = rad * (0.88 + 0.18 * Math.sin(i * 4.3));
      pts.push(new THREE.Vector3(
        clamp(cCenter.x + Math.cos(a) * jr, -0.96, 0.96),
        clamp(cCenter.y + Math.sin(a) * jr * 1.26, -1.30, 1.30),
        -0.09
      ));
    }
    crackGroup.add(makeTubeFromPoints(pts, 0.007, crackMat));
  }
  outerGroup.add(crackGroup);
  windowAsm.add(outerGroup);

  // 2) MIDDLE FAIL-SAFE PANE WITH PRECISION 3D BREATHER PINHOLE
  const midGroup = new THREE.Group();
  const midGlassMat = new THREE.MeshStandardMaterial({
    color: '#38bdf8',
    emissive: '#0ea5e9',
    emissiveIntensity: 0.30,
    roughness: 0.08,
    metalness: 0.15,
    
    transparent: true,
    opacity: 0.36,
    depthWrite: false,
  });
  const midPane = new THREE.Mesh(makeOvalPane(1.04, 1.40, 0.13, true), midGlassMat);
  const midRing = new THREE.Mesh(makeOvalRing(1.24, 1.62, 1.02, 1.38, 0.20), ringMatMid);
  const midRimMat = new THREE.MeshBasicMaterial({ color: '#38bdf8', transparent: true, opacity: 0.45 });
  const midRimGlow = new THREE.Mesh(makeOvalRing(1.08, 1.44, 1.02, 1.38, 0.16), midRimMat);

  const holeCollarMat = new THREE.MeshStandardMaterial({
    color: '#ffb020',
    emissive: '#ff9500',
    emissiveIntensity: 2.8,
    metalness: 0.5,
    roughness: 0.15,
  });
  const holeCollar = new THREE.Mesh(new THREE.TorusGeometry(0.105, 0.028, 16, 40), holeCollarMat);
  holeCollar.position.set(0, -1.40 * 0.65, 0.0);
  midGroup.add(midPane, midRing, midRimGlow, holeCollar);
  windowAsm.add(midGroup);

  // 3) INNER THIN PLASTIC SCRATCH SHIELD
  const innerGroup = new THREE.Group();
  const innerGlassMat = new THREE.MeshStandardMaterial({
    color: '#e2e8f0',
    emissive: '#64748b',
    emissiveIntensity: 0.20,
    roughness: 0.15,
    metalness: 0.05,
    
    transparent: true,
    opacity: 0.28,
    depthWrite: false,
  });
  const innerPane = new THREE.Mesh(makeOvalPane(1.02, 1.38, 0.05, false), innerGlassMat);
  const innerRing = new THREE.Mesh(makeOvalRing(1.20, 1.58, 1.00, 1.36, 0.13), ringMatInner);

  const scratchMat = new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.0 });
  const scratchGroup = new THREE.Group();
  for (let i = 0; i < 6; i++) {
    const sx = -0.52 + i * 0.18;
    const sy = -0.35 + Math.sin(i * 2.1) * 0.52;
    scratchGroup.add(makeTubeFromPoints([
      new THREE.Vector3(sx, sy, 0.04),
      new THREE.Vector3(sx + 0.25, sy + 0.22, 0.04),
    ], 0.011, scratchMat));
  }
  innerGroup.add(innerPane, innerRing, scratchGroup);
  windowAsm.add(innerGroup);

  // === 3D PRESSURIZED CABIN AIR MOLECULES (320 glowing warm-amber spheres) ===
  const molCount = 320;
  const molMat = new THREE.MeshStandardMaterial({
    color: '#ffb020',
    emissive: '#ff8c00',
    emissiveIntensity: 2.2,
    transparent: true,
    opacity: 0.0,
  });
  const molecules = new THREE.InstancedMesh(new THREE.SphereGeometry(0.042, 10, 10), molMat, molCount);
  const molSeeds = [];
  for (let i = 0; i < molCount; i++) {
    molSeeds.push({
      x: (Math.random() - 0.5) * 2.1,
      y: (Math.random() - 0.5) * 2.7,
      z: 0.45 + Math.random() * 2.6,
      sp: 0.7 + Math.random() * 1.4,
      ph: Math.random() * Math.PI * 2,
    });
  }
  root.add(molecules);

  // === 3D PRESSURE FORCE ARROWS ===
  const arrowGroup = new THREE.Group();
  const arrowMat = new THREE.MeshStandardMaterial({
    color: '#ffb020',
    emissive: '#ff9500',
    emissiveIntensity: 2.4,
    transparent: true,
    opacity: 0.0,
  });
  const forceArrows = [];
  for (let i = 0; i < 7; i++) {
    const g = new THREE.Group();
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.72, 12), arrowMat);
    shaft.rotation.x = Math.PI / 2;
    const head = new THREE.Mesh(new THREE.ConeGeometry(0.11, 0.30, 16), arrowMat);
    head.rotation.x = -Math.PI / 2;
    head.position.z = -0.46;
    g.add(shaft, head);
    g.userData = { ax: i < 4 ? -0.38 : 0.38, ay: -0.9 + (i % 4) * 0.6, phase: i * 0.16 };
    arrowGroup.add(g);
    forceArrows.push(g);
  }
  root.add(arrowGroup);

  // === 3D BREATHER HOLE CYAN AIRFLOW STREAM ===
  const flowCount = 170;
  const flowMat = new THREE.MeshStandardMaterial({
    color: '#38bdf8',
    emissive: '#00e5ff',
    emissiveIntensity: 2.8,
    transparent: true,
    opacity: 0.0,
  });
  const flowParticles = new THREE.InstancedMesh(new THREE.SphereGeometry(0.040, 10, 10), flowMat, flowCount);
  const flowSeeds = [];
  for (let i = 0; i < flowCount; i++) {
    flowSeeds.push({ u: i / flowCount, spiral: Math.random() * Math.PI * 2, scale: 0.7 + Math.random() * 0.7 });
  }
  root.add(flowParticles);

  // === 3D HUMIDITY DROPLETS VENTING OUT (Beat 6) ===
  const dropCount = 130;
  const dropMat = new THREE.MeshStandardMaterial({
    color: '#e0f2fe',
    emissive: '#38bdf8',
    emissiveIntensity: 2.0,
    transparent: true,
    opacity: 0.0,
  });
  const droplets = new THREE.InstancedMesh(new THREE.OctahedronGeometry(0.045, 1), dropMat, dropCount);
  const dropSeeds = [];
  for (let i = 0; i < dropCount; i++) {
    dropSeeds.push({ u: i / dropCount, xOff: (Math.random() - 0.5) * 1.4, yOff: 1.2 - Math.random() * 0.4, wobble: Math.random() * 6.28 });
  }
  root.add(droplets);

  const dummy = new THREE.Object3D();

  // Properly distanced 9:16 cinema camera choreography (frames the ENTIRE 3D assembly cleanly!)
  const camKeyframes = [
    // Beat 0: Exterior sleek fuselage glide -> approaching oval window & glowing pinhole
    { p0: [-4.8, 0.9, -9.2], p1: [-1.4, -0.3, -6.2], l0: [0.3, -0.1, 0.0], l1: [0.0, -0.35, 0.0] },
    // Beat 1: Orbit cleanly to 3/4 profile cutaway showing pressurized amber cabin air & 3D arrows
    { p0: [-1.4, -0.3, -6.2], p1: [6.8, 0.7, -3.2], l0: [0.0, -0.35, 0.0], l1: [0.0, 0.0, 0.35] },
    // Beat 2: Wide 3/4 view framing ALL 3 exploded acrylic panes simultaneously with breathing room!
    { p0: [6.8, 0.7, -3.2], p1: [8.4, 1.0, 3.6], l0: [0.0, 0.0, 0.35], l1: [0.0, 0.0, 0.0] },
    // Beat 3: Smooth orbit onto inner thin scratch shield separating forward
    { p0: [8.4, 1.0, 3.6], p1: [4.6, 0.4, 6.4], l0: [0.0, 0.0, 0.0], l1: [0.0, 0.0, 1.35] },
    // Beat 4: Clean macro 3/4 dive focusing on middle pane breather hole + cyan airflow stream -> amber outer pane!
    { p0: [4.6, 0.4, 6.4], p1: [5.6, -0.55, 2.2], l0: [0.0, 0.0, 1.35], l1: [0.0, -0.45, -0.35] },
    // Beat 5: Smooth exterior orbit on +X side framing BOTH glowing red cracked outer pane & emerald middle fail-safe!
    { p0: [5.6, -0.55, 2.2], p1: [5.4, 0.65, -6.4], l0: [0.0, -0.45, -0.35], l1: [0.0, 0.0, -0.55] },
    // Beat 6: Glides smoothly alongside air cavity watching glowing blue humidity droplets vent through breather hole
    { p0: [5.4, 0.65, -6.4], p1: [5.4, -0.35, -1.6], l0: [0.0, 0.0, -0.55], l1: [0.0, -0.35, -0.35] },
    // Beat 7: Panes reassemble cleanly into gleaming fuselage & camera pulls back over sunset clouds
    { p0: [5.4, -0.35, -1.6], p1: [-5.8, 1.2, -10.0], l0: [0.0, -0.35, -0.35], l1: [0.3, -0.1, 0.0] },
  ];

  return {
    update(t, beatIdx, beatProg) {
      const bi = Math.min(camKeyframes.length - 1, Math.max(0, beatIdx));
      const e = smoothstep(beatProg);

      const kf = camKeyframes[bi];
      camera.position.set(
        lerp(kf.p0[0], kf.p1[0], e) + Math.sin(t * 0.8) * 0.09,
        lerp(kf.p0[1], kf.p1[1], e) + Math.cos(t * 0.7) * 0.07,
        lerp(kf.p0[2], kf.p1[2], e)
      );
      camera.lookAt(lerp(kf.l0[0], kf.l1[0], e), lerp(kf.l0[1], kf.l1[1], e), lerp(kf.l0[2], kf.l1[2], e));

      for (const puff of cloudPuffs) {
        puff.position.x -= puff.userData.speed * 0.032;
        if (puff.position.x < -26) puff.position.x = 26;
      }

      // Fuselage cutaway opacity
      let fuseAlpha = 1.0;
      if (bi === 0) fuseAlpha = 1.0;
      else if (bi === 1) fuseAlpha = lerp(1.0, 0.14, smoothstep(beatProg * 1.4));
      else if (bi >= 2 && bi <= 6) fuseAlpha = 0.0;
      else if (bi === 7) fuseAlpha = lerp(0.0, 1.0, smoothstep(beatProg * 1.2));
      aluMat.opacity = fuseAlpha;
      stripeMat.opacity = fuseAlpha;
      ribMat.opacity = fuseAlpha;
      fuselageGroup.visible = fuseAlpha > 0.03;

      // Exploded separation along Z
      let explode = 0.08;
      if (bi === 2) explode = lerp(0.08, 1.0, smoothstep(beatProg * 1.35));
      else if (bi >= 3 && bi <= 6) explode = 1.0;
      else if (bi === 7) explode = lerp(1.0, 0.08, smoothstep(beatProg * 1.3));

      const outerZ = -0.22 - explode * 1.25;
      const midZ = 0.0;
      let innerZ = 0.22 + explode * 1.25;
      if (bi === 3) innerZ += Math.sin(beatProg * Math.PI) * 0.45;

      outerGroup.position.z = outerZ;
      midGroup.position.z = midZ;
      innerGroup.position.z = innerZ;

      // Highlight states
      const loadGlow = bi === 4 ? smoothstep(beatProg) : (bi === 1 ? 0.6 * smoothstep(beatProg) : 0.0);
      outerRimMat.opacity = 0.25 + loadGlow * 0.75;
      outerRimMat.color.set(bi === 5 ? '#ff3b1f' : '#ffb020');
      outerGlassMat.color.set(bi === 5 ? '#ef4444' : (loadGlow > 0.2 ? '#ffb020' : '#38bdf8'));
      outerGlassMat.emissive.set(bi === 5 ? '#dc2626' : (loadGlow > 0.2 ? '#f59e0b' : '#0284c7'));
      outerGlassMat.emissiveIntensity = bi === 5 ? 0.65 : (0.28 + loadGlow * 0.65);

      scratchGroup.visible = (bi === 3);
      scratchMat.opacity = bi === 3 ? 0.9 * Math.sin(beatProg * Math.PI) : 0.0;
      innerGlassMat.opacity = bi === 3 ? 0.48 : 0.26;

      holeCollarMat.emissiveIntensity = (bi === 0 || bi === 4 || bi === 6) ? (2.8 + 1.0 * Math.sin(t * 7)) : 1.1;
      holeGlowLight.intensity = (bi === 4 || bi === 6) ? 4.0 : 0.7;

      // Beat 5: Dramatic red 3D spiderweb fracture + blazing emerald fail-safe middle pane
      if (bi === 5) {
        const crackAppear = smoothstep(beatProg * 2.2);
        crackMat.opacity = crackAppear;
        crackGroup.visible = true;
        midGlassMat.color.set('#34d399');
        midGlassMat.emissive.set('#10b981');
        midGlassMat.emissiveIntensity = 0.55 + 1.45 * smoothstep((beatProg - 0.15) * 1.8);
        midGlassMat.opacity = 0.58;
        midRimMat.color.set('#34d399');
        midRimMat.opacity = 0.95;
      } else {
        crackMat.opacity = 0.0;
        crackGroup.visible = false;
        midGlassMat.color.set('#38bdf8');
        midGlassMat.emissive.set('#0ea5e9');
        midGlassMat.emissiveIntensity = bi === 4 ? 0.6 : 0.28;
        midGlassMat.opacity = 0.36;
        midRimMat.color.set('#38bdf8');
        midRimMat.opacity = 0.45;
      }

      // Pressurized Cabin Molecules
      const molVis = bi === 1 ? smoothstep(beatProg * 2.0) : (bi === 5 ? 0.65 : 0.0);
      molMat.opacity = molVis * 0.92;
      molecules.visible = molVis > 0.02;
      if (molecules.visible) {
        for (let i = 0; i < molCount; i++) {
          const s = molSeeds[i];
          const px = s.x + Math.sin(t * s.sp + s.ph) * 0.28;
          const py = s.y + Math.cos(t * s.sp * 0.8 + s.ph) * 0.28;
          const pz = s.z - ((t * s.sp * 0.5) % 1.6) + 0.7;
          dummy.position.set(px, py, Math.max(innerZ + 0.18, pz));
          dummy.scale.setScalar(0.85 + 0.35 * Math.sin(t * 4 + s.ph));
          dummy.updateMatrix();
          molecules.setMatrixAt(i, dummy.matrix);
        }
        molecules.instanceMatrix.needsUpdate = true;
      }

      // 3D Force Arrows
      const arrVis = bi === 1 ? smoothstep(beatProg * 1.8) : 0.0;
      arrowMat.opacity = arrVis * 0.95;
      arrowGroup.visible = arrVis > 0.02;
      if (arrowGroup.visible) {
        for (const a of forceArrows) {
          const p = (t * 0.85 + a.userData.phase) % 1.0;
          a.position.set(a.userData.ax, a.userData.ay, 2.2 - p * 2.2);
          a.scale.setScalar(0.75 + Math.sin(p * Math.PI) * 0.55);
        }
      }

      // Breather-Hole Glowing Cyan Airflow Stream
      const flowVis = bi === 4 ? smoothstep(beatProg * 2.0) : 0.0;
      flowMat.opacity = flowVis * 0.95;
      flowParticles.visible = flowVis > 0.02;
      if (flowParticles.visible) {
        for (let i = 0; i < flowCount; i++) {
          const s = flowSeeds[i];
          const u = (s.u + t * 0.38) % 1.0;
          let px, py, pz;
          if (u < 0.42) {
            const k = u / 0.42;
            const r = (1.0 - k) * 0.65;
            px = Math.cos(s.spiral + k * 4) * r;
            py = lerp(-0.35, -0.91, k) + Math.sin(s.spiral) * r * 0.45;
            pz = lerp(1.35, 0.0, k);
          } else {
            const k = (u - 0.42) / 0.58;
            px = Math.sin(s.spiral + k * 3.5) * (0.05 + k * 0.78);
            py = lerp(-0.91, 1.18, k);
            pz = lerp(-0.08, outerZ + 0.18, Math.min(1, k * 2.3)) + Math.cos(s.spiral + k * 5) * 0.18;
          }
          dummy.position.set(px, py, pz);
          dummy.scale.setScalar(s.scale * Math.sin(u * Math.PI));
          dummy.updateMatrix();
          flowParticles.setMatrixAt(i, dummy.matrix);
        }
        flowParticles.instanceMatrix.needsUpdate = true;
      }

      // Humidity Droplets Venting Out
      const dropVis = bi === 6 ? smoothstep(beatProg * 1.8) : 0.0;
      dropMat.opacity = dropVis * 0.92;
      droplets.visible = dropVis > 0.02;
      if (droplets.visible) {
        for (let i = 0; i < dropCount; i++) {
          const s = dropSeeds[i];
          const u = (s.u + t * 0.30) % 1.0;
          const px = lerp(s.xOff * 0.55, 0.0, smoothstep(u * 1.15)) + Math.sin(t * 3 + s.wobble) * 0.05 * (1 - u);
          const py = lerp(s.yOff, -0.91, u);
          const pz = lerp(outerZ * 0.52, 0.25, smoothstep((u - 0.65) * 3.0));
          dummy.position.set(px, py, pz);
          dummy.scale.setScalar(0.65 + 0.55 * Math.sin(u * Math.PI));
          dummy.updateMatrix();
          droplets.setMatrixAt(i, dummy.matrix);
        }
        droplets.instanceMatrix.needsUpdate = true;
      }

      // Clean 3D-projected labels
      const pins = [];
      if (bi === 2) {
        pins.push(
          { pos: new THREE.Vector3(0, 1.68, outerZ), text: 'OUTER PANE', color: '#ffb020' },
          { pos: new THREE.Vector3(0, -1.68, midZ), text: 'MIDDLE PANE', color: '#38bdf8' },
          { pos: new THREE.Vector3(0, 1.68, innerZ), text: 'INNER SHIELD', color: '#e2e8f0' }
        );
      } else if (bi === 4) {
        pins.push(
          { pos: new THREE.Vector3(0, -0.91, midZ), text: 'BREATHER HOLE', color: '#38bdf8' },
          { pos: new THREE.Vector3(0, 1.1, outerZ), text: 'TAKES FULL LOAD', color: '#ffb020' }
        );
      } else if (bi === 5) {
        pins.push(
          { pos: new THREE.Vector3(-0.35, 1.15, outerZ), text: 'CRACKED OUTER', color: '#ff4520' },
          { pos: new THREE.Vector3(0.4, -0.95, midZ), text: 'FAIL-SAFE HOLDS', color: '#34d399' }
        );
      }
      return pins;
    },
  };
}
