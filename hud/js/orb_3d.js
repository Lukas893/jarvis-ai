// ═══════════════════════════════════════════════════════════════
// J.A.R.V.I.S. Core — Orbe 3D de Ondas Senoidais (orb_3d.js)
// ═══════════════════════════════════════════════════════════════

const container = document.getElementById('canvas-container');
let scene, camera, renderer, waveRings = [];
const ringCount = 8;
const pointsPerRing = 120;
let currentOrbState = 'IDLE';

function initOrb() {
  if (!container) return;

  scene = new THREE.Scene();

  const width = container.clientWidth || window.innerWidth;
  const height = container.clientHeight || window.innerHeight;

  camera = new THREE.PerspectiveCamera(55, width / height, 1, 1000);
  camera.position.z = 210;

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setSize(width, height);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.appendChild(renderer.domElement);

  // Paleta de ondas azuis sobrepostas do vídeo
  const colors = [0x00d4ff, 0x0088ff, 0x00f0ff, 0x3a86ff];

  for (let r = 0; r < ringCount; r++) {
    const geometry = new THREE.BufferGeometry();
    const positions = new Float32Array((pointsPerRing + 1) * 3);
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));

    const baseOpacity = 0.60 + (r * 0.04);
    const material = new THREE.LineBasicMaterial({
      color: colors[r % colors.length],
      transparent: true,
      opacity: baseOpacity,
      linewidth: 2
    });

    const line = new THREE.Line(geometry, material);
    line.userData = {
      radius: 65 + (r * 3.5),
      speed: 0.008 + (r * 0.002),
      phase: r * 0.6,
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
  const width = container.clientWidth;
  const height = container.clientHeight;
  if (!width || !height) return;

  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height);
}

function updateRingPositions(time) {
  let amp = 3.5;
  let freq = 4.0;
  let speedMult = 1.0;

  // Modulação dinâmica conforme o estado da IA
  if (currentOrbState === 'SPEAKING') {
    amp = 14.0;       // Ondas com maior amplitude na fala
    freq = 8.5;       // Maior número de ondulações
    speedMult = 2.2;  // Rotação mais rápida (efeito reator)
  } else if (currentOrbState === 'LISTENING') {
    amp = 7.5;
    freq = 6.0;
    speedMult = 1.4;
  }

  waveRings.forEach((ring) => {
    const positions = ring.geometry.attributes.position.array;
    const baseR = ring.userData.radius;
    const phase = ring.userData.phase;

    // Brilho mais intenso quando fala
    if (currentOrbState === 'SPEAKING') {
      ring.material.opacity = Math.min(1.0, ring.userData.baseOpacity + 0.3);
    } else {
      ring.material.opacity = ring.userData.baseOpacity;
    }

    for (let i = 0; i <= pointsPerRing; i++) {
      const theta = (i / pointsPerRing) * Math.PI * 2;
      const wave = Math.sin(theta * freq + time * 3.5 + phase) * amp;
      const r = baseR + wave;

      positions[i * 3] = r * Math.cos(theta);
      positions[i * 3 + 1] = r * Math.sin(theta);
      positions[i * 3 + 2] = Math.cos(theta * 2 + time * 2) * (amp * 0.8);
    }

    ring.geometry.attributes.position.needsUpdate = true;
    ring.rotation.z += ring.userData.speed * speedMult;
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

// Expõe a função de estado para o app.js
window.setOrbState = function(state) {
  currentOrbState = state;
};

// Inicialização segura via listener (evita sobrescrever outros scripts)
window.addEventListener('load', initOrb);