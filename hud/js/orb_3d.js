const container = document.getElementById('canvas-container');
let scene, camera, renderer, waveRings = [];
const ringCount = 8;
const pointsPerRing = 120;
let currentOrbState = 'IDLE';

function initOrb() {
  scene = new THREE.Scene();
  camera = new THREE.PerspectiveCamera(55, container.clientWidth / container.clientHeight, 1, 1000);
  camera.position.z = 210;

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  container.appendChild(renderer.domElement);

  // Criar os múltiplos anéis de ondas azuis sobrepostos do vídeo
  const colors = [0x00d4ff, 0x0088ff, 0x00f0ff, 0x3a86ff];

  for (let r = 0; r < ringCount; r++) {
    const geometry = new THREE.BufferGeometry();
    const positions = new Float32Array((pointsPerRing + 1) * 3);
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));

    const material = new THREE.LineBasicMaterial({
      color: colors[r % colors.length],
      transparent: true,
      opacity: 0.65 + (r * 0.04),
      linewidth: 2
    });

    const line = new THREE.Line(geometry, material);
    line.userData = { radius: 65 + (r * 3.5), speed: 0.008 + (r * 0.002), phase: r * 0.6 };
    waveRings.push(line);
    scene.add(line);
  }

  window.addEventListener('resize', onWindowResize);
  animate(0);
}

function onWindowResize() {
  if (!container || !renderer || !camera) return;
  camera.aspect = container.clientWidth / container.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(container.clientWidth, container.clientHeight);
}

function updateRingPositions(time) {
  waveRings.forEach((ring, idx) => {
    const positions = ring.geometry.attributes.position.array;
    const baseR = ring.userData.radius;
    const phase = ring.userData.phase;
    
    let amp = 3.5;
    let freq = 4.0;
    if (currentOrbState === 'SPEAKING') {
      amp = 12.0;
      freq = 8.0;
    } else if (currentOrbState === 'LISTENING') {
      amp = 7.0;
      freq = 6.0;
    }

    for (let i = 0; i <= pointsPerRing; i++) {
      const theta = (i / pointsPerRing) * Math.PI * 2;
      const wave = Math.sin(theta * freq + time * 3 + phase) * amp;
      const r = baseR + wave;

      positions[i * 3] = r * Math.cos(theta);
      positions[i * 3 + 1] = r * Math.sin(theta);
      positions[i * 3 + 2] = Math.cos(theta * 2 + time * 2) * (amp * 0.8);
    }
    ring.geometry.attributes.position.needsUpdate = true;
    ring.rotation.z += ring.userData.speed;
  });
}

function animate(time) {
  requestAnimationFrame(animate);
  const t = time * 0.001;
  updateRingPositions(t);
  renderer.render(scene, camera);
}

window.setOrbState = function(state) {
  currentOrbState = state;
};

window.onload = initOrb;