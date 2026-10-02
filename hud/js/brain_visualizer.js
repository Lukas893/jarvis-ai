// ═══════════════════════════════════════════════════════════════
// MOTOR DO CÉREBRO NEURAL 3D (brain_mode.js)
// ═══════════════════════════════════════════════════════════════

(function () {
  let scene, camera, renderer;
  let brainMeshGroup, nodePoints, synLines;
  let isBrainActive = false;
  let animId = null;

  const NODES = 260;
  const CONNECT_DIST = 18.0;

  function initThreeBrain() {
    const canvas = document.getElementById('brain-canvas');
    if (!canvas) return;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(45, 1, 1, 1000);
    camera.position.set(0, 5, 125);

    renderer = new THREE.WebGLRenderer({
      canvas: canvas,
      antialias: true,
      alpha: true
    });
    renderer.setSize(380, 380);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

    brainMeshGroup = new THREE.Group();
    scene.add(brainMeshGroup);

    // Anatomia matemática dos dois hemisférios
    const positions = [];
    const originals = [];

    for (let i = 0; i < NODES; i++) {
      const hemisphere = i % 2 === 0 ? 1 : -1;
      const u = Math.random();
      const v = Math.random();
      const theta = u * 2.0 * Math.PI;
      const phi = Math.acos(2.0 * v - 1.0);

      const rad = 27 + Math.random() * 5.5;
      let x = rad * Math.sin(phi) * Math.cos(theta) * 0.78;
      let y = rad * Math.cos(phi) * 0.92;
      let z = rad * Math.sin(phi) * Math.sin(theta) * 1.15;

      // Separação central entre os hemisférios
      x = hemisphere * (Math.abs(x) + 4.0);

      // Sulcos corticais (relevo do cérebro)
      const sulcus = Math.sin(x * 0.3) * Math.cos(y * 0.3) * Math.sin(z * 0.3) * 3.5;
      x += sulcus * 0.3;
      y += sulcus * 0.4;
      z += sulcus * 0.3;

      positions.push(x, y, z);
      originals.push({ x, y, z, phase: Math.random() * Math.PI * 2 });
    }

    // Partículas (Neurônios)
    const nodeGeo = new THREE.BufferGeometry();
    nodeGeo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));

    const nodeMat = new THREE.PointsMaterial({
      color: 0x00d4ff,
      size: 2.4,
      transparent: true,
      opacity: 0.9,
      blending: THREE.AdditiveBlending
    });

    nodePoints = new THREE.Points(nodeGeo, nodeMat);
    nodePoints.userData = { originals };
    brainMeshGroup.add(nodePoints);

    // Sinapses (Conexões)
    const linePositions = [];
    for (let i = 0; i < NODES; i++) {
      const p1 = originals[i];
      for (let j = i + 1; j < NODES; j++) {
        const p2 = originals[j];
        const dist = Math.sqrt((p1.x - p2.x) ** 2 + (p1.y - p2.y) ** 2 + (p1.z - p2.z) ** 2);
        if (dist < CONNECT_DIST) {
          linePositions.push(p1.x, p1.y, p1.z, p2.x, p2.y, p2.z);
        }
      }
    }

    const lineGeo = new THREE.BufferGeometry();
    lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(linePositions, 3));
    const lineMat = new THREE.LineBasicMaterial({
      color: 0x0066ff,
      transparent: true,
      opacity: 0.38,
      blending: THREE.AdditiveBlending
    });

    synLines = new THREE.LineSegments(lineGeo, lineMat);
    brainMeshGroup.add(synLines);
  }

  function renderLoop(time) {
    if (!isBrainActive) return;
    animId = requestAnimationFrame(renderLoop);
    const t = time * 0.001;

    if (brainMeshGroup) {
      // Rotação suave do cérebro no espaço
      brainMeshGroup.rotation.y = t * 0.28;
      brainMeshGroup.rotation.x = Math.sin(t * 0.25) * 0.12;
    }

    // Pulsação das sinapses e nós
    if (nodePoints && nodePoints.geometry) {
      const pos = nodePoints.geometry.attributes.position.array;
      const orig = nodePoints.userData.originals;
      for (let i = 0; i < orig.length; i++) {
        const item = orig[i];
        const pulse = 1.0 + Math.sin(t * 2.8 + item.phase) * 0.035;
        pos[i * 3] = item.x * pulse;
        pos[i * 3 + 1] = item.y * pulse;
        pos[i * 3 + 2] = item.z * pulse;
      }
      nodePoints.geometry.attributes.position.needsUpdate = true;
    }

    if (renderer && scene && camera) {
      renderer.render(scene, camera);
    }
  }

  // Alternador de Modo (Câmera <-> Cérebro)
  function setupToggle() {
    const btn = document.getElementById('toggle-brain-btn');
    const brainBox = document.getElementById('brain-container');
    const cameraModule = document.getElementById('module-camera');
    const orbCanvas = document.getElementById('canvas-container');
    const hudTitle = document.getElementById('hud-mode');

    if (!btn || !brainBox) return;

    btn.addEventListener('click', function () {
      isBrainActive = !isBrainActive;

      if (isBrainActive) {
        // Ativa o Modo Cérebro
        brainBox.style.display = 'flex';
        if (cameraModule) cameraModule.style.display = 'none';
        if (orbCanvas) orbCanvas.style.opacity = '0.2';
        btn.classList.add('brain-active');
        if (hudTitle) hudTitle.textContent = 'NÚCLEO NEURAL ATIVO';

        if (!renderer) initThreeBrain();
        cancelAnimationFrame(animId);
        renderLoop(0);
      } else {
        // Volta para o Modo Câmera / Reator
        brainBox.style.display = 'none';
        if (cameraModule) cameraModule.style.display = 'block';
        if (orbCanvas) orbCanvas.style.opacity = '1';
        btn.classList.remove('brain-active');
        if (hudTitle) hudTitle.textContent = 'EM ESPERA';
        cancelAnimationFrame(animId);
      }
    });
  }

  window.addEventListener('load', setupToggle);
})();