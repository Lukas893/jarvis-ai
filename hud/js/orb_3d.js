// ═══════════════════════════════════════════════════════════════
// J.A.R.V.I.S. Core — Orbe 3D Giroscópico Holográfico (orb_3d.js)
// ═══════════════════════════════════════════════════════════════

const container = document.getElementById('canvas-container');
let scene, camera, renderer, waveRings = [];
const ringCount = 8;
const pointsPerRing = 120;
let currentOrbState = 'IDLE';

function initOrb() {
  if (!container) return;

  scene = new THREE.Scene();

  const width = container.clientWidth || 360;
  const height = container.clientHeight || 360;

  // Câmera ajustada para manter os anéis compactos e elegantes
  camera = new THREE.PerspectiveCamera(50, width / height, 1, 1000);
  camera.position.z = 240;

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.innerHTML = ''; // Limpa instâncias anteriores se houver
  container.appendChild(renderer.domElement);

  // Paleta de gradientes azul reator / Stark
  const colors = [0x00d4ff, 0x0088ff, 0x00f0ff, 0x38bdf8];

  for (let r = 0; r < ringCount; r++) {
    const geometry = new THREE.BufferGeometry();
    const positions = new Float32Array((pointsPerRing + 1) * 3);
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));

    const baseOpacity = 0.55 + (r * 0.05);
    const material = new THREE.LineBasicMaterial({
      color: colors[r % colors.length],
      transparent: true,
      opacity: baseOpacity,
      linewidth: 2
    });

    const line = new THREE.Line(geometry, material);
    line.userData = {
      // Começa bem rente ao círculo central (diâmetro ~135px) e expande em camadas concêntricas
      radius: 46 + (r * 3.8),
      speed: 0.007 + (r * 0.0015),
      phase: r * 0.5,
      tiltOffset: r * 0.4,
      baseOpacity: baseOpacity
    };
    waveRings.push(line);
    scene.add(line);
  }

  window.addEventListener('resize', onWindowResize);
  animate(0);
}

function onWindowResize() {
  if (!container || !renderer || !camera) return;
  const width = container.clientWidth || 360;
  const height = container.clientHeight || 360;

  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height);
}

function updateRingPositions(time) {
  let amp = 2.5;        // Ondulações mais suaves no repouso
  let freq = 4.0;
  let speedMult = 1.0;

  // Modulação de acordo com o estado do Jarvis
  if (currentOrbState === 'SPEAKING') {
    amp = 10.0;         // Pulsação vibrante enquanto fala
    freq = 7.0;
    speedMult = 2.2;
  } else if (currentOrbState === 'LISTENING') {
    amp = 5.5;
    freq = 5.0;
    speedMult = 1.4;
  }

  waveRings.forEach((ring) => {
    const positions = ring.geometry.attributes.position.array;
    const baseR = ring.userData.radius;
    const phase = ring.userData.phase;

    // Intensidade do brilho
    if (currentOrbState === 'SPEAKING') {
      ring.material.opacity = Math.min(1.0, ring.userData.baseOpacity + 0.35);
    } else {
      ring.material.opacity = ring.userData.baseOpacity;
    }

    for (let i = 0; i <= pointsPerRing; i++) {
      const theta = (i / pointsPerRing) * Math.PI * 2;
      const wave = Math.sin(theta * freq + time * 3.2 + phase) * amp;
      const r = baseR + wave;

      positions[i * 3] = r * Math.cos(theta);
      positions[i * 3 + 1] = r * Math.sin(theta);
      positions[i * 3 + 2] = Math.cos(theta * 2 + time * 2) * (amp * 0.6);
    }

    ring.geometry.attributes.position.needsUpdate = true;
    
    // Rotação Z contínua com leve oscilação tridimensional giroscópica
    ring.rotation.z += ring.userData.speed * speedMult;
    ring.rotation.x = Math.sin(time * 0.6 + ring.userData.tiltOffset) * 0.14;
    ring.rotation.y = Math.cos(time * 0.5 + ring.userData.tiltOffset) * 0.14;
  });
}

function animate(time) {
  requestAnimationFrame(animate);
  const t = time * 0.001;
  updateRingPositions(t);
  if (renderer && scene && camera) {
    renderer.render(scene, camera);
  }
}

// Expõe a função de estado para app.js
window.setOrbState = function(state) {
  currentOrbState = state;
};

// Inicialização segura
window.addEventListener('load', initOrb);