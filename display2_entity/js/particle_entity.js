/**
 * ============================================================================
 * RAFAEL OS // Display 2 - Magnetic Resonant Field Entity ("Rafael Roxo")
 * Architecture: True Electromagnetic Resonance Entity from snapinsta-1791250039.mp4
 * Visual Specifications:
 *  - Organic oval cephalic cocoon formed by concentric magnetic field loops
 *  - Luminous incandescent gold/amber neural core glowing inside the cranium
 *  - Slender convergent neck bundle (ZERO cone / ZERO rigid cylinder)
 *  - Central cardiac/torso energy nexus with concentric resonance rings
 *  - Expansive horizontal magnetic dipole wings and energy crests across shoulders
 *  - Dual-tone quantum palette: Electric Cyan (#00e5ff) + Solar Gold (#ffb700)
 * ============================================================================
 * PROPRIETÁRIO: Senhor Lukas (Anápolis - GO, Brasil)
 * POLÍTICA DE CÓDIGO: 100% Completo, Sem Abreviaturas ou Placeholders
 * ============================================================================
 */

(function (window) {
  'use strict';

  class ParticleEntityEngine {
    constructor(canvasId) {
      this.canvas = document.getElementById(canvasId) || document.querySelector('canvas');
      if (!this.canvas) {
        console.error('[MagneticEntity] Canvas não localizado:', canvasId);
        return;
      }

      this.width = window.innerWidth;
      this.height = window.innerHeight;
      this.totalParticles = 120000;

      // State
      this.isAssembling = true;
      this.assemblyProgress = 0.0;
      this.currentMode = 'HUMANOID'; // 'HUMANOID' or 'OLHO_DE_DEUS'
      this.isSpeaking = false;
      this.isListening = false;
      this.audioLevel = 0.08;
      this.targetAudioLevel = 0.08;
      this.clock = 0.0;

      // Interaction & Tracking
      this.mouse = { x: 0, y: 0, targetX: 0, targetY: 0 };
      this.rotation = { x: 0.04, y: 0.0, z: 0.0 };

      // Three.js instances
      this.scene = null;
      this.camera = null;
      this.renderer = null;
      this.particleSystem = null;
      this.geometry = null;

      // Particle Buffers (Float32Arrays)
      this.positions = new Float32Array(this.totalParticles * 3);
      this.humanoidTargets = new Float32Array(this.totalParticles * 3);
      this.globeTargets = new Float32Array(this.totalParticles * 3);
      this.sourcePositions = new Float32Array(this.totalParticles * 3);
      this.colors = new Float32Array(this.totalParticles * 3);
      this.delays = new Float32Array(this.totalParticles);
      this.originalColors = new Float32Array(this.totalParticles * 3);

      this.initEngine();
      this.bindEvents();
    }

    initEngine() {
      if (typeof THREE !== 'undefined') {
        this.initThreeJS();
      } else {
        console.warn('[MagneticEntity] Three.js indisponível. Ativando fallback.');
        this.initCanvasFallback();
      }
    }

    // ========================================================================
    // SÍNTESE DA ENTIDADE DE CAMPO MAGNÉTICO RESSONANTE (SNAPINSTA-1791250039)
    // ========================================================================
    generateAnatomicalCoordinates() {
      console.log('[MagneticEntity] Sintetizando 120.000 partículas de campo magnético...');
      const N = this.totalParticles;

      // Partição Estrutural:
      // 1. Cabeça (Casulo de Linhas de Campo Magnético): 42.000 (35%)
      // 2. Núcleo Solar / Incandescente Craniano: 24.000 (20%)
      // 3. Pescoço & Peito (Convergência e Anéis Concêntricos): 18.000 (15%)
      // 4. Asas Magnéticas dos Ombros & Cristas de Plasma: 36.000 (30%)

      const nHead = Math.floor(N * 0.35);
      const nCore = Math.floor(N * 0.20);
      const nTorso = Math.floor(N * 0.15);
      const nShoulders = N - nHead - nCore - nTorso;

      let idx = 0;

      // ----------------------------------------------------------------------
      // 1. CASULO MAGNÉTICO CEFÁLICO (35%) - Linhas de Campo Elípticas Verticais
      // ----------------------------------------------------------------------
      const numHeadLoops = 90;
      const ptsPerLoop = Math.floor(nHead / numHeadLoops);

      for (let l = 0; l < numHeadLoops; l++) {
        const phi = (l / numHeadLoops) * Math.PI * 2.0;
        const loopScale = 0.85 + (l % 5) * 0.06;

        for (let p = 0; p < ptsPerLoop; p++) {
          if (idx >= N) break;

          const t = (p / ptsPerLoop) * Math.PI * 2.0;
          const sinT = Math.sin(t);
          const cosT = Math.cos(t);

          // Geometria oval suave da cabeça (queixo afinado e topo arredondado)
          const taper = cosT < 0 ? (1.0 + cosT * 0.32) : 1.0;
          const rx = 64 * loopScale * taper;
          const ry = 82 * loopScale;
          const rz = 74 * loopScale * taper;

          const x = rx * sinT * Math.cos(phi);
          const y = 38 + ry * cosT; // Centro da cabeça em y = +38
          const z = rz * sinT * Math.sin(phi);

          this.humanoidTargets[idx * 3]     = x;
          this.humanoidTargets[idx * 3 + 1] = y;
          this.humanoidTargets[idx * 3 + 2] = z;

          // Paleta Azul Ciano Neon com Brilho Superior
          const isHighlight = Math.abs(cosT) > 0.75;
          const cr = isHighlight ? 0.35 : 0.05;
          const cg = isHighlight ? 0.95 : 0.72;
          const cb = 1.0;

          this.colors[idx * 3]     = cr;
          this.colors[idx * 3 + 1] = cg;
          this.colors[idx * 3 + 2] = cb;

          this.setupParticleCloud(idx);
          idx++;
        }
      }

      // ----------------------------------------------------------------------
      // 2. NÚCLEO SOLAR INCANDESCENTE CRANIANO (20%) - O Coração Dourado Interior
      // ----------------------------------------------------------------------
      for (let i = 0; i < nCore; i++) {
        if (idx >= N) break;

        // Distribuição volumétrica esférica gaussiana densa no centro do crânio
        const u = Math.random();
        const v = Math.random();
        const theta = u * 2.0 * Math.PI;
        const phi = Math.acos(2.0 * v - 1.0);
        const r = Math.pow(Math.random(), 0.65) * 36.0;

        const x = r * Math.sin(phi) * Math.cos(theta);
        const y = 36.0 + (r * Math.sin(phi) * Math.sin(theta)) * 1.15; // Centro no cérebro
        const z = r * Math.cos(phi);

        this.humanoidTargets[idx * 3]     = x;
        this.humanoidTargets[idx * 3 + 1] = y;
        this.humanoidTargets[idx * 3 + 2] = z;

        // Cores Quentes: Ouro Solar, Âmbar e Fogo Incandescente
        const distFromCenter = r / 36.0;
        let cr, cg, cb;
        if (distFromCenter < 0.35) {
          cr = 1.0; cg = 0.95; cb = 0.75; // Núcleo quase branco
        } else if (distFromCenter < 0.75) {
          cr = 1.0; cg = 0.72; cb = 0.12; // Dourado quente
        } else {
          cr = 0.98; cg = 0.45; cb = 0.05; // Âmbar radiante
        }

        this.colors[idx * 3]     = cr;
        this.colors[idx * 3 + 1] = cg;
        this.colors[idx * 3 + 2] = cb;

        this.setupParticleCloud(idx);
        idx++;
      }

      // ----------------------------------------------------------------------
      // 3. PESCOÇO & PEITO (15%) - Feixe de Linhas e Anéis Concêntricos
      // ----------------------------------------------------------------------
      for (let i = 0; i < nTorso; i++) {
        if (idx >= N) break;

        const ratio = i / nTorso;
        let x, y, z, cr, cg, cb;

        if (ratio < 0.45) {
          // Feixe do Pescoço Suave (y de -44 a -12)
          const tNeck = ratio / 0.45;
          const py = -12 - tNeck * 32;
          const angle = Math.random() * Math.PI * 2.0;
          const neckRadius = 18.0 + Math.sin(tNeck * Math.PI) * 4.0;

          x = neckRadius * Math.cos(angle);
          y = py;
          z = neckRadius * Math.sin(angle) * 0.85;

          cr = 0.08; cg = 0.82; cb = 1.0;
        } else {
          // Anéis Concêntricos no Peito (Chakra Cardíaco)
          const ringIdx = Math.floor(Math.random() * 8);
          const ringRadius = 16.0 + ringIdx * 8.5;
          const angle = Math.random() * Math.PI * 2.0;
          const py = -52.0 - (ringIdx * 3.2);

          x = ringRadius * Math.cos(angle) * 1.25;
          y = py + (Math.random() - 0.5) * 4.0;
          z = 12.0 + ringRadius * Math.sin(angle) * 0.45;

          // Mescla de azul e filamentos dourados
          if (ringIdx % 2 === 0) {
            cr = 1.0; cg = 0.80; cb = 0.20;
          } else {
            cr = 0.10; cg = 0.90; cb = 1.0;
          }
        }

        this.humanoidTargets[idx * 3]     = x;
        this.humanoidTargets[idx * 3 + 1] = y;
        this.humanoidTargets[idx * 3 + 2] = z;

        this.colors[idx * 3]     = cr;
        this.colors[idx * 3 + 1] = cg;
        this.colors[idx * 3 + 2] = cb;

        this.setupParticleCloud(idx);
        idx++;
      }

      // ----------------------------------------------------------------------
      // 4. ASAS MAGNÉTICAS DOS OMBROS & CRISTAS DE PLASMA (30%)
      // ----------------------------------------------------------------------
      for (let i = 0; i < nShoulders; i++) {
        if (idx >= N) break;

        const side = Math.random() > 0.5 ? 1 : -1;
        const u = Math.random();
        const span = Math.pow(u, 0.85); // Densidade maior perto do centro
        const xDist = 28 + span * 240;

        // Equação de curva do campo magnético dos ombros
        const drop = Math.pow(span, 1.4) * 68.0;
        const wave = Math.sin(span * 14.0) * 12.0 * (1.0 - span * 0.3);

        const x = side * xDist;
        const y = -62.0 - drop + wave + (Math.random() - 0.5) * 14.0;
        const z = (Math.random() - 0.5) * 58.0 * (1.0 - span * 0.4);

        this.humanoidTargets[idx * 3]     = x;
        this.humanoidTargets[idx * 3 + 1] = y;
        this.humanoidTargets[idx * 3 + 2] = z;

        // Cristas de energia com filamentos dourados e azuis
        const isGoldFilament = (i % 5 === 0);
        if (isGoldFilament) {
          this.colors[idx * 3]     = 1.0;
          this.colors[idx * 3 + 1] = 0.75;
          this.colors[idx * 3 + 2] = 0.18;
        } else {
          const fade = 1.0 - span * 0.45;
          this.colors[idx * 3]     = 0.05 * fade;
          this.colors[idx * 3 + 1] = 0.78 * fade;
          this.colors[idx * 3 + 2] = 1.0 * fade;
        }

        this.setupParticleCloud(idx);
        idx++;
      }

      // Salva cores originais para modulação de voz
      for (let j = 0; j < N * 3; j++) {
        this.originalColors[j] = this.colors[j];
      }

      // Configuração dos Alvos para o "Olho de Deus" (Globo Orbital Tático)
      this.generateGodsEyeTargets();
      console.log('[MagneticEntity] 120.000 partículas sintetizadas com sucesso.');
    }

    setupParticleCloud(i) {
      // Posições de origem para a animação quântica de entrada (nuvem cósmica)
      const startRadius = 380 + Math.random() * 450;
      const startTheta = Math.random() * Math.PI * 2;
      const startPhi = (Math.random() - 0.5) * Math.PI;

      this.sourcePositions[i * 3]     = startRadius * Math.cos(startPhi) * Math.cos(startTheta);
      this.sourcePositions[i * 3 + 1] = startRadius * Math.sin(startPhi) + (Math.random() - 0.5) * 220;
      this.sourcePositions[i * 3 + 2] = startRadius * Math.cos(startPhi) * Math.sin(startTheta);

      this.delays[i] = Math.random() * 0.42;

      this.positions[i * 3]     = this.sourcePositions[i * 3];
      this.positions[i * 3 + 1] = this.sourcePositions[i * 3 + 1];
      this.positions[i * 3 + 2] = this.sourcePositions[i * 3 + 2];
    }

    generateGodsEyeTargets() {
      const N = this.totalParticles;
      const globeRadius = 145.0;

      for (let i = 0; i < N; i++) {
        const u = Math.random();
        const v = Math.random();
        const theta = u * 2.0 * Math.PI;
        const phi = Math.acos(2.0 * v - 1.0);

        // Anéis orbitais no globo
        const isRing = (i % 7 === 0);
        const r = isRing ? (globeRadius + 18.0 + (i % 3) * 6.0) : globeRadius;

        this.globeTargets[i * 3]     = r * Math.sin(phi) * Math.cos(theta);
        this.globeTargets[i * 3 + 1] = r * Math.cos(phi);
        this.globeTargets[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);
      }
    }

    initThreeJS() {
      this.scene = new THREE.Scene();
      this.camera = new THREE.PerspectiveCamera(45, this.width / this.height, 1, 3000);
      this.camera.position.z = 460;
      this.camera.position.y = 4;

      this.renderer = new THREE.WebGLRenderer({
        canvas: this.canvas,
        antialias: true,
        alpha: true
      });
      this.renderer.setSize(this.width, this.height);
      this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));

      this.generateAnatomicalCoordinates();

      this.geometry = new THREE.BufferGeometry();
      this.geometry.setAttribute('position', new THREE.BufferAttribute(this.positions, 3));
      this.geometry.setAttribute('color', new THREE.BufferAttribute(this.colors, 3));

      const particleTexture = this.createParticleTexture();

      const material = new THREE.PointsMaterial({
        size: 2.2,
        vertexColors: true,
        map: particleTexture,
        transparent: true,
        opacity: 0.94,
        blending: THREE.AdditiveBlending,
        depthWrite: false
      });

      this.particleSystem = new THREE.Points(this.geometry, material);
      this.scene.add(this.particleSystem);

      this.startAssemblyAnimation();
      this.animate();
    }

    createParticleTexture() {
      const cvs = document.createElement('canvas');
      cvs.width = 32;
      cvs.height = 32;
      const ctx = cvs.getContext('2d');

      const grad = ctx.createRadialGradient(16, 16, 0, 16, 16, 16);
      grad.addColorStop(0, 'rgba(255, 255, 255, 1)');
      grad.addColorStop(0.25, 'rgba(0, 229, 255, 0.9)');
      grad.addColorStop(0.65, 'rgba(0, 119, 255, 0.35)');
      grad.addColorStop(1, 'rgba(0, 0, 0, 0)');

      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 32, 32);

      const tex = new THREE.Texture(cvs);
      tex.needsUpdate = true;
      return tex;
    }

    startAssemblyAnimation() {
      this.isAssembling = true;
      this.assemblyProgress = 0.0;
    }

    updatePhysics() {
      this.clock += 0.02;
      this.audioLevel += (this.targetAudioLevel - this.audioLevel) * 0.16;

      if (this.isAssembling) {
        this.assemblyProgress += 0.008;
        if (this.assemblyProgress >= 1.0) {
          this.assemblyProgress = 1.0;
          this.isAssembling = false;
        }
      }

      this.mouse.x += (this.mouse.targetX - this.mouse.x) * 0.035;
      this.mouse.y += (this.mouse.targetY - this.mouse.y) * 0.035;

      const ambientYaw = Math.sin(this.clock * 0.25) * 0.04;
      this.rotation.y = this.mouse.x * 0.24 + ambientYaw;
      this.rotation.x = 0.03 + this.mouse.y * 0.14;

      if (this.particleSystem) {
        this.particleSystem.rotation.y = this.rotation.y;
        this.particleSystem.rotation.x = this.rotation.x;
      }

      const breathScale = 1.0 + Math.sin(this.clock * 0.35) * 0.004;

      const pos = this.geometry.attributes.position.array;
      const col = this.geometry.attributes.color.array;
      const N = this.totalParticles;

      const targetArray = this.currentMode === 'HUMANOID' ? this.humanoidTargets : this.globeTargets;
      const ease = this.easeOutCubic(this.assemblyProgress);

      const speakWaveSpeed = this.clock * 4.8;
      const audioPulse = this.audioLevel * 1.5;

      for (let i = 0; i < N; i++) {
        const i3 = i * 3;

        if (this.isAssembling) {
          const delay = this.delays[i];
          let p = (this.assemblyProgress - delay) / (1.0 - delay);
          p = Math.max(0, Math.min(1, p));
          const pEase = this.easeOutCubic(p);

          pos[i3]     = this.sourcePositions[i3]     + (targetArray[i3]     - this.sourcePositions[i3])     * pEase;
          pos[i3 + 1] = this.sourcePositions[i3 + 1] + (targetArray[i3 + 1] - this.sourcePositions[i3 + 1]) * pEase;
          pos[i3 + 2] = this.sourcePositions[i3 + 2] + (targetArray[i3 + 2] - this.sourcePositions[i3 + 2]) * pEase;
        } else {
          // ESTABILIDADE SÓLIDA COM ONDULAÇÃO MAGNÉTICA EM FALA
          let wave = 0;
          if (this.isSpeaking && this.currentMode === 'HUMANOID') {
            const yTarget = targetArray[i3 + 1];
            // Onda ressonante do cérebro para os ombros
            wave = Math.sin(yTarget * 0.08 - speakWaveSpeed) * audioPulse * 1.8;
          }

          pos[i3]     = targetArray[i3] * breathScale;
          pos[i3 + 1] = targetArray[i3 + 1] * breathScale + wave;
          pos[i3 + 2] = targetArray[i3 + 2] * breathScale;
        }

        // Modulação de Brilho Quente durante Fala
        if (this.isSpeaking) {
          const origR = this.originalColors[i3];
          if (origR > 0.7) { // Partículas do núcleo solar
            col[i3 + 1] = Math.min(1.0, this.originalColors[i3 + 1] + this.audioLevel * 0.4);
            col[i3 + 2] = Math.min(1.0, this.originalColors[i3 + 2] + this.audioLevel * 0.6);
          }
        }
      }

      this.geometry.attributes.position.needsUpdate = true;
      if (this.isSpeaking) {
        this.geometry.attributes.color.needsUpdate = true;
      }
    }

    easeOutCubic(x) {
      return 1 - Math.pow(1 - x, 3);
    }

    animate() {
      this.updatePhysics();
      if (this.renderer && this.scene && this.camera) {
        this.renderer.render(this.scene, this.camera);
      }
      requestAnimationFrame(() => this.animate());
    }

    toggleMode() {
      this.currentMode = this.currentMode === 'HUMANOID' ? 'OLHO_DE_DEUS' : 'HUMANOID';
      this.startAssemblyAnimation();
      return this.currentMode;
    }

    setSpeakingState(speaking, level = 0.5) {
      this.isSpeaking = Boolean(speaking);
      this.targetAudioLevel = speaking ? Math.max(0.35, level) : 0.08;
    }

    setListeningState(listening) {
      this.isListening = Boolean(listening);
      if (listening) {
        this.targetAudioLevel = 0.2;
      }
    }

    bindEvents() {
      window.addEventListener('resize', () => {
        this.width = window.innerWidth;
        this.height = window.innerHeight;
        if (this.camera && this.renderer) {
          this.camera.aspect = this.width / this.height;
          this.camera.updateProjectionMatrix();
          this.renderer.setSize(this.width, this.height);
        }
      });

      window.addEventListener('mousemove', (e) => {
        this.mouse.targetX = (e.clientX / this.width - 0.5) * 2;
        this.mouse.targetY = -(e.clientY / this.height - 0.5) * 2;
      });
    }

    initCanvasFallback() {
      this.ctx = this.canvas.getContext('2d');
      this.canvas.width = this.width;
      this.canvas.height = this.height;
      this.generateAnatomicalCoordinates();
      this.startAssemblyAnimation();

      const renderFallback = () => {
        this.clock += 0.02;
        this.ctx.clearRect(0, 0, this.width, this.height);
        const cx = this.width / 2;
        const cy = this.height / 2;

        if (this.isAssembling) {
          this.assemblyProgress += 0.007;
          if (this.assemblyProgress >= 1) this.assemblyProgress = 1;
        }

        const ease = this.easeOutCubic(this.assemblyProgress);
        const target = this.currentMode === 'HUMANOID' ? this.humanoidTargets : this.globeTargets;

        for (let i = 0; i < this.totalParticles; i += 4) {
          const i3 = i * 3;
          const x = this.sourcePositions[i3] + (target[i3] - this.sourcePositions[i3]) * ease;
          const y = this.sourcePositions[i3 + 1] + (target[i3 + 1] - this.sourcePositions[i3 + 1]) * ease;

          const px = cx + x * 1.35;
          const py = cy - y * 1.35;

          this.ctx.fillStyle = `rgb(${this.colors[i3]*255}, ${this.colors[i3+1]*255}, ${this.colors[i3+2]*255})`;
          this.ctx.fillRect(px, py, 1.5, 1.5);
        }
        requestAnimationFrame(renderFallback);
      };
      renderFallback();
    }
  }

  window.ParticleEntityEngine = ParticleEntityEngine;

})(window);
