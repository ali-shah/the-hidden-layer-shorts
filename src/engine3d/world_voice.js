/**
 * Continuous 3D Blender-Style Story World: "Why Your Own Voice Sounds So Weird Recorded"
 * One unbroken 3D camera journey from 0:00 to 0:57:
 *   Beat 0: Sleek floating 3D smartphone playing a live glowing cyan 3D voice-memo waveform
 *   Beat 1: Camera dives macro into phone's brushed-titanium microphone grille & vibrating MEMS diaphragm
 *   Beat 2: Smooth pullback to translucent 3D glass head models — cyan sound rings travel cleanly through air
 *   Beat 3: Camera seamlessly glides inside speaker's translucent skull — warm amber vibrations travel up jaw to 3D spiral cochlea
 *   Beat 4: 3D glowing bass equalizer columns rise beside the skull (+6 dB warm amber bone-conduction subwoofer)
 *   Beat 5: Microphone capture filter sweeps across, slicing off the amber bass columns -> thin cyan air track remains
 *   Beat 6: Glowing ear-plug pulse demo — warm bone-conduction waves boom inside the skull
 *   Beat 7: Epic 360° orbit showing both simultaneous tracks (cyan air + amber bone) in dark studio lighting
 */
import * as THREE from './node_modules/three/build/three.module.min.js';

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const smoothstep = (t) => { const x = clamp(t); return x * x * (3 - 2 * x); };
const lerp = (a, b, t) => a + (b - a) * t;

function buildTranslucentHead(colorHex, emissiveHex) {
  const g = new THREE.Group();
  const glassMat = new THREE.MeshStandardMaterial({
    color: colorHex,
    emissive: emissiveHex,
    emissiveIntensity: 0.26,
    roughness: 0.12,
    metalness: 0.12,
    transparent: true,
    opacity: 0.34,
    
    depthWrite: false,
  });
  const cranium = new THREE.Mesh(new THREE.SphereGeometry(0.92, 36, 28), glassMat);
  cranium.scale.set(0.88, 1.04, 1.02);
  cranium.position.set(0, 0.35, 0);

  const jaw = new THREE.Mesh(new THREE.CylinderGeometry(0.54, 0.36, 0.78, 28), glassMat);
  jaw.position.set(0, -0.35, 0.20);
  jaw.rotation.x = 0.18;

  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.44, 0.9, 24), glassMat);
  neck.position.set(0, -1.05, -0.05);

  // Subtle sculpted nose & ear silhouettes
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.14, 0.38, 16), glassMat);
  nose.rotation.x = Math.PI / 2;
  nose.position.set(0, 0.18, 0.96);

  // Outer ear ring on side (+X)
  const ear = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.055, 14, 28), glassMat);
  ear.rotation.y = Math.PI / 2;
  ear.position.set(0.82, 0.12, -0.06);

  // Glowing 3D spiral inner-ear cochlea inside head!
  const cochleaPts = [];
  for (let i = 0; i <= 60; i++) {
    const u = i / 60;
    const ang = u * Math.PI * 5.2;
    const rad = 0.22 * (1 - u * 0.75);
    cochleaPts.push(new THREE.Vector3(0.55 - u * 0.16, 0.12 + Math.sin(ang) * rad, -0.05 + Math.cos(ang) * rad));
  }
  const cochleaCurve = new THREE.CatmullRomCurve3(cochleaPts);
  const cochleaMat = new THREE.MeshStandardMaterial({
    color: '#ffb020',
    emissive: '#ff8c00',
    emissiveIntensity: 2.2,
    roughness: 0.2,
  });
  const cochlea = new THREE.Mesh(new THREE.TubeGeometry(cochleaCurve, 64, 0.036, 12, false), cochleaMat);

  // Vocal cord glowing emitter in throat
  const vocalMat = new THREE.MeshStandardMaterial({
    color: '#38bdf8',
    emissive: '#38bdf8',
    emissiveIntensity: 2.0,
  });
  const vocal = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.032, 12, 24), vocalMat);
  vocal.rotation.x = Math.PI / 2;
  vocal.position.set(0, -0.82, 0.06);

  g.add(cranium, jaw, neck, nose, ear, cochlea, vocal);
  g.userData = { glassMat, cochleaMat, vocalMat, ear };
  return g;
}

export function createVoiceWorld(scene, camera) {
  scene.background = new THREE.Color('#050914');
  scene.fog = new THREE.FogExp2('#050914', 0.038);

  const root = new THREE.Group();
  scene.add(root);

  // Studio lights
  const key = new THREE.DirectionalLight('#e0f2fe', 2.6);
  key.position.set(6, 9, 10);
  scene.add(key);

  const rimAmber = new THREE.DirectionalLight('#ffb020', 2.4);
  rimAmber.position.set(-8, 3, -5);
  scene.add(rimAmber);

  const skullLight = new THREE.PointLight('#ff9500', 0.0, 10);
  skullLight.position.set(0, 0.0, 0.2);
  scene.add(skullLight);

  // Subtle dark studio grid floor far below for depth
  const grid = new THREE.GridHelper(32, 32, '#1e3a5f', '#0f1d36');
  grid.position.y = -2.8;
  root.add(grid);

  // === 1. SLEEK 3D SMARTPHONE WITH LIVE WAVEFORM + MEMS MIC DIAPHRAGM ===
  const phoneGroup = new THREE.Group();
  phoneGroup.position.set(0, 0, 2.5);
  root.add(phoneGroup);

  const bodyMat = new THREE.MeshStandardMaterial({ color: '#334155', metalness: 0.9, roughness: 0.22, clearcoat: 0.7 });
  const screenMat = new THREE.MeshStandardMaterial({ color: '#0b1224', emissive: '#0c2340', emissiveIntensity: 0.6, roughness: 0.1 });
  const phoneBody = new THREE.Mesh(new THREE.BoxGeometry(1.45, 2.75, 0.16), bodyMat);
  const phoneScreen = new THREE.Mesh(new THREE.PlaneGeometry(1.30, 2.52), screenMat);
  phoneScreen.position.z = 0.085;
  phoneGroup.add(phoneBody, phoneScreen);

  // Live 3D glowing waveform bars hovering cleanly off the phone screen
  const waveBars = [];
  const barMat = new THREE.MeshStandardMaterial({ color: '#38bdf8', emissive: '#00d4ff', emissiveIntensity: 2.0 });
  for (let i = 0; i < 19; i++) {
    const b = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.4, 0.04), barMat);
    b.position.set(-0.54 + i * 0.06, 0.0, 0.14);
    phoneGroup.add(b);
    waveBars.push(b);
  }

  // Bottom MEMS microphone acoustic diaphragm cutaway inside phone edge
  const micMat = new THREE.MeshStandardMaterial({ color: '#38bdf8', emissive: '#0ea5e9', emissiveIntensity: 2.2, metalness: 0.6, roughness: 0.2 });
  const micDiaphragm = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.03, 28), micMat);
  micDiaphragm.position.set(0, -1.38, 0.0);
  const micHousing = new THREE.Mesh(new THREE.TorusGeometry(0.20, 0.035, 14, 32), bodyMat);
  micHousing.rotation.x = Math.PI / 2;
  micHousing.position.set(0, -1.38, 0.0);
  phoneGroup.add(micDiaphragm, micHousing);

  // === 2. SPEAKER HEAD & LISTENER HEAD ===
  const speakerHead = buildTranslucentHead('#bae6fd', '#0284c7');
  speakerHead.position.set(0, 0.15, -0.5);
  root.add(speakerHead);

  const listenerHead = buildTranslucentHead('#94a3b8', '#1e40af');
  listenerHead.position.set(0, 0.15, 3.6);
  listenerHead.rotation.y = Math.PI;
  listenerHead.visible = false;
  root.add(listenerHead);

  // === 3. CYAN AIR-CONDUCTION SOUND WAVE RINGS (Mouth -> Mic / Listener) ===
  const airRings = [];
  for (let i = 0; i < 8; i++) {
    const rm = new THREE.MeshBasicMaterial({ color: '#38bdf8', transparent: true, opacity: 0.0 });
    const r = new THREE.Mesh(new THREE.TorusGeometry(0.35, 0.026, 12, 48), rm);
    root.add(r);
    airRings.push({ mesh: r, mat: rm, phase: i / 8 });
  }

  // === 4. WARM AMBER BONE-CONDUCTION WAVE RINGS (Vocal Cords -> Jaw -> Spiral Cochlea) ===
  const boneRings = [];
  for (let i = 0; i < 7; i++) {
    const bm = new THREE.MeshBasicMaterial({ color: '#ffb020', transparent: true, opacity: 0.0 });
    const b = new THREE.Mesh(new THREE.TorusGeometry(0.22, 0.034, 12, 36), bm);
    root.add(b);
    boneRings.push({ mesh: b, mat: bm, phase: i / 7 });
  }

  // === 5. 3D FREQUENCY SPECTRUM TOWERS (Bass Boost vs Mic Air-Only) ===
  const eqGroup = new THREE.Group();
  eqGroup.position.set(0, -1.35, -0.5);
  root.add(eqGroup);
  const eqCols = [];
  for (let i = 0; i < 12; i++) {
    const isBass = i < 5;
    const cm = new THREE.MeshStandardMaterial({
      color: isBass ? '#ffb020' : '#38bdf8',
      emissive: isBass ? '#f59e0b' : '#0284c7',
      emissiveIntensity: 1.6,
      transparent: true,
      opacity: 0.0,
    });
    const col = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.0, 0.16), cm);
    col.position.set(-1.32 + i * 0.24, 0, 1.35);
    eqGroup.add(col);
    eqCols.push({ mesh: col, mat: cm, isBass, idx: i });
  }

  // Smooth continuous 3D camera waypoints across Beats 0..7
  const camKeyframes = [
    // Beat 0: Close hero shot on floating glowing 3D smartphone
    { p0: [0.9, 0.5, 6.8], p1: [0.0, -0.2, 5.9], l0: [0, 0, 2.5], l1: [0, -0.1, 2.5] },
    // Beat 1: Dive macro straight down under smartphone to vibrating MEMS mic diaphragm
    { p0: [0.0, -0.2, 5.9], p1: [1.5, -2.2, 4.6], l0: [0, -0.1, 2.5], l1: [0, -1.35, 2.5] },
    // Beat 2: Smooth sweep up & out to side view of speaker -> cyan air waves -> listener
    { p0: [1.5, -2.2, 4.6], p1: [8.4, 0.8, 1.55], l0: [0, -1.35, 2.5], l1: [0, 0.15, 1.4] },
    // Beat 3: Glide smoothly in close onto speaker's side profile revealing glowing amber skull/jaw -> cochlea!
    { p0: [8.4, 0.8, 1.55], p1: [4.6, 0.2, 0.8], l0: [0, 0.15, 1.4], l1: [0.15, 0.05, -0.45] },
    // Beat 4: Pull back + lower angle as 3D amber bass towers surge beside the skull
    { p0: [4.6, 0.2, 0.8], p1: [3.6, 0.5, 5.2], l0: [0.15, 0.05, -0.45], l1: [0.0, -0.15, 0.1] },
    // Beat 5: Front-3/4 angle as microphone slices off the amber bass towers leaving thin cyan treble
    { p0: [3.6, 0.5, 5.2], p1: [-3.8, 0.55, 5.2], l0: [0.0, -0.15, 0.1], l1: [0.0, -0.15, 0.2] },
    // Beat 6: Close dramatic view on outer ear & glowing inner cochlea booming with bone resonance
    { p0: [-3.8, 0.55, 5.2], p1: [3.9, 0.4, 0.4], l0: [0.0, -0.15, 0.2], l1: [0.35, 0.12, -0.55] },
    // Beat 7: Sweeping finale orbiting speaker + phone with dual glowing acoustic tracks
    { p0: [3.9, 0.4, 0.4], p1: [6.4, 1.4, 5.6], l0: [0.35, 0.12, -0.55], l1: [0.0, 0.05, 0.65] },
  ];

  return {
    update(t, beatIdx, beatProg) {
      const bi = Math.min(camKeyframes.length - 1, Math.max(0, beatIdx));
      const e = smoothstep(beatProg);

      const kf = camKeyframes[bi];
      camera.position.set(
        lerp(kf.p0[0], kf.p1[0], e) + Math.sin(t * 0.8) * 0.07,
        lerp(kf.p0[1], kf.p1[1], e) + Math.cos(t * 0.7) * 0.05,
        lerp(kf.p0[2], kf.p1[2], e)
      );
      camera.lookAt(lerp(kf.l0[0], kf.l1[0], e), lerp(kf.l0[1], kf.l1[1], e), lerp(kf.l0[2], kf.l1[2], e));

      // Phone visible on Beats 0, 1, 5, 7 (smoothly glides out of frame on head-only beats)
      const phoneY = (bi === 0 || bi === 1) ? 0.0 : (bi === 5 || bi === 7 ? -0.25 : -4.8);
      phoneGroup.position.y = lerp(phoneGroup.position.y, phoneY, 0.22);
      phoneGroup.rotation.y = Math.sin(t * 0.9) * 0.14;

      // Animate phone waveform & MEMS diaphragm vibration
      for (let i = 0; i < waveBars.length; i++) {
        const h = 0.12 + 0.62 * Math.abs(Math.sin(t * 7.5 + i * 0.55)) * Math.abs(Math.cos(t * 3.1 - i * 0.2));
        waveBars[i].scale.y = h;
      }
      micDiaphragm.position.y = -1.38 + Math.sin(t * 38.0) * 0.015;

      // Listener head visible on Beat 2 (Air conduction)
      listenerHead.visible = (bi === 2);

      // Animate Cyan Air-Conduction Wave Rings (Beats 0, 2, 5, 7)
      const airOn = (bi === 0 || bi === 2 || bi === 5 || bi === 7) ? 1.0 : 0.22;
      for (const ar of airRings) {
        const u = (ar.phase + t * 0.42) % 1.0;
        if (bi === 0) {
          ar.mesh.position.set(0, 0.0, 2.65 + u * 1.6);
          ar.mesh.scale.setScalar(0.5 + u * 2.1);
        } else {
          ar.mesh.position.set(0, 0.05, 0.55 + u * 2.6);
          ar.mesh.scale.setScalar(0.35 + u * 2.2);
        }
        ar.mat.opacity = airOn * Math.sin(u * Math.PI) * 0.85;
      }

      // Animate Warm Amber Bone-Conduction Wave Rings rising throat -> jaw -> spiral cochlea (Beats 3, 4, 6, 7)
      const boneOn = (bi === 3 || bi === 4 || bi === 6 || bi === 7) ? 1.0 : 0.0;
      skullLight.intensity = boneOn * (2.8 + 1.0 * Math.sin(t * 6.0));
      speakerHead.userData.cochleaMat.emissiveIntensity = boneOn > 0 ? (2.6 + 1.2 * Math.sin(t * 8.0)) : 0.8;

      for (const br of boneRings) {
        const u = (br.phase + t * 0.52) % 1.0;
        // Curved path from throat (0, -0.82, 0.06) through jaw up into cochlea (0.52, 0.12, -0.55)
        br.mesh.position.set(
          lerp(0.0, 0.52, u),
          lerp(-0.68, 0.27, smoothstep(u)),
          lerp(-0.32, -0.55, u)
        );
        br.mesh.rotation.set(Math.PI / 2 - u * 0.8, u * 0.7, 0);
        br.mesh.scale.setScalar(0.55 + 0.9 * Math.sin(u * Math.PI));
        br.mat.opacity = boneOn * Math.sin(u * Math.PI) * 0.92;
      }

      // Animate 3D Frequency Spectrum Towers (Beat 4 = Bass Boost, Beat 5 = Mic strips Bass!)
      const eqVis = (bi === 4 || bi === 5) ? 1.0 : 0.0;
      for (const c of eqCols) {
        c.mat.opacity = eqVis * 0.92;
        if (eqVis > 0) {
          const pulse = 0.75 + 0.25 * Math.sin(t * 8.5 + c.idx * 0.6);
          let targetH;
          if (bi === 4) {
            targetH = c.isBass ? (1.85 - c.idx * 0.12) * pulse : (0.75 + (c.idx % 3) * 0.12) * pulse;
          } else {
            // Beat 5: Bass columns smoothly collapse down as mic filters them out!
            const strip = smoothstep(beatProg * 1.4);
            targetH = c.isBass
              ? lerp(1.75, 0.16, strip) * pulse
              : (0.85 + (c.idx % 3) * 0.12) * pulse;
          }
          c.mesh.scale.y = Math.max(0.08, targetH);
          c.mesh.position.y = targetH * 0.5;
        }
      }

      // 3D-projected callout pins
      const pins = [];
      if (bi === 2) {
        pins.push({ pos: new THREE.Vector3(0, 0.55, 1.5), text: 'AIR CONDUCTION', color: '#38bdf8' });
      } else if (bi === 3) {
        pins.push(
          { pos: new THREE.Vector3(0.52, 0.28, -0.55), text: 'INNER EAR COCHLEA', color: '#ffb020' },
          { pos: new THREE.Vector3(0.15, -0.52, -0.25), text: 'BONE VIBRATIONS', color: '#ffb020' }
        );
      } else if (bi === 4) {
        pins.push({ pos: new THREE.Vector3(-0.75, 0.6, 0.85), text: 'SKULL BASS (+6 dB)', color: '#ffb020' });
      } else if (bi === 5) {
        pins.push({ pos: new THREE.Vector3(-0.75, -0.7, 0.85), text: 'BASS STRIPPED BY MIC', color: '#38bdf8' });
      }
      return pins;
    },
  };
}
