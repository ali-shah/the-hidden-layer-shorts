/**
 * Universal Continuous 3D Blender-Style Engineering Lab World
 * Used automatically for any newly discovered daily LLM topics so every automated
 * Short maintains the exact same cohesive, studio-lit 3D animation aesthetic.
 */
import * as THREE from './node_modules/three/build/three.module.min.js';

const smoothstep = (t) => { const x = Math.max(0, Math.min(1, t)); return x * x * (3 - 2 * x); };
const lerp = (a, b, t) => a + (b - a) * t;

export function createGenericWorld(scene, camera, accentHex = '#ffb020', secondaryHex = '#38bdf8') {
  scene.background = new THREE.Color('#060b18');
  scene.fog = new THREE.FogExp2('#060b18', 0.032);

  const root = new THREE.Group();
  scene.add(root);

  const key = new THREE.DirectionalLight('#ffffff', 2.6);
  key.position.set(7, 9, 10);
  scene.add(key);
  const rim = new THREE.DirectionalLight(secondaryHex, 2.2);
  rim.position.set(-8, 4, -6);
  scene.add(rim);

  const grid = new THREE.GridHelper(28, 28, '#1e3a5f', '#0f1d36');
  grid.position.y = -2.4;
  root.add(grid);

  // Explodable 3D precision engineering core + concentric translucent layers
  const core = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.75, 2),
    new THREE.MeshStandardMaterial({ color: accentHex, emissive: accentHex, emissiveIntensity: 0.7, metalness: 0.6, roughness: 0.2, clearcoat: 1.0 })
  );
  root.add(core);

  const rings = [];
  for (let i = 0; i < 3; i++) {
    const rm = new THREE.MeshStandardMaterial({
      color: i === 1 ? accentHex : secondaryHex,
      emissive: i === 1 ? accentHex : secondaryHex,
      emissiveIntensity: 0.45,
      metalness: 0.7,
      roughness: 0.18,
      transparent: true,
      opacity: 0.85,
    });
    const r = new THREE.Mesh(new THREE.TorusGeometry(1.3 + i * 0.42, 0.055, 16, 64), rm);
    root.add(r);
    rings.push(r);
  }

  // Orbiting glowing energy particles
  const pCount = 180;
  const pGeo = new THREE.SphereGeometry(0.035, 8, 8);
  const pMat = new THREE.MeshBasicMaterial({ color: secondaryHex });
  const particles = new THREE.InstancedMesh(pGeo, pMat, pCount);
  const dummy = new THREE.Object3D();
  root.add(particles);

  return {
    update(t, beatIdx, beatProg, totalDur) {
      const ang = (t / Math.max(1, totalDur)) * Math.PI * 2.2;
      const dist = 4.6 - 0.8 * Math.sin(beatIdx * 1.1 + smoothstep(beatProg) * Math.PI);
      camera.position.set(Math.sin(ang) * dist, 0.8 + Math.cos(ang * 0.7) * 0.9, Math.cos(ang) * dist);
      camera.lookAt(0, 0, 0);

      core.rotation.y = t * 0.6;
      core.rotation.x = t * 0.35;
      const pulse = 1.0 + 0.08 * Math.sin(t * 4.0);
      core.scale.setScalar(pulse);

      rings[0].rotation.set(t * 0.5, t * 0.3, 0);
      rings[1].rotation.set(Math.PI / 3 + t * 0.3, -t * 0.45, 0.4);
      rings[2].rotation.set(-Math.PI / 4, t * 0.25, t * 0.4);

      for (let i = 0; i < pCount; i++) {
        const u = (i / pCount) * Math.PI * 2 + t * (0.35 + (i % 5) * 0.08);
        const rad = 1.2 + (i % 7) * 0.24;
        dummy.position.set(Math.cos(u) * rad, Math.sin(u * 2 + i) * 0.85, Math.sin(u) * rad);
        dummy.scale.setScalar(0.7 + 0.4 * Math.sin(t * 5 + i));
        dummy.updateMatrix();
        particles.setMatrixAt(i, dummy.matrix);
      }
      particles.instanceMatrix.needsUpdate = true;
      return [];
    },
  };
}
