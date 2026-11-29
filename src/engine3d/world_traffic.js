/**
 * Continuous 3D Blender-Style Story World: "How Traffic Lights Know Your Car Is Waiting"
 * One unbroken 3D night street & underground cutaway camera story from 0:00 to 0:54:
 *   Beat 0: Moody 3D night intersection — sleek metallic sedan pulls up & stops at glowing RED signal
 *   Beat 1: Camera glides down to asphalt beside tires — road glows subtly debunking the weight-scale myth
 *   Beat 2: Asphalt smoothly turns translucent in 3D cutaway revealing buried glowing amber octagonal copper wire loop
 *   Beat 3: Camera orbits low as luminous 3D cyan toroidal magnetic field rings pulse upward from the copper loop
 *   Beat 4: Sedan's steel underbody lights up with emerald/cyan eddy currents -> overhead 3D traffic light switches RED -> GREEN!
 *   Beat 5: Sedan drives cleanly away; sleek 3D minimalist carbon-fiber bicycle rolls up -> field barely ripples, light stays RED
 *   Beat 6: Macro orbit onto bright glowing octagonal copper seam as bike rolls right over the edge & trips the sensor
 *   Beat 7: Sweeping aerial 3D pullback of the glowing night intersection turning GREEN
 */
import * as THREE from './node_modules/three/build/three.module.min.js';

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const smoothstep = (t) => { const x = clamp(t); return x * x * (3 - 2 * x); };
const lerp = (a, b, t) => a + (b - a) * t;

function buildSedan() {
  const car = new THREE.Group();
  const paintMat = new THREE.MeshStandardMaterial({
    color: '#64748b',
    metalness: 0.85,
    roughness: 0.22,
    
    
  });
  const glassMat = new THREE.MeshStandardMaterial({ color: '#0f172a', metalness: 0.2, roughness: 0.08, clearcoat: 1.0 });
  const wheelMat = new THREE.MeshStandardMaterial({ color: '#111827', roughness: 0.85 });
  const chassisGlowMat = new THREE.MeshStandardMaterial({
    color: '#22c55e',
    emissive: '#22c55e',
    emissiveIntensity: 0.0,
    transparent: true,
    opacity: 0.0,
  });

  // Lower body + aerodynamic cabin
  const body = new THREE.Mesh(new THREE.BoxGeometry(1.58, 0.48, 3.55), paintMat);
  body.position.y = 0.50;
  const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.38, 0.44, 1.85), glassMat);
  cabin.position.set(0, 0.90, -0.15);
  const roof = new THREE.Mesh(new THREE.BoxGeometry(1.34, 0.08, 1.55), paintMat);
  roof.position.set(0, 1.14, -0.18);

  // Glowing steel chassis plate under car (lights up with eddy currents on Beat 4!)
  const underbody = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.10, 3.10), chassisGlowMat);
  underbody.position.y = 0.24;

  // Headlights & red taillights
  const hlMat = new THREE.MeshBasicMaterial({ color: '#fef3c7' });
  const tlMat = new THREE.MeshBasicMaterial({ color: '#ef4444' });
  for (const sx of [-0.55, 0.55]) {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.12, 0.06), hlMat);
    hl.position.set(sx, 0.54, 1.78);
    const tl = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.11, 0.06), tlMat);
    tl.position.set(sx, 0.56, -1.78);
    car.add(hl, tl);
  }

  // 4 wheels
  const wheelGeo = new THREE.CylinderGeometry(0.30, 0.30, 0.22, 24);
  wheelGeo.rotateZ(Math.PI / 2);
  for (const [wx, wz] of [[-0.78, 1.05], [0.78, 1.05], [-0.78, -1.05], [0.78, -1.05]]) {
    const w = new THREE.Mesh(wheelGeo, wheelMat);
    w.position.set(wx, 0.30, wz);
    car.add(w);
  }

  car.add(body, cabin, roof, underbody);
  car.userData = { chassisGlowMat };
  return car;
}

function buildBicycle() {
  const bike = new THREE.Group();
  const frameMat = new THREE.MeshStandardMaterial({ color: '#1e293b', metalness: 0.4, roughness: 0.35 });
  const rimMat = new THREE.MeshStandardMaterial({ color: '#cbd5e1', metalness: 0.85, roughness: 0.25 });

  const rearW = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.032, 12, 32), rimMat);
  rearW.rotation.y = Math.PI / 2;
  rearW.position.set(0, 0.34, -0.58);

  const frontW = new THREE.Mesh(new THREE.TorusGeometry(0.32, 0.032, 12, 32), rimMat);
  frontW.rotation.y = Math.PI / 2;
  frontW.position.set(0, 0.34, 0.58);

  const topTube = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.85, 10), frameMat);
  topTube.rotation.x = Math.PI / 2;
  topTube.position.set(0, 0.80, 0.0);

  const downTube = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.72, 10), frameMat);
  downTube.rotation.x = 0.72;
  downTube.position.set(0, 0.58, 0.22);

  const seatTube = new THREE.Mesh(new THREE.CylinderGeometry(0.024, 0.024, 0.66, 10), frameMat);
  seatTube.rotation.x = -0.25;
  seatTube.position.set(0, 0.62, -0.18);

  const handleBar = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.55, 10), frameMat);
  handleBar.rotation.z = Math.PI / 2;
  handleBar.position.set(0, 0.94, 0.44);

  bike.add(rearW, frontW, topTube, downTube, seatTube, handleBar);
  return bike;
}

export function createTrafficWorld(scene, camera) {
  scene.background = new THREE.Color('#050914');
  scene.fog = new THREE.FogExp2('#050914', 0.025);

  const root = new THREE.Group();
  scene.add(root);

  // Night city lighting
  const moon = new THREE.DirectionalLight('#93c5fd', 1.4);
  moon.position.set(-8, 14, -6);
  scene.add(moon);

  const warmStreet = new THREE.PointLight('#ffb020', 3.0, 20);
  warmStreet.position.set(3.5, 5.2, 4.0);
  scene.add(warmStreet);

  const signalGlow = new THREE.PointLight('#ef4444', 3.5, 14);
  signalGlow.position.set(0, 4.3, 4.4);
  scene.add(signalGlow);

  // === 1. DARK WET ASPHALT ROAD (smoothly turns translucent to expose buried copper coil!) ===
  const roadMat = new THREE.MeshStandardMaterial({
    color: '#111827',
    roughness: 0.42,
    metalness: 0.15,
    
    transparent: true,
    opacity: 0.96,
  });
  const roadMain = new THREE.Mesh(new THREE.PlaneGeometry(8, 30), roadMat);
  roadMain.rotation.x = -Math.PI / 2;
  root.add(roadMain);

  const roadCross = new THREE.Mesh(new THREE.PlaneGeometry(30, 8), roadMat);
  roadCross.rotation.x = -Math.PI / 2;
  roadCross.position.set(0, -0.005, 6.5);
  root.add(roadCross);

  // Crisp white stop line + lane markings
  const markMat = new THREE.MeshBasicMaterial({ color: '#e2e8f0', transparent: true, opacity: 0.85 });
  const stopLine = new THREE.Mesh(new THREE.PlaneGeometry(3.6, 0.28), markMat);
  stopLine.rotation.x = -Math.PI / 2;
  stopLine.position.set(0, 0.012, 2.55);
  root.add(stopLine);

  // Dark underground earth chamber visible beneath transparent road
  const soil = new THREE.Mesh(
    new THREE.BoxGeometry(7.6, 1.4, 7.6),
    new THREE.MeshStandardMaterial({ color: '#0a0f1d', roughness: 0.95 })
  );
  soil.position.set(0, -1.15, 0.0);
  root.add(soil);

  // Minimalist moody night city skyline buildings in background
  const bldgMat = new THREE.MeshStandardMaterial({ color: '#0f172a', roughness: 0.7, metalness: 0.3 });
  for (const [bx, bz, bw, bh] of [[-7, 11, 4, 9], [7, 12, 4.5, 11], [-8, 1, 3.5, 7], [8, 0, 3.8, 8], [-6, -9, 4, 8], [7, -8, 4, 10]]) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bw), bldgMat);
    b.position.set(bx, bh / 2 - 0.1, bz);
    root.add(b);
  }

  // === 2. BURIED OCTAGONAL COPPER WIRE INDUCTIVE LOOP (2 inches below asphalt!) ===
  const octPts = [];
  const octR = 1.48;
  for (let i = 0; i <= 8; i++) {
    const a = (i / 8) * Math.PI * 2 + Math.PI / 8;
    octPts.push(new THREE.Vector3(Math.cos(a) * octR * 0.92, -0.18, Math.sin(a) * octR * 1.25));
  }
  const coilCurve = new THREE.CatmullRomCurve3(octPts, true);
  const coilMat = new THREE.MeshStandardMaterial({
    color: '#ffb020',
    emissive: '#f59e0b',
    emissiveIntensity: 2.2,
    metalness: 0.85,
    roughness: 0.2,
  });
  const coilMesh1 = new THREE.Mesh(new THREE.TubeGeometry(coilCurve, 80, 0.055, 14, true), coilMat);
  const coilMesh2 = new THREE.Mesh(new THREE.TubeGeometry(coilCurve, 80, 0.042, 12, true), coilMat);
  coilMesh2.scale.set(0.92, 1, 0.92);
  coilMesh2.position.y = -0.06;
  root.add(coilMesh1, coilMesh2);

  // Dark tar seam visible on top of asphalt tracing the exact octagon
  const seamMat = new THREE.MeshBasicMaterial({ color: '#020617', transparent: true, opacity: 0.9 });
  const tarSeam = new THREE.Mesh(new THREE.TubeGeometry(coilCurve, 80, 0.032, 8, true), seamMat);
  tarSeam.position.y = 0.20;
  root.add(tarSeam);

  // === 3. 3D PULSING CYAN MAGNETIC FIELD RINGS ===
  const fieldRings = [];
  for (let i = 0; i < 6; i++) {
    const fm = new THREE.MeshBasicMaterial({ color: '#38bdf8', transparent: true, opacity: 0.0 });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.024, 10, 48), fm);
    ring.rotation.x = Math.PI / 2;
    root.add(ring);
    fieldRings.push({ mesh: ring, mat: fm, phase: i / 6 });
  }

  // === 4. 3D OVERHEAD TRAFFIC LIGHT TOWER (Switches RED -> GREEN live!) ===
  const poleMat = new THREE.MeshStandardMaterial({ color: '#334155', metalness: 0.75, roughness: 0.35 });
  const poleV = new THREE.Mesh(new THREE.CylinderGeometry(0.10, 0.13, 5.2, 16), poleMat);
  poleV.position.set(3.2, 2.6, 4.5);
  const poleH = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 3.8, 16), poleMat);
  poleH.rotation.z = Math.PI / 2;
  poleH.position.set(1.4, 4.95, 4.5);
  const housing = new THREE.Mesh(new THREE.BoxGeometry(0.56, 1.48, 0.42), new THREE.MeshStandardMaterial({ color: '#0f172a', roughness: 0.5 }));
  housing.position.set(0.0, 4.35, 4.5);

  const redMat = new THREE.MeshStandardMaterial({ color: '#ef4444', emissive: '#ff1e1e', emissiveIntensity: 3.0 });
  const yellowMat = new THREE.MeshStandardMaterial({ color: '#422006', emissive: '#f59e0b', emissiveIntensity: 0.05 });
  const greenMat = new THREE.MeshStandardMaterial({ color: '#052e16', emissive: '#22c55e', emissiveIntensity: 0.05 });
  const bulbGeo = new THREE.SphereGeometry(0.16, 20, 20);
  const redBulb = new THREE.Mesh(bulbGeo, redMat);
  redBulb.position.set(0, 4.78, 4.28);
  const yellowBulb = new THREE.Mesh(bulbGeo, yellowMat);
  yellowBulb.position.set(0, 4.35, 4.28);
  const greenBulb = new THREE.Mesh(bulbGeo, greenMat);
  greenBulb.position.set(0, 3.92, 4.28);
  root.add(poleV, poleH, housing, redBulb, yellowBulb, greenBulb);

  // === 5. HERO 3D SEDAN & CARBON-FIBER BICYCLE ===
  const sedan = buildSedan();
  sedan.position.set(0, 0, -4.5);
  root.add(sedan);

  const bike = buildBicycle();
  bike.position.set(0, 0, -7.5);
  bike.visible = false;
  root.add(bike);

  // Continuous 3D camera choreography across Beats 0..7
  const camKeyframes = [
    // Beat 0: Dramatic low night intersection framing red traffic signal + sedan rolling up
    { p0: [-4.6, 2.8, -8.5], p1: [-3.8, 2.4, -4.6], l0: [0, 2.2, 2.6], l1: [0, 1.5, 1.6] },
    // Beat 1: Glide smoothly down beside sedan tires onto the asphalt surface
    { p0: [-3.8, 2.4, -4.6], p1: [4.8, 1.6, 0.6], l0: [0, 1.5, 1.6], l1: [0, 0.25, 0.0] },
    // Beat 2: Road turns translucent in 3D cutaway exposing glowing amber octagonal copper loop!
    { p0: [4.8, 1.6, 0.6], p1: [5.4, 4.0, -3.8], l0: [0, 0.25, 0.0], l1: [0, -0.15, 0.0] },
    // Beat 3: Orbit low right around the pulsing cyan toroidal magnetic field rising from the coil
    { p0: [5.4, 4.0, -3.8], p1: [-5.0, 3.1, -3.4], l0: [0, -0.15, 0.0], l1: [0, 0.45, 0.0] },
    // Beat 4: Tilt up showing steel car chassis lighting up + overhead signal turning RED -> GREEN!
    { p0: [-5.0, 3.1, -3.4], p1: [-4.6, 2.7, -5.6], l0: [0, 0.45, 0.0], l1: [0, 2.1, 2.0] },
    // Beat 5: Sedan drives away; bicycle rolls into lane over center of loop — light stays RED
    { p0: [-4.6, 2.7, -5.6], p1: [4.2, 2.4, -3.8], l0: [0, 2.1, 2.0], l1: [0, 0.65, 0.2] },
    // Beat 6: Close macro view as cyclist shifts directly onto the glowing copper tar seam!
    { p0: [4.2, 2.4, -3.8], p1: [3.4, 2.0, 2.4], l0: [0, 0.65, 0.2], l1: [0.95, 0.0, 0.0] },
    // Beat 7: Sweeping aerial isometric pullback of glowing night intersection turning GREEN!
    { p0: [3.4, 2.0, 2.4], p1: [-7.0, 6.8, -8.2], l0: [0.95, 0.0, 0.0], l1: [0.0, 1.1, 1.5] },
  ];

  return {
    update(t, beatIdx, beatProg) {
      const bi = Math.min(camKeyframes.length - 1, Math.max(0, beatIdx));
      const e = smoothstep(beatProg);

      const kf = camKeyframes[bi];
      camera.position.set(
        lerp(kf.p0[0], kf.p1[0], e) + Math.sin(t * 0.7) * 0.06,
        lerp(kf.p0[1], kf.p1[1], e),
        lerp(kf.p0[2], kf.p1[2], e)
      );
      camera.lookAt(lerp(kf.l0[0], kf.l1[0], e), lerp(kf.l0[1], kf.l1[1], e), lerp(kf.l0[2], kf.l1[2], e));

      // 1. Road translucency (solid on Beats 0-1, translucent 3D X-ray cutaway on Beats 2-7!)
      let roadOp = 0.96;
      if (bi === 2) roadOp = lerp(0.96, 0.34, smoothstep(beatProg * 1.5));
      else if (bi >= 3) roadOp = 0.34;
      roadMat.opacity = roadOp;

      // 2. Sedan & Bicycle motion storytelling
      if (bi === 0) {
        sedan.visible = true;
        sedan.position.set(0, 0, lerp(-5.5, 0.0, smoothstep(beatProg * 1.15)));
        bike.visible = false;
      } else if (bi >= 1 && bi <= 4) {
        sedan.visible = true;
        sedan.position.set(0, 0, 0.0);
        bike.visible = false;
      } else if (bi === 5) {
        // Sedan pulls away into intersection, bicycle enters lane center
        sedan.visible = beatProg < 0.45;
        sedan.position.set(0, 0, lerp(0.0, 12.0, smoothstep(beatProg * 2.2)));
        bike.visible = true;
        bike.position.set(0.0, 0, lerp(-4.5, 0.0, smoothstep(beatProg * 1.4)));
      } else if (bi === 6) {
        sedan.visible = false;
        bike.visible = true;
        // Bike shifts smoothly right onto the glowing copper wire edge!
        bike.position.set(lerp(0.0, 1.22, smoothstep(beatProg * 1.3)), 0, 0.0);
      } else {
        sedan.visible = true;
        sedan.position.set(0, 0, lerp(-2.0, 0.5, e));
        bike.visible = false;
      }

      // 3. Eddy current glow on steel sedan chassis (Beat 4 & Beat 7)
      const eddyOn = (bi === 4) ? smoothstep(beatProg * 1.5) : (bi === 7 ? 0.85 : 0.0);
      sedan.userData.chassisGlowMat.opacity = eddyOn * 0.85;
      sedan.userData.chassisGlowMat.emissiveIntensity = eddyOn * (2.4 + 0.8 * Math.sin(t * 9.0));

      // 4. Overhead 3D Traffic Light state: RED -> GREEN when steel car (Beat 4) or bike on seam (Beat 6/7) trips coil!
      const isGreen = (bi === 4 && beatProg > 0.42) || (bi === 6 && beatProg > 0.65) || (bi === 7);
      redMat.emissiveIntensity = isGreen ? 0.08 : 3.2;
      greenMat.emissiveIntensity = isGreen ? 3.4 : 0.08;
      signalGlow.color.set(isGreen ? '#22c55e' : '#ef4444');

      // 5. Pulsing 3D Cyan Magnetic Field Rings rising out of buried octagonal copper coil
      const fieldVis = bi >= 2 ? 1.0 : 0.0;
      const fieldSpeed = (bi === 4 || bi === 7) ? 0.92 : 0.48;
      const fieldCol = isGreen ? '#22c55e' : '#38bdf8';
      for (const fr of fieldRings) {
        const u = (fr.phase + t * fieldSpeed) % 1.0;
        fr.mesh.position.set(0, -0.15 + u * 1.65, 0);
        fr.mesh.scale.set(0.82 + u * 0.48, 1.08 + u * 0.48, 1);
        fr.mat.color.set(fieldCol);
        fr.mat.opacity = fieldVis * Math.sin(u * Math.PI) * (bi === 5 ? 0.45 : 0.90);
      }

      // 3D-projected callout pins
      const pins = [];
      if (bi === 2) {
        pins.push({ pos: new THREE.Vector3(1.25, -0.15, 0), text: 'COPPER COIL (2" DEEP)', color: '#ffb020' });
      } else if (bi === 3) {
        pins.push({ pos: new THREE.Vector3(0, 0.85, 0), text: '50.0 kHz MAGNETIC FIELD', color: '#38bdf8' });
      } else if (bi === 4) {
        pins.push(
          { pos: new THREE.Vector3(0, 0.25, 0), text: '56.4 kHz · STEEL DETECTED', color: '#22c55e' },
          { pos: new THREE.Vector3(0, 3.9, 4.3), text: isGreen ? 'SIGNAL: GREEN' : 'TRIGGERING...', color: isGreen ? '#22c55e' : '#ffb020' }
        );
      } else if (bi === 5) {
        pins.push({ pos: new THREE.Vector3(0, 0.95, 0), text: 'LOW METAL · NOT DETECTED', color: '#ef4444' });
      } else if (bi === 6) {
        pins.push({ pos: new THREE.Vector3(1.25, 0.0, 0), text: 'PARK ON THE SEAM', color: '#22c55e' });
      }
      return pins;
    },
  };
}
