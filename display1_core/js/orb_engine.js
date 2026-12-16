/**
 * ============================================================================
 * RAFAEL OS 1.0.0 // REATOR QUÂNTICO MIRA LAB (FIEL AO VÍDEO ORIGINAL)
 * ============================================================================
 * Correções Visuais Aplicadas para o Senhor Lukas:
 *  - ZERO bola branca opaca no centro (interior escuro com enxame de micro-partículas nítidas)
 *  - ZERO ovais rosas na horizontal (nebulosa orgânica escura e discreta)
 *  - Quando o RAFAEL fala: o Anel de Ouro 155px e as 14 Órbitas 3D em Ouro/Âmbar queimam
 *    com fogo dourado intenso e ondas harmônicas masculinas e agressivas (ou Verde Matrix
 *    quando o Modo Hacker / Pentest Swarm está ativo!)
 * ============================================================================
 */

(function (window) {
  'use strict';

  class SinusoidalRingEngine {
    constructor(canvasId) {
      this.canvas = document.getElementById(canvasId) || document.getElementById('centerOrbCanvas');
      if (!this.canvas) return;

      this.ctx = this.canvas.getContext('2d');
      this.width = window.innerWidth;
      this.height = window.innerHeight;

      this.audioLevel = 0.08;
      this.targetAudioLevel = 0.08;
      this.speakIntensity = 0.0;
      this.targetSpeakIntensity = 0.0;
      this.isSpeaking = false;
      this.isListening = false;
      this.isThinking = false;
      this.isPaused = false;
      this.globalTime = 0.0;
      this.shockwaves = [];
      this.animationFrameId = null;

      this.params = {
        howManyLines: 14,
        lineThickness: 1.45,
        lineBrightness: 2.6,
        closestOrbit: 0.95,
        farthestOrbit: 2.08,
        chaosShape: 0.62,
        baseTiltRad: 31.0 * (Math.PI / 180.0),
        speedMovement: 1.05,
        containmentRadius: 155.0,
        containmentThickness: 2.3,
        coreParticleCount: 160,
        floatingDustCount: 95
      };

      this.lineOrbits = [];
      this.coreParticles = [];
      this.floatingDust = [];
      this.speakingWords = [];
      this.activeWord = '';
      this.wordTargets = [];
      this.wordTimer = null;
      this.textSamplerCanvas = document.createElement('canvas');
      this.textSamplerCanvas.width = 280;
      this.textSamplerCanvas.height = 90;
      this.textSamplerCtx = this.textSamplerCanvas.getContext('2d', { willReadFrequently: true });

      this.initCanvas();
      this.init3DOrbits();
      this.initCoreCluster();
      this.initFloatingDust();

      this.animate = this.animate.bind(this);
      this.onResize = this.onResize.bind(this);

      window.addEventListener('resize', this.onResize);
      this.animate();
    }

    initCanvas() {
      this.width = window.innerWidth;
      this.height = window.innerHeight;
      this.canvas.width = this.width;
      this.canvas.height = this.height;
    }

    onResize() {
      this.initCanvas();
    }

    isHackerMode() {
      return document.body && document.body.classList.contains('hacker-mode');
    }

    init3DOrbits() {
      this.lineOrbits = [];
      const count = this.params.howManyLines;

      for (let i = 0; i < count; i++) {
        const norm = i / (count - 1);
        const radiusScale = this.params.closestOrbit + norm * (this.params.farthestOrbit - this.params.closestOrbit);
        const baseRadius = this.params.containmentRadius * radiusScale;

        // 75% Ouro/Âmbar Quente, 25% Índigo Profundo (fiel ao MIRA LAB, sem rosa choque)
        const isGold = (i % 4 !== 1);
        const yawAngle = (i * Math.PI) / (count * 0.5);
        const pitchAngle = this.params.baseTiltRad + ((i % 4) - 1.5) * 0.18;
        const rollAngle = i * 0.22;

        this.lineOrbits.push({
          index: i,
          baseRadius: baseRadius,
          yaw: yawAngle,
          pitch: pitchAngle,
          roll: rollAngle,
          yawSpeed: 0.003 * this.params.speedMovement * (i % 2 === 0 ? 1 : -1),
          pitchSpeed: 0.0018 * (i % 3 === 0 ? 1 : -1),
          isGold: isGold,
          phaseOffset: i * 0.45
        });
      }
    }

    initCoreCluster() {
      this.coreParticles = [];
      for (let i = 0; i < this.params.coreParticleCount; i++) {
        const theta = Math.random() * Math.PI * 2;
        const phi = Math.acos(Math.random() * 2 - 1);
        const r = Math.pow(Math.random(), 0.72) * (this.params.containmentRadius * 0.72);

        this.coreParticles.push({
          theta: theta,
          phi: phi,
          r: r,
          baseR: r,
          speedTheta: (0.008 + Math.random() * 0.016) * (i % 2 === 0 ? 1 : -1),
          speedPhi: (0.005 + Math.random() * 0.012) * (i % 3 === 0 ? 1 : -1),
          size: 0.8 + Math.random() * 1.5,
          isGold: Math.random() > 0.28,
          sparkPhase: Math.random() * Math.PI * 2
        });
      }
    }

    initFloatingDust() {
      this.floatingDust = [];
      for (let i = 0; i < this.params.floatingDustCount; i++) {
        this.floatingDust.push({
          x: (Math.random() - 0.5) * this.width * 0.9,
          y: (Math.random() - 0.5) * 380,
          vx: (Math.random() - 0.5) * 0.35,
          vy: (Math.random() - 0.5) * 0.25,
          size: 0.7 + Math.random() * 1.4,
          alphaPhase: Math.random() * Math.PI * 2,
          isGold: Math.random() > 0.4
        });
      }
    }

    setAudioLevel(level) {
      if (typeof level === 'number' && !isNaN(level)) {
        this.targetAudioLevel = Math.max(0.06, Math.min(1.0, level));
      }
    }

    setSpeakingState(speaking) {
      this.isSpeaking = Boolean(speaking);
      this.targetAudioLevel = this.isSpeaking ? 0.78 : 0.08;
      this.targetSpeakIntensity = this.isSpeaking ? 1.0 : 0.0;
      if (this.isSpeaking) {
        this.spawnShockwave();
      } else {
        this.activeWord = '';
        this.wordTargets = [];
        if (this.wordTimer) {
          clearInterval(this.wordTimer);
          this.wordTimer = null;
        }
      }
    }

    setSpeakingWords(text, keywords) {
      if (this.wordTimer) {
        clearInterval(this.wordTimer);
        this.wordTimer = null;
      }
      let words = Array.isArray(keywords) && keywords.length ? keywords.slice(0, 12) : [];
      if (!words.length && typeof text === 'string' && text.trim()) {
        const stop = new Set(['PARA', 'COMO', 'ISSO', 'ESTA', 'ESTÁ', 'ESTE', 'ESSA', 'ESSE', 'MAIS', 'MUITO', 'TUDO', 'AQUI', 'AGORA', 'PORQUE', 'VOCÊ']);
        words = (text.toUpperCase().match(/[A-ZÀ-Ÿ0-9]{4,}/g) || [])
          .filter((w) => !stop.has(w))
          .slice(0, 12);
      }
      this.speakingWords = words;
      if (!words.length) {
        this.activeWord = '';
        this.wordTargets = [];
        return;
      }
      let idx = 0;
      const updateWord = () => {
        if (!this.isSpeaking || idx >= this.speakingWords.length) {
          this.activeWord = '';
          this.wordTargets = [];
          if (this.wordTimer) {
            clearInterval(this.wordTimer);
            this.wordTimer = null;
          }
          return;
        }
        this.activeWord = this.speakingWords[idx++];
        this.sampleWordParticles(this.activeWord);
      };
      updateWord();
      this.wordTimer = setInterval(updateWord, 950);
    }

    sampleWordParticles(word) {
      if (!this.textSamplerCtx || !word) {
        this.wordTargets = [];
        return;
      }
      const w = this.textSamplerCanvas.width;
      const h = this.textSamplerCanvas.height;
      const sctx = this.textSamplerCtx;
      sctx.clearRect(0, 0, w, h);
      const fontSize = word.length > 9 ? 26 : (word.length > 6 ? 32 : 38);
      sctx.font = `900 ${fontSize}px "Orbitron", "Segoe UI", sans-serif`;
      sctx.textAlign = 'center';
      sctx.textBaseline = 'middle';
      sctx.fillStyle = '#ffffff';
      sctx.fillText(word, w / 2, h / 2);

      const img = sctx.getImageData(0, 0, w, h).data;
      const pts = [];
      const step = 3;
      for (let y = 0; y < h; y += step) {
        for (let x = 0; x < w; x += step) {
          const alpha = img[(y * w + x) * 4 + 3];
          if (alpha > 128) {
            pts.push({
              ox: (x - w / 2) * 0.92,
              oy: (y - h / 2) * 0.92
            });
          }
        }
      }
      this.wordTargets = pts;
    }

    setListeningState(listening) {
      this.isListening = Boolean(listening);
      if (!this.isSpeaking) {
        this.targetAudioLevel = this.isListening ? 0.35 : 0.08;
        this.targetSpeakIntensity = this.isListening ? 0.35 : 0.0;
      }
    }

    setThinkingState(thinking) {
      this.isThinking = Boolean(thinking);
      if (!this.isSpeaking) {
        this.targetAudioLevel = this.isThinking ? 0.45 : 0.08;
        this.targetSpeakIntensity = this.isThinking ? 0.5 : 0.0;
      }
    }

    spawnShockwave() {
      const hacker = this.isHackerMode();
      this.shockwaves.push({
        radius: this.params.containmentRadius,
        alpha: 0.65,
        color: hacker ? '0, 255, 102' : '255, 183, 77'
      });
    }

    setPaused(paused) {
      const nextPaused = Boolean(paused);
      if (this.isPaused === nextPaused) return;
      this.isPaused = nextPaused;
      if (this.isPaused) {
        if (this.animationFrameId) {
          cancelAnimationFrame(this.animationFrameId);
          this.animationFrameId = null;
        }
      } else if (!this.animationFrameId) {
        this.animate();
      }
    }

    animate() {
      if (!this.ctx || this.isPaused) return;
      const speedMult = 1.0 + this.speakIntensity * 1.25;
      this.globalTime += 0.02 * speedMult;

      if (this.isSpeaking) {
        const syllablePulse = 0.62 + Math.sin(this.globalTime * 9.0) * 0.24 + Math.cos(this.globalTime * 15.0) * 0.14;
        this.targetAudioLevel = Math.max(0.4, syllablePulse);
        if (Math.random() < 0.05) {
          this.spawnShockwave();
        }
      }

      this.audioLevel += (this.targetAudioLevel - this.audioLevel) * 0.14;
      this.speakIntensity += (this.targetSpeakIntensity - this.speakIntensity) * 0.12;

      const ctx = this.ctx;
      const cx = this.width * 0.5;
      const cy = this.height * 0.48;

      ctx.clearRect(0, 0, this.width, this.height);

      // 1. Filamentos sutis de horizonte (sem ovais rosas!)
      this.renderSubtleHorizonFilaments(ctx, cx, cy);

      // 2. Poeira estelar flutuante
      this.renderFloatingDust(ctx, cx, cy);

      // 3. Ondas sônicas de contenção ao falar
      this.renderShockwaves(ctx, cx, cy);

      // 4. Órbitas 3D posteriores
      ctx.globalCompositeOperation = 'lighter';
      this.render3DOrbits(ctx, cx, cy, true);

      // 5. Anel de Contenção 155px (Ouro Incandescente ou Verde Matrix)
      this.renderContainmentRing(ctx, cx, cy);

      // 6. Enxame de micro-partículas no vácuo central + Tipografia de Partículas Palavra por Palavra
      this.renderCoreSingularity(ctx, cx, cy);
      this.renderParticleKeyword(ctx, cx, cy);

      // 7. Órbitas 3D anteriores
      this.render3DOrbits(ctx, cx, cy, false);

      ctx.globalCompositeOperation = 'source-over';
      this.animationFrameId = requestAnimationFrame(this.animate);
    }

    renderSubtleHorizonFilaments(ctx, cx, cy) {
      ctx.save();
      const hacker = this.isHackerMode();
      const boost = this.speakIntensity;
      for (let w = 0; w < 3; w++) {
        ctx.beginPath();
        const amp = (22 + w * 14) * (1.0 + this.audioLevel * 0.45);
        const freq = 0.0035 + w * 0.001;
        for (let x = 0; x <= this.width; x += 16) {
          const distFromCenter = Math.abs(x - cx) / (this.width * 0.5);
          const envelope = Math.max(0, 1.0 - distFromCenter * 0.85);
          const y = cy + Math.sin(x * freq + this.globalTime * (0.7 + w * 0.2) + w) * amp * envelope;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.lineWidth = 1.2 + boost * 0.8;
        const alpha = 0.08 + boost * 0.12;
        ctx.strokeStyle = hacker
          ? `rgba(0, 255, 102, ${alpha})`
          : (w === 0 ? `rgba(255, 183, 77, ${alpha})` : `rgba(103, 58, 183, ${alpha})`);
        ctx.stroke();
      }
      ctx.restore();
    }

    renderShockwaves(ctx, cx, cy) {
      if (!this.shockwaves.length) return;
      ctx.save();
      for (let i = this.shockwaves.length - 1; i >= 0; i--) {
        const sw = this.shockwaves[i];
        sw.radius += 3.8 + this.audioLevel * 3.0;
        sw.alpha *= 0.93;
        if (sw.alpha < 0.02) {
          this.shockwaves.splice(i, 1);
          continue;
        }
        ctx.beginPath();
        ctx.arc(cx, cy, sw.radius, 0, Math.PI * 2);
        ctx.lineWidth = 1.5;
        ctx.strokeStyle = `rgba(${sw.color}, ${sw.alpha})`;
        ctx.shadowColor = `rgba(${sw.color}, 0.9)`;
        ctx.shadowBlur = 12;
        ctx.stroke();
      }
      ctx.restore();
    }

    render3DOrbits(ctx, cx, cy, renderBehindOnly) {
      const fov = 850;
      const pointsPerLine = 120;
      const boost = this.speakIntensity;
      const hacker = this.isHackerMode();
      const speakMod = this.audioLevel * (22.0 + boost * 18.0);
      const speedBoost = 1.0 + boost * 1.15;

      for (let l = 0; l < this.lineOrbits.length; l++) {
        const orbit = this.lineOrbits[l];
        orbit.yaw += orbit.yawSpeed * speedBoost;
        orbit.pitch += orbit.pitchSpeed * speedBoost;

        const cyaw = Math.cos(orbit.yaw);
        const syaw = Math.sin(orbit.yaw);
        const cpitch = Math.cos(orbit.pitch);
        const spitch = Math.sin(orbit.pitch);
        const croll = Math.cos(orbit.roll);
        const sroll = Math.sin(orbit.roll);

        ctx.beginPath();
        let isDrawing = false;

        for (let p = 0; p <= pointsPerLine; p++) {
          const t = (p / pointsPerLine) * Math.PI * 2;
          const wave1 = Math.sin(t * 3.0 - this.globalTime * 1.5 + orbit.phaseOffset) * (6.0 + speakMod * 0.4);
          const wave2 = Math.cos(t * 5.0 + this.globalTime * 1.0) * (3.5 * this.params.chaosShape);
          const r = orbit.baseRadius + wave1 + wave2;

          const lx = r * Math.cos(t);
          const ly = r * Math.sin(t);
          const lz = Math.sin(t * 2.0 + this.globalTime) * 18.0;

          const x1 = lx * croll - ly * sroll;
          const y1 = lx * sroll + ly * croll;
          const z1 = lz;

          const x2 = x1;
          const y2 = y1 * cpitch - z1 * spitch;
          const z2 = y1 * spitch + z1 * cpitch;

          const x3 = x2 * cyaw + z2 * syaw;
          const y3 = y2;
          const z3 = -x2 * syaw + z2 * cyaw;

          const isBehind = z3 < 0;
          if (isBehind !== renderBehindOnly) {
            isDrawing = false;
            continue;
          }

          const scale = fov / (fov + z3);
          const projX = cx + x3 * scale;
          const projY = cy + y3 * scale;

          if (!isDrawing) {
            ctx.moveTo(projX, projY);
            isDrawing = true;
          } else {
            ctx.lineTo(projX, projY);
          }
        }

        ctx.lineWidth = this.params.lineThickness * (1.0 + this.audioLevel * 0.45 + boost * 0.35);
        const alpha = renderBehindOnly
          ? Math.min(0.65, 0.30 + boost * 0.25)
          : Math.min(1.0, 0.55 + this.audioLevel * 0.35 + boost * 0.25);

        if (hacker) {
          ctx.strokeStyle = orbit.isGold
            ? `rgba(0, 255, 102, ${alpha})`
            : `rgba(0, 229, 255, ${alpha * 0.85})`;
          ctx.shadowColor = '#00ff66';
        } else if (orbit.isGold) {
          // Quando fala, o ouro esquenta para Âmbar Solar Forte (#ffb300 / #ff8f00)
          const gVal = Math.round(183 + boost * 35);
          const bVal = Math.round(77 - boost * 45);
          ctx.strokeStyle = `rgba(255, ${gVal}, ${bVal}, ${alpha})`;
          ctx.shadowColor = boost > 0.2 ? '#ffab00' : '#ffd54f';
        } else {
          ctx.strokeStyle = `rgba(126, 87, 194, ${alpha * 0.85})`;
          ctx.shadowColor = '#7e57c2';
        }
        ctx.shadowBlur = renderBehindOnly ? 6.0 : (12.0 + boost * 18.0);
        ctx.stroke();
      }
    }

    renderContainmentRing(ctx, cx, cy) {
      const boost = this.speakIntensity;
      const hacker = this.isHackerMode();
      const r = this.params.containmentRadius * (1.0 + this.audioLevel * 0.055);

      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.lineWidth = this.params.containmentThickness + boost * 1.4;
      ctx.strokeStyle = hacker
        ? `rgba(0, 255, 102, ${0.92 + boost * 0.08})`
        : `rgba(255, 193, 7, ${0.92 + boost * 0.08})`;
      ctx.shadowColor = hacker ? '#00ff66' : '#ffb300';
      ctx.shadowBlur = 20.0 + boost * 24.0;
      ctx.stroke();

      // Borda interna precisa
      ctx.beginPath();
      ctx.arc(cx, cy, r * 0.975, 0, Math.PI * 2);
      ctx.lineWidth = 1.0;
      ctx.strokeStyle = hacker ? 'rgba(0, 255, 102, 0.5)' : 'rgba(255, 213, 79, 0.6)';
      ctx.stroke();
      ctx.restore();
    }

    // Interior do Anel: Escuro Profundo com Micro-Partículas Nítidas (SEM bola branca!)
    renderCoreSingularity(ctx, cx, cy) {
      ctx.save();
      const boost = this.speakIntensity;
      const hacker = this.isHackerMode();
      const coreR = this.params.containmentRadius * 0.92;

      const gradVoid = ctx.createRadialGradient(cx, cy, 0, cx, cy, coreR);
      gradVoid.addColorStop(0.0, 'rgba(12, 4, 24, 0.65)');
      gradVoid.addColorStop(0.7, 'rgba(6, 1, 14, 0.35)');
      gradVoid.addColorStop(1.0, 'rgba(5, 0, 12, 0)');
      ctx.fillStyle = gradVoid;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
      ctx.fill();

      const speedBoost = 1.0 + boost * 1.8;
      for (let i = 0; i < this.coreParticles.length; i++) {
        const p = this.coreParticles[i];
        p.theta += p.speedTheta * speedBoost;
        p.phi += p.speedPhi * speedBoost;

        const dynamicR = p.baseR * (1.0 + this.audioLevel * 0.32);
        const x = dynamicR * Math.sin(p.phi) * Math.cos(p.theta);
        const y = dynamicR * Math.sin(p.phi) * Math.sin(p.theta) * 0.85;
        const z = dynamicR * Math.cos(p.phi);

        const fov = 400;
        const scale = fov / (fov + z);
        const px = cx + x * scale;
        const py = cy + y * scale;

        const sparkAlpha = Math.min(1.0, 0.45 + 0.55 * Math.sin(this.globalTime * 4.0 + p.sparkPhase) + boost * 0.3);
        ctx.beginPath();
        ctx.arc(px, py, p.size * scale * (1.0 + boost * 0.3), 0, Math.PI * 2);

        if (hacker) {
          ctx.fillStyle = `rgba(0, 255, 102, ${sparkAlpha})`;
          ctx.shadowColor = '#00ff66';
        } else if (p.isGold) {
          ctx.fillStyle = `rgba(255, 202, 40, ${sparkAlpha})`;
          ctx.shadowColor = '#ffb300';
        } else {
          ctx.fillStyle = `rgba(255, 248, 225, ${sparkAlpha})`;
          ctx.shadowColor = '#ffe082';
        }
        ctx.shadowBlur = 5.0 + boost * 6.0;
        ctx.fill();
      }
      ctx.restore();
    }

    renderParticleKeyword(ctx, cx, cy) {
      if (!this.isSpeaking || !this.activeWord || !this.wordTargets.length) return;
      ctx.save();
      const hacker = this.isHackerMode();
      const pulse = 1.0 + Math.sin(this.globalTime * 8.0) * 0.04;
      for (let i = 0; i < this.wordTargets.length; i++) {
        const pt = this.wordTargets[i];
        const jitterX = Math.sin(this.globalTime * 6.0 + i * 0.7) * 0.9;
        const jitterY = Math.cos(this.globalTime * 5.5 + i * 0.5) * 0.9;
        const px = cx + pt.ox * pulse + jitterX;
        const py = cy + pt.oy * pulse + jitterY;
        ctx.beginPath();
        ctx.arc(px, py, 1.35, 0, Math.PI * 2);
        ctx.fillStyle = hacker ? 'rgba(0, 255, 102, 0.92)' : 'rgba(255, 213, 79, 0.92)';
        ctx.fill();
      }
      ctx.restore();
    }

    renderFloatingDust(ctx, cx, cy) {
      ctx.save();
      const boost = this.speakIntensity;
      for (let i = 0; i < this.floatingDust.length; i++) {
        const d = this.floatingDust[i];
        d.x += d.vx * (1.0 + boost * 1.2);
        d.y += d.vy * (1.0 + boost * 1.2);

        if (d.x > this.width * 0.48) d.x = -this.width * 0.48;
        if (d.x < -this.width * 0.48) d.x = this.width * 0.48;
        if (d.y > 220) d.y = -220;
        if (d.y < -220) d.y = 220;

        const sx = cx + d.x;
        const sy = cy + d.y;
        const alpha = (0.22 + 0.4 * Math.sin(this.globalTime * 2.0 + d.alphaPhase)) * (1.0 + boost * 0.4);

        ctx.beginPath();
        ctx.arc(sx, sy, d.size, 0, Math.PI * 2);
        ctx.fillStyle = d.isGold
          ? `rgba(255, 202, 40, ${Math.min(1, alpha)})`
          : `rgba(149, 117, 205, ${Math.min(1, alpha)})`;
        ctx.fill();
      }
      ctx.restore();
    }
  }

  window.SinusoidalRingEngine = SinusoidalRingEngine;
})(window);

