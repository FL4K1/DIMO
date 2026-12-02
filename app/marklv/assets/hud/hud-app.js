/**
 * JARVIS_DIMO Spatial Glassmorphism HUD Controller
 * Preserves 52,260-particle Three.js + GLSL orb and wires 100% of Mark-LV / DIMO runtime.
 */
(function () {
  'use strict';
      // =========================================================================
      // 1. PLASMA ORB CONFIGURATION & PRESETS
      // =========================================================================
      const PRESETS = {
        thermal: {
          topColor: new THREE.Color('#ff4518'),
          midColor: new THREE.Color('#7c2ae8'),
          botColor: new THREE.Color('#1e6bff'),
          topHotColor: new THREE.Color('#ffd29d'),
          botHotColor: new THREE.Color('#9be2ff')
        },
        nebula: {
          topColor: new THREE.Color('#ff2a85'),
          midColor: new THREE.Color('#6930c3'),
          botColor: new THREE.Color('#00d4ff'),
          topHotColor: new THREE.Color('#ffc2e2'),
          botHotColor: new THREE.Color('#b8f8ff')
        },
        solar: {
          topColor: new THREE.Color('#ffbe0b'),
          midColor: new THREE.Color('#fb5607'),
          botColor: new THREE.Color('#8338ec'),
          topHotColor: new THREE.Color('#fff3b0'),
          botHotColor: new THREE.Color('#e0aaff')
        }
      };

      const state = {
        preset: 'thermal',
        noiseAmp: 1.0,
        forceStrength: 1.0,
        forceRadius: 0.48,
        glowIntensity: 1.0,
        autoRotate: true,
        forceDirection: 1.0,
        isListening: false,
        isProcessing: false,
        isMuted: false,
        attachedFile: null
      };

      // =========================================================================
      // 2. THREE.JS SCENE, CAMERA & RENDERER
      // =========================================================================
      const container = document.getElementById('canvas-container');
      const scene = new THREE.Scene();

      const camera = new THREE.PerspectiveCamera(
        45,
        window.innerWidth / window.innerHeight,
        0.1,
        100
      );
      camera.position.set(0, 0, 4.55);

      let renderer = null;
      try {
        renderer = new THREE.WebGLRenderer({
          antialias: true,
          alpha: true,
          powerPreference: 'high-performance'
        });
        renderer.setSize(window.innerWidth, window.innerHeight);
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        container.appendChild(renderer.domElement);
      } catch (err) {
        console.warn('[HUD] WebGL initialization unavailable, continuing in 2D glass mode:', err);
        renderer = null;
      }

      // =========================================================================
      // 3. PARTICLE SPHERE GEOMETRY & CUSTOM SHADER MATERIAL (52,260 PARTICLES)
      // =========================================================================
      const orbGroup = new THREE.Group();
      scene.add(orbGroup);

      const lonSegments = 260;
      const latSegments = 200;
      const particleCount = (lonSegments + 1) * (latSegments + 1);

      const positions = new Float32Array(particleCount * 3);
      const sphereUVs = new Float32Array(particleCount * 2);
      const randoms = new Float32Array(particleCount);

      let ptr = 0;
      let uvPtr = 0;
      let randPtr = 0;

      for (let lat = 0; lat <= latSegments; lat++) {
        const v = lat / latSegments;
        const theta = v * Math.PI;
        const sinTheta = Math.sin(theta);
        const cosTheta = Math.cos(theta);

        for (let lon = 0; lon <= lonSegments; lon++) {
          const u = lon / lonSegments;
          const phi = u * Math.PI * 2;

          const x = sinTheta * Math.cos(phi);
          const y = cosTheta;
          const z = sinTheta * Math.sin(phi);

          positions[ptr++] = x;
          positions[ptr++] = y;
          positions[ptr++] = z;

          sphereUVs[uvPtr++] = u;
          sphereUVs[uvPtr++] = v;

          randoms[randPtr++] = Math.random();
        }
      }

      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
      geometry.setAttribute('aSphereUV', new THREE.BufferAttribute(sphereUVs, 2));
      geometry.setAttribute('aRandom', new THREE.BufferAttribute(randoms, 1));

      const TRAIL_LEN = 8;
      const trailPositions = [];
      const trailStrengths = new Float32Array(TRAIL_LEN);
      for (let i = 0; i < TRAIL_LEN; i++) {
        trailPositions.push(new THREE.Vector3(0, 0, 1));
        trailStrengths[i] = 0.0;
      }

      const activeColors = PRESETS[state.preset];

      const uniforms = {
        uTime: { value: 0 },
        uNoisePhase: { value: 0 },
        uNoiseAmp: { value: state.noiseAmp },
        uPointSize: { value: 2.95 },
        uPixelRatio: { value: renderer ? renderer.getPixelRatio() : Math.min(window.devicePixelRatio || 1, 2) },
        uVoiceEnergy: { value: 0.0 },
        uTrailPos: { value: trailPositions },
        uTrailStrength: { value: trailStrengths },
        uForceStrength: { value: state.forceStrength },
        uForceRadius: { value: state.forceRadius },
        uForceDirection: { value: state.forceDirection },
        uPulseOrigin: { value: new THREE.Vector3(0, 1, 0) },
        uPulseTime: { value: 10.0 },
        uPulseAmp: { value: 0.0 },
        uTopColor: { value: activeColors.topColor.clone() },
        uMidColor: { value: activeColors.midColor.clone() },
        uBotColor: { value: activeColors.botColor.clone() },
        uTopHotColor: { value: activeColors.topHotColor.clone() },
        uBotHotColor: { value: activeColors.botHotColor.clone() },
        uGlowIntensity: { value: state.glowIntensity }
      };

      const material = new THREE.ShaderMaterial({
        uniforms,
        vertexShader: document.getElementById('vertexShader').textContent,
        fragmentShader: document.getElementById('fragmentShader').textContent,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending
      });

      const plasmaOrb = new THREE.Points(geometry, material);
      orbGroup.add(plasmaOrb);

      // =========================================================================
      // 4. RESPONSIVE STAGE CENTERING (SHIFTS LEFT ON DESKTOP TO BALANCE DOCK)
      // =========================================================================
      function updateStageLayout() {
        const width = window.innerWidth;
        const height = window.innerHeight;
        camera.aspect = width / height;

        const isDockOpen = state.chatOpen !== false;
        // Center orb across full canvas when chat is collapsed, or shift cleanly left when docked
        if (width >= 1024 && isDockOpen) {
          const dockShare = 412 / width;
          state.targetOrbX = -dockShare * 1.55;
          orbGroup.position.y = 0.06;
          camera.position.z = 4.55;
        } else {
          state.targetOrbX = 0;
          orbGroup.position.y = width >= 1024 ? 0.06 : 0.14;
          camera.position.z = camera.aspect < 0.85 ? 4.65 / (camera.aspect * 1.15) : 4.55;
        }
        if (state._firstStageLayout) {
          orbGroup.position.x = state.targetOrbX;
          state._firstStageLayout = false;
        }

        camera.updateProjectionMatrix();
        if (renderer) {
          renderer.setSize(width, height);
          renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
          uniforms.uPixelRatio.value = renderer.getPixelRatio();
        }
      }
      state.chatOpen = true;
      state.targetOrbX = 0;
      state._firstStageLayout = true;
      updateStageLayout();
      window.addEventListener('resize', updateStageLayout);

      // =========================================================================
      // 5. RAYCASTING, CURSOR SCULPTING & ORBIT ROTATION
      // =========================================================================
      const raycaster = new THREE.Raycaster();
      const pointerNDC = new THREE.Vector2(-99, -99);
      const hitSphere = new THREE.Sphere(new THREE.Vector3(0, 0, 0), 1.05);
      const hitPoint = new THREE.Vector3();

      let isPointerOnOrb = false;
      let isDragging = false;
      let dragDistance = 0;
      let prevPointer = { x: 0, y: 0 };
      let rotVelocity = { x: 0, y: 0 };
      let trailTimer = 0;

      const stageInputElem = renderer ? renderer.domElement : container;

      function updatePointerHit(clientX, clientY) {
        const rect = stageInputElem.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        pointerNDC.x = ((clientX - rect.left) / rect.width) * 2 - 1;
        pointerNDC.y = -((clientY - rect.top) / rect.height) * 2 + 1;

        hitSphere.center.copy(orbGroup.position);
        raycaster.setFromCamera(pointerNDC, camera);
        const hit = raycaster.ray.intersectSphere(hitSphere, hitPoint);
        if (hit) {
          isPointerOnOrb = true;
          const localHit = orbGroup.worldToLocal(hitPoint.clone()).normalize();
          trailPositions[0].copy(localHit);
          trailStrengths[0] = Math.min(1.0, trailStrengths[0] + 0.35);
        } else {
          isPointerOnOrb = false;
        }
      }

      function triggerPulse(localOrigin) {
        uniforms.uPulseOrigin.value.copy(localOrigin || new THREE.Vector3(0, 1, 0));
        uniforms.uPulseTime.value = 0.0;
        uniforms.uPulseAmp.value = 1.15;
      }

      stageInputElem.addEventListener('pointerdown', (e) => {
        isDragging = true;
        dragDistance = 0;
        prevPointer = { x: e.clientX, y: e.clientY };
        updatePointerHit(e.clientX, e.clientY);
      });

      window.addEventListener('pointermove', (e) => {
        updatePointerHit(e.clientX, e.clientY);
        if (isDragging) {
          const dx = e.clientX - prevPointer.x;
          const dy = e.clientY - prevPointer.y;
          dragDistance += Math.hypot(dx, dy);
          rotVelocity.y = dx * 0.0045;
          rotVelocity.x = dy * 0.0045;
          orbGroup.rotation.y += rotVelocity.y;
          orbGroup.rotation.x += rotVelocity.x;
          prevPointer = { x: e.clientX, y: e.clientY };
        }
      });

      window.addEventListener('pointerup', () => {
        if (isDragging && dragDistance < 6) {
          triggerPulse(isPointerOnOrb ? trailPositions[0].clone() : new THREE.Vector3(0, 1, 0));
        }
        isDragging = false;
      });


      // Extend state with runtime bridge fields (real TTS audio reactivity & layout state)
      Object.assign(state, {
        orbState: 'STANDBY',
        ttsVoiceEnergy: 0.0,
        lastTtsEnergyAt: 0,
        hasPlaybackEnergy: false,
        activeTool: null,
        streamingBubble: null,
        streamingRaw: '',
        lastCompletedAssistantBubble: null,
        lastAssistantText: '',
        lastAssistantAt: 0,
        lastStatusKey: '',
        userName: 'User',
        chatOpen: true,
        lastOptimisticUserText: '',
        lastOptimisticAt: 0,
        engineMode: 'gemini_live',
        ambientGrid: true,
        wakeState: { available: false, installed: false, enabled: false, awake: false },
        phoneConnected: false,
        quiz: { topic: '', questions: [], index: 0, answers: [], awaitingNext: false },
        settingsSnapshot: null,
        selectedEngineChoice: 'gemini_live',
        videoActive: false,
        videoMuted: true
      });

      const Bridge = window.JarvisBridge;
      const $ = (id) => document.getElementById(id);

      // -----------------------------------------------------------------------
      // Helpers: Escaping, Markdown Light Formatter, Debounce & Bridge Helper
      // -----------------------------------------------------------------------
      function escHtml(str) {
        return String(str ?? '')
          .replace(/&/g, '&amp;')
          .replace(/</g, '&lt;')
          .replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;')
          .replace(/'/g, '&#39;');
      }

      function formatMessageHtml(rawText) {
        const normalized = String(rawText ?? '')
          .replace(/\\r\\n/g, '\n')
          .replace(/\\n/g, '\n')
          .replace(/\r\n/g, '\n');
        const safe = escHtml(normalized);
        // Code blocks ```...```
        let html = safe.replace(/```([\w-]*)\n?([\s\S]*?)```/g, (_m, lang, code) => {
          const label = lang ? `<div class="text-[10px] font-mono-tech text-cyan-300/70 uppercase mb-1">${lang}</div>` : '';
          return `<pre class="my-2 p-2.5 rounded-xl bg-black/55 border border-white/10 overflow-x-auto font-mono-tech text-[11px] leading-relaxed text-cyan-100">${label}<code>${code}</code></pre>`;
        });
        // Inline code `...`
        html = html.replace(/`([^`\n]+)`/g, '<code class="px-1.5 py-0.5 rounded bg-white/10 font-mono-tech text-[11px] text-cyan-200">$1</code>');
        // Bold **...**
        html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong class="font-semibold text-white">$1</strong>');
        // URLs (http/https)
        html = html.replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noreferrer" class="text-cyan-300 underline underline-offset-2 hover:text-cyan-200 break-all">$1</a>');
        html = html.replace(/\n/g, '<br>');
        return html;
      }

      function debounce(fn, ms) {
        let t = null;
        return (...args) => {
          clearTimeout(t);
          t = setTimeout(() => fn(...args), ms);
        };
      }

      function invoke(action, payload = {}) {
        if (!Bridge) return Promise.resolve({ ok: false });
        return Bridge.invoke(action, payload);
      }

      // -----------------------------------------------------------------------
      // 6. HUD CONTROLS, ORB DRAWER SYNC & PERSISTENCE
      // -----------------------------------------------------------------------
      const orbControlsDrawer = $('orbControlsDrawer');
      const settingsModal = $('settingsModal');
      const setupModal = $('setupModal');
      const localConfirmModal = $('localConfirmModal');
      const localFailureModal = $('localFailureModal');
      const remoteQrModal = $('remoteQrModal');
      const conversationDock = $('conversationDock');

      const ORB_DEFAULTS = {
        preset: 'thermal',
        noiseAmp: 1.0,
        forceStrength: 1.0,
        forceRadius: 0.48,
        glowIntensity: 1.0,
        autoRotate: true,
        forceDirection: 1.0,
        ambientGrid: true
      };

      const persistOrbPrefs = debounce(() => {
        invoke('save_orb_preferences', {
          preset: state.preset,
          noiseAmp: state.noiseAmp,
          forceStrength: state.forceStrength,
          forceRadius: state.forceRadius,
          glowIntensity: state.glowIntensity,
          autoRotate: state.autoRotate,
          forceDirection: state.forceDirection,
          ambientGrid: state.ambientGrid
        });
      }, 180);

      function applyOrbPreset(presetName, skipSave = false) {
        const key = PRESETS[presetName] ? presetName : 'thermal';
        state.preset = key;
        const colors = PRESETS[key];
        uniforms.uTopColor.value.copy(colors.topColor);
        uniforms.uMidColor.value.copy(colors.midColor);
        uniforms.uBotColor.value.copy(colors.botColor);
        uniforms.uTopHotColor.value.copy(colors.topHotColor);
        uniforms.uBotHotColor.value.copy(colors.botHotColor);

        document.querySelectorAll('#presetContainer [data-preset]').forEach((btn) => {
          const active = btn.dataset.preset === key;
          btn.classList.toggle('border-cyan-400/50', active);
          btn.classList.toggle('bg-cyan-500/15', active);
          btn.classList.toggle('border-white/10', !active);
          btn.classList.toggle('bg-white/[0.04]', !active);
        });
        if (!skipSave) persistOrbPrefs();
      }

      function applyOrbSettings(prefs, skipSave = false) {
        if (!prefs || typeof prefs !== 'object') return;
        if (prefs.preset) applyOrbPreset(prefs.preset, true);
        if (prefs.noiseAmp !== undefined) {
          state.noiseAmp = Number(prefs.noiseAmp);
          uniforms.uNoiseAmp.value = state.noiseAmp;
          $('sliderNoise').value = state.noiseAmp;
          $('valNoise').textContent = state.noiseAmp.toFixed(2);
        }
        if (prefs.forceStrength !== undefined) {
          state.forceStrength = Number(prefs.forceStrength);
          uniforms.uForceStrength.value = state.forceStrength;
          $('sliderForce').value = state.forceStrength;
          $('valForce').textContent = state.forceStrength.toFixed(2);
        }
        if (prefs.forceRadius !== undefined) {
          state.forceRadius = Number(prefs.forceRadius);
          uniforms.uForceRadius.value = state.forceRadius;
          $('sliderRadius').value = state.forceRadius;
          $('valRadius').textContent = state.forceRadius.toFixed(2);
        }
        if (prefs.glowIntensity !== undefined) {
          state.glowIntensity = Number(prefs.glowIntensity);
          uniforms.uGlowIntensity.value = state.glowIntensity;
          $('sliderGlow').value = state.glowIntensity;
          $('valGlow').textContent = state.glowIntensity.toFixed(2);
        }
        if (prefs.autoRotate !== undefined) {
          state.autoRotate = Boolean(prefs.autoRotate);
          const dot = $('autoRotateDot');
          const toggle = $('toggleAutoRotate');
          if (dot && toggle) {
            dot.style.transform = state.autoRotate ? 'translateX(14px)' : 'translateX(0px)';
            dot.classList.toggle('bg-cyan-400', state.autoRotate);
            dot.classList.toggle('bg-white/40', !state.autoRotate);
            toggle.classList.toggle('bg-cyan-500/30', state.autoRotate);
          }
        }
        if (prefs.forceDirection !== undefined) {
          state.forceDirection = Number(prefs.forceDirection) >= 0 ? 1.0 : -1.0;
          uniforms.uForceDirection.value = state.forceDirection;
          $('forceModeLabel').textContent = state.forceDirection > 0 ? 'Repel + Wave' : 'Attract + Dip';
        }
        if (prefs.ambientGrid !== undefined) {
          state.ambientGrid = Boolean(prefs.ambientGrid);
          $('toggleGridCheckbox').checked = state.ambientGrid;
          const dotGrid = document.querySelector('.dot-grid-overlay');
          if (dotGrid) dotGrid.style.opacity = state.ambientGrid ? '1' : '0';
          $('ambientGridOverlay')?.classList.toggle('grid-active', state.ambientGrid);
        }
        if (!skipSave) persistOrbPrefs();
      }

      // Bind Orb Drawer interactions
      $('btnOrbControls')?.addEventListener('click', () => {
        orbControlsDrawer.classList.toggle('panel-closed');
      });
      $('closeOrbControlsBtn')?.addEventListener('click', () => {
        orbControlsDrawer.classList.add('panel-closed');
      });
      $('resetOrbBtn')?.addEventListener('click', () => {
        applyOrbSettings(ORB_DEFAULTS, false);
        triggerPulse(new THREE.Vector3(0, 1, 0));
      });

      document.querySelectorAll('#presetContainer [data-preset]').forEach((btn) => {
        btn.addEventListener('click', () => applyOrbPreset(btn.dataset.preset, false));
      });

      $('sliderNoise')?.addEventListener('input', (e) => {
        applyOrbSettings({ noiseAmp: parseFloat(e.target.value) }, false);
      });
      $('sliderForce')?.addEventListener('input', (e) => {
        applyOrbSettings({ forceStrength: parseFloat(e.target.value) }, false);
      });
      $('sliderRadius')?.addEventListener('input', (e) => {
        applyOrbSettings({ forceRadius: parseFloat(e.target.value) }, false);
      });
      $('sliderGlow')?.addEventListener('input', (e) => {
        applyOrbSettings({ glowIntensity: parseFloat(e.target.value) }, false);
      });
      $('toggleAutoRotate')?.addEventListener('click', () => {
        applyOrbSettings({ autoRotate: !state.autoRotate }, false);
      });
      $('toggleForceMode')?.addEventListener('click', () => {
        applyOrbSettings({ forceDirection: state.forceDirection > 0 ? -1.0 : 1.0 }, false);
      });
      $('toggleGridCheckbox')?.addEventListener('change', (e) => {
        applyOrbSettings({ ambientGrid: e.target.checked }, false);
      });

      // Frameless Window Titlebar Drag, Resize & Controls
      $('windowDragArea')?.addEventListener('mousedown', (e) => {
        if (e.button === 0 && !e.target.closest('button')) {
          invoke('window_start_drag');
        }
      });
      $('windowDragArea')?.addEventListener('dblclick', (e) => {
        if (!e.target.closest('button')) invoke('window_toggle_max');
      });
      $('winMinBtn')?.addEventListener('click', () => invoke('window_minimize'));
      $('winMaxBtn')?.addEventListener('click', () => invoke('window_toggle_max'));
      $('winCloseBtn')?.addEventListener('click', () => invoke('window_close'));
      document.querySelectorAll('[data-resize]').forEach((grip) => {
        grip.addEventListener('mousedown', (e) => {
          if (e.button === 0) invoke('window_resize', { edges: grip.dataset.resize });
        });
      });

      // Conversation Dock Collapse / Restore (works across both Desktop & Mobile)
      function setChatOpen(open) {
        state.chatOpen = Boolean(open);
        conversationDock?.classList.toggle('dock-collapsed', !state.chatOpen);
        conversationDock?.classList.toggle('translate-x-[110%]', !state.chatOpen);
        conversationDock?.classList.toggle('lg:translate-x-0', state.chatOpen);

        const openBtn = $('btnMobileChat');
        if (openBtn) {
          openBtn.classList.toggle('lg:hidden', state.chatOpen);
        }

        const expandTargets = [
          [$('mainHeader'), 'lg:right-[424px]', 'lg:right-3.5'],
          [$('mainFooter'), 'lg:right-[424px]', 'lg:right-3.5'],
          [$('stageOverlays'), 'lg:right-[424px]', 'lg:right-3.5'],
          [$('orbBadgeWrap'), 'lg:right-[412px]', 'lg:right-0'],
          [orbControlsDrawer, 'lg:right-[424px]', 'lg:right-4'],
        ];
        expandTargets.forEach(([el, dockedCls, fullCls]) => {
          if (!el) return;
          el.classList.toggle(dockedCls, state.chatOpen);
          el.classList.toggle(fullCls, !state.chatOpen);
        });

        updateStageLayout();
      }
      $('btnMobileChat')?.addEventListener('click', () => setChatOpen(!state.chatOpen));
      $('closeMobileChatBtn')?.addEventListener('click', () => setChatOpen(false));

      // -----------------------------------------------------------------------
      // Orb Status, Wake State, Mic & Mute Sync
      // -----------------------------------------------------------------------
      function setOrbStatus(label, mode = 'ready') {
        const key = `${mode}|${label || 'READY'}`;
        if (key === state.lastStatusKey) return;
        state.lastStatusKey = key;

        const dot = $('orbStatusDot');
        const txt = $('orbStatusText');
        if (txt) txt.textContent = label || 'READY';
        if (!dot) return;

        dot.className = 'w-2 h-2 rounded-full';
        if (mode === 'listening') {
          dot.classList.add('bg-emerald-400', 'shadow-[0_0_10px_#34d399]');
        } else if (mode === 'speaking') {
          dot.classList.add('bg-orange-400', 'shadow-[0_0_12px_#fb923c]');
        } else if (mode === 'processing' || mode === 'thinking' || mode === 'busy') {
          dot.classList.add('bg-amber-400', 'shadow-[0_0_10px_#fbbf24]');
        } else if (mode === 'sleeping') {
          dot.classList.add('bg-violet-400', 'shadow-[0_0_10px_#a78bfa]');
        } else if (mode === 'muted' || mode === 'offline') {
          dot.classList.add('bg-rose-400', 'shadow-[0_0_10px_#fb7185]');
        } else {
          dot.classList.add('bg-cyan-400', 'shadow-[0_0_10px_#22d3ee]');
        }
      }

      function applyRuntimeState(payload) {
        const raw = String(payload?.state || payload || 'STANDBY').toUpperCase();
        state.orbState = raw;
        state.isListening = raw === 'LISTENING';
        state.isProcessing = raw === 'THINKING' || raw === 'BUSY';
        const modeMap = {
          LISTENING: 'listening',
          SPEAKING: 'speaking',
          THINKING: 'processing',
          BUSY: 'processing',
          SLEEPING: 'sleeping',
          OFFLINE: 'offline',
          STANDBY: 'ready'
        };
        const labelMap = {
          LISTENING: 'LISTENING · VOICE READY',
          SPEAKING: 'SPEAKING · SYNTHESIS ACTIVE',
          THINKING: 'THINKING · NEURAL PASS',
          BUSY: 'EXECUTING · TOOL PIPELINE',
          SLEEPING: 'SLEEPING · SAY HEY JARVIS',
          OFFLINE: 'OFFLINE · CHECK CONFIG',
          STANDBY: 'STANDBY · READY'
        };
        const mode = state.isMuted && raw === 'STANDBY' ? 'muted' : (modeMap[raw] || 'ready');
        const label = state.isMuted && raw === 'STANDBY' ? 'MICROPHONE MUTED' : (labelMap[raw] || raw);
        setOrbStatus(label, mode);
        updateMicVisuals();
        syncStopButton();
      }

      function updateMicVisuals() {
        const micKey = state.isMuted ? 'muted' : 'unmuted';
        if (micKey === state.lastMicKey) return;
        state.lastMicKey = micKey;

        const micLabel = $('micStatusLabel');
        const kbdLabel = $('kbdMuteLabel');
        const micBtn = $('micToggleBtn');
        const kbdBtn = $('kbdMuteBtn');
        const bars = Array.from(document.querySelectorAll('#micEqBars .eq-bar'));

        if (state.isMuted) {
          if (micLabel) micLabel.textContent = 'Microphone muted';
          if (kbdLabel) kbdLabel.textContent = 'Unmute';
          micBtn?.classList.add('border-rose-400/30', 'text-rose-200');
          kbdBtn?.classList.add('border-rose-400/35', 'text-rose-200');
          bars.forEach((b) => { b.style.transform = 'scaleY(0.28)'; b.style.opacity = '0.35'; });
        } else {
          if (micLabel) micLabel.textContent = 'Microphone enabled';
          if (kbdLabel) kbdLabel.textContent = 'Mute';
          micBtn?.classList.remove('border-rose-400/30', 'text-rose-200');
          kbdBtn?.classList.remove('border-rose-400/35', 'text-rose-200');
        }
      }

      function updateVoiceEnergy(payload) {
        const ttsLevel = Math.max(0, Math.min(0.55, Number(payload?.level || 0)));
        const micLevel = Math.max(0, Math.min(1, Number(payload?.mic_level ?? 0)));
        const isPlayback = Boolean(payload?.playback);

        // Strictly drive orb reactivity from agent TTS playback ONLY (never user mic input)
        if (isPlayback && ttsLevel > 0.01) {
          state.ttsVoiceEnergy = ttsLevel;
          state.hasPlaybackEnergy = true;
          state.lastTtsEnergyAt = performance.now();
        } else {
          state.ttsVoiceEnergy = 0.0;
          state.hasPlaybackEnergy = false;
        }

        // Mic button equalizer uses compositor transform scaleY (never triggers blurred-layer reflow)
        const bars = Array.from(document.querySelectorAll('#micEqBars .eq-bar'));
        if (bars.length && !state.isMuted) {
          const weights = [0.65, 1.0, 0.85, 0.55];
          bars.forEach((bar, i) => {
            const sy = Math.max(0.28, Math.min(1.15, 0.28 + micLevel * 0.85 * weights[i % weights.length]));
            bar.style.transform = `scaleY(${sy.toFixed(2)})`;
            bar.style.opacity = micLevel > 0.03 ? '1' : '0.55';
          });
        }
      }

      function syncStopButton() {
        const stopBtn = $('stopResponseBtn');
        const active = state.isProcessing || Boolean(state.streamingBubble) || state.orbState === 'SPEAKING';
        if (!stopBtn) return;
        stopBtn.classList.toggle('border-rose-400/50', active);
        stopBtn.classList.toggle('bg-rose-500/20', active);
        stopBtn.classList.toggle('text-rose-100', active);
      }

      function updateWakeStatusUI(wake) {
        if (!wake || typeof wake !== 'object') return;
        state.wakeState = wake;
        const btn = $('wakeStatusBtn');
        const dot = $('wakeStatusDot');
        const lbl = $('wakeStatusLabel');
        const setLbl = $('setWakeStateLabel');
        const setToggle = $('setWakeWordToggle');
        const installBtn = $('setWakeInstallBtn');

        if (btn) {
          btn.style.display = 'flex';
          if (!wake.installed) {
            dot.className = 'w-1.5 h-1.5 rounded-full bg-amber-400';
            lbl.textContent = 'INSTALL WAKE';
          } else if (!wake.enabled) {
            dot.className = 'w-1.5 h-1.5 rounded-full bg-white/40';
            lbl.textContent = 'WAKE OFF';
          } else if (wake.awake) {
            dot.className = 'w-1.5 h-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]';
            lbl.textContent = 'AWAKE';
          } else {
            dot.className = 'w-1.5 h-1.5 rounded-full bg-violet-400';
            lbl.textContent = 'SLEEPING';
          }
        }
        if (setLbl) {
          setLbl.textContent = !wake.installed
            ? 'OpenWakeWord not installed on this runtime'
            : wake.enabled
              ? (wake.awake ? 'Active · Awake and listening' : 'Active · Waiting for "Hey Jarvis"')
              : 'Installed · Currently disabled';
        }
        if (setToggle) {
          setToggle.disabled = !wake.installed;
          setToggle.checked = Boolean(wake.enabled);
        }
        if (installBtn) {
          installBtn.classList.toggle('hidden', Boolean(wake.installed));
        }
      }

      // Wire Mic, PTT, Stop & Fullscreen controls to Python Bridge
      $('micToggleBtn')?.addEventListener('click', () => invoke('toggle_mute'));
      $('kbdMuteBtn')?.addEventListener('click', () => invoke('toggle_mute'));
      [$('micToggleBtn'), $('kbdMuteBtn')].forEach((btn) => {
        btn?.addEventListener('keydown', (e) => { if (e.repeat) e.preventDefault(); });
      });
      $('kbdFullscreenBtn')?.addEventListener('click', () => invoke('toggle_fullscreen'));
      $('stopResponseBtn')?.addEventListener('click', () => {
        finalizeStreamingBubble();
        invoke('interrupt');
      });

      const pttBtn = $('kbdPttBtn');
      if (pttBtn) {
        pttBtn.addEventListener('mousedown', () => invoke('ptt_hold', { down: true }));
        pttBtn.addEventListener('mouseup', () => invoke('ptt_hold', { down: false }));
        pttBtn.addEventListener('mouseleave', () => invoke('ptt_hold', { down: false }));
      }

      $('wakeStatusBtn')?.addEventListener('click', () => {
        if (!state.wakeState.installed) {
          invoke('wake_install');
        } else if (state.wakeState.enabled) {
          invoke('wake_manual');
        } else {
          invoke('wake_toggle', { enabled: true });
        }
      });

      // -----------------------------------------------------------------------
      // Conversation Dock: Streaming Tokens, Messages & Quick Prompts
      // -----------------------------------------------------------------------
      const chatMessages = $('chatMessages');
      if ($('initTimestamp')) {
        $('initTimestamp').textContent = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      }

      function scrollChatBottom() {
        if (chatMessages) {
          chatMessages.scrollTop = chatMessages.scrollHeight;
        }
      }

      function getUserLabelAndInitial() {
        const name = String(state.userName || '').trim();
        if (!name || name.toLowerCase() === 'user') {
          return { label: 'YOU', initial: 'U' };
        }
        return { label: name.toUpperCase(), initial: name.charAt(0).toUpperCase() };
      }

      function appendMessage(role, text, attachmentName = null) {
        if (!chatMessages) return;
        const ts = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

        if (role === 'user') {
          state.lastCompletedAssistantBubble = null;
          const wrapper = document.createElement('div');
          wrapper.className = 'flex flex-col items-end gap-1';
          const chipHtml = attachmentName
            ? `<div class="mb-1 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-cyan-500/15 border border-cyan-400/25 text-[11px] font-mono-tech text-cyan-200"><span>📎</span><span>${escHtml(attachmentName)}</span></div>`
            : '';
          const { label, initial } = getUserLabelAndInitial();
          wrapper.innerHTML = `
            <div class="max-w-[88%] rounded-2xl rounded-tr-sm px-3.5 py-2.5 bg-gradient-to-br from-orange-500/25 via-rose-500/15 to-cyan-500/20 border border-white/15 text-[13px] leading-relaxed text-white">
              ${chipHtml}
              <div class="whitespace-pre-line">${formatMessageHtml(text)}</div>
            </div>
            <div class="flex items-center gap-1.5 pr-1">
              <span class="w-4 h-4 rounded-full bg-cyan-500/25 border border-cyan-400/40 font-mono-tech text-[9px] font-bold text-cyan-200 flex items-center justify-center">${escHtml(initial)}</span>
              <span class="font-mono-tech text-[10px] text-white/40">${escHtml(label)} · ${ts}</span>
            </div>
          `;
          chatMessages.appendChild(wrapper);
          scrollChatBottom();
          return;
        }

        if (role === 'system') {
          const wrapper = document.createElement('div');
          wrapper.className = 'flex justify-center my-0.5';
          const isWarn = /error|failed|denied|offline|blocked/i.test(text || '');
          const tone = isWarn
            ? 'bg-rose-500/10 border-rose-400/30 text-rose-200'
            : 'bg-white/[0.04] border-white/[0.08] text-white/60';
          wrapper.innerHTML = `
            <div class="px-3 py-1 rounded-full border ${tone} font-mono-tech text-[11px] text-center max-w-[92%] break-words">
              ${escHtml(text)}
            </div>
          `;
          chatMessages.appendChild(wrapper);
          scrollChatBottom();
          return;
        }

        // Assistant role: deduplicate identical back-to-back messages or merge same-turn continuation
        const cleanText = String(text || '').trim();
        if (!cleanText) return;
        const now = performance.now();
        if (cleanText === state.lastAssistantText && (now - state.lastAssistantAt) < 12000) {
          return;
        }
        if (state.lastCompletedAssistantBubble && document.body.contains(state.lastCompletedAssistantBubble.wrapper)) {
          const prev = state.lastCompletedAssistantBubble;
          const prevNorm = prev.rawText.replace(/\s+/g, ' ').trim();
          const curNorm = cleanText.replace(/\s+/g, ' ').trim();
          if (curNorm === prevNorm || prevNorm.endsWith(curNorm)) {
            return;
          }
          const combined = curNorm.startsWith(prevNorm) ? cleanText : `${prev.rawText}\n\n${cleanText}`;
          prev.rawText = combined;
          prev.content.innerHTML = formatMessageHtml(combined);
          prev.meta.textContent = `JARVIS · ${ts}`;
          state.lastAssistantText = combined;
          state.lastAssistantAt = now;
          scrollChatBottom();
          return;
        }

        const wrapper = document.createElement('div');
        wrapper.className = 'flex flex-col items-start gap-1';
        const body = document.createElement('div');
        body.className = 'max-w-[90%] rounded-2xl rounded-tl-sm px-3.5 py-2.5 bg-white/[0.05] border border-white/[0.09] text-[13px] leading-relaxed text-white/90 whitespace-pre-line';
        const content = document.createElement('span');
        content.innerHTML = formatMessageHtml(cleanText);
        body.appendChild(content);
        const meta = document.createElement('span');
        meta.className = 'font-mono-tech text-[10px] text-white/35 pl-1';
        meta.textContent = `JARVIS · ${ts}`;
        wrapper.appendChild(body);
        wrapper.appendChild(meta);
        chatMessages.appendChild(wrapper);
        state.lastCompletedAssistantBubble = { wrapper, body, content, meta, rawText: cleanText };
        state.lastAssistantText = cleanText;
        state.lastAssistantAt = now;
        scrollChatBottom();
      }

      function ensureStreamingBubble() {
        if (state.streamingBubble && document.body.contains(state.streamingBubble.wrapper)) {
          return state.streamingBubble;
        }
        // If continuing the same unresolved turn after a tool call, reuse active turn card cleanly
        if (state.lastCompletedAssistantBubble && document.body.contains(state.lastCompletedAssistantBubble.wrapper)) {
          const prev = state.lastCompletedAssistantBubble;
          const caret = document.createElement('span');
          caret.className = 'stream-caret';
          prev.body.classList.remove('border-white/[0.09]');
          prev.body.classList.add('border-cyan-400/25');
          prev.body.appendChild(caret);
          prev.meta.textContent = 'JARVIS · STREAMING';
          prev.meta.className = 'font-mono-tech text-[10px] text-cyan-300/70 pl-1';
          state.streamingBubble = { ...prev, caret };
          state.streamingRaw = prev.rawText ? `${prev.rawText}\n\n` : '';
          state.lastCompletedAssistantBubble = null;
          syncStopButton();
          scrollChatBottom();
          return state.streamingBubble;
        }
        const wrapper = document.createElement('div');
        wrapper.className = 'flex flex-col items-start gap-1';
        const body = document.createElement('div');
        body.className = 'max-w-[90%] rounded-2xl rounded-tl-sm px-3.5 py-2.5 bg-white/[0.055] border border-cyan-400/25 text-[13px] leading-relaxed text-white/95 whitespace-pre-line';
        const content = document.createElement('span');
        const caret = document.createElement('span');
        caret.className = 'stream-caret';
        body.appendChild(content);
        body.appendChild(caret);
        const meta = document.createElement('span');
        meta.className = 'font-mono-tech text-[10px] text-cyan-300/70 pl-1';
        meta.textContent = 'JARVIS · STREAMING';
        wrapper.appendChild(body);
        wrapper.appendChild(meta);
        chatMessages.appendChild(wrapper);
        state.streamingBubble = { wrapper, body, content, caret, meta };
        state.streamingRaw = '';
        syncStopButton();
        scrollChatBottom();
        return state.streamingBubble;
      }

      function handleStreamToken(payload) {
        const delta = String(payload?.delta ?? payload?.token ?? '');
        if (!delta) return;
        const b = ensureStreamingBubble();
        state.streamingRaw += delta;
        b.content.innerHTML = formatMessageHtml(state.streamingRaw);
        scrollChatBottom();
      }

      function finalizeStreamingBubble(finalText = null) {
        if (!state.streamingBubble) {
          if (finalText) appendMessage('jarvis', finalText);
          syncStopButton();
          return;
        }
        const b = state.streamingBubble;
        const rawFallback = state.streamingRaw;
        const cleanFinal = (finalText !== null && finalText !== undefined && String(finalText).trim())
          ? String(finalText).trim()
          : rawFallback.trim();
        // Preserve merged prior turn paragraphs if streamingRaw was a multi-phase tool continuation
        const prefix = rawFallback.includes('\n\n') ? rawFallback.split('\n\n')[0].trim() : '';
        const textToRender = (prefix && cleanFinal && !cleanFinal.includes(prefix) && cleanFinal !== rawFallback.trim())
          ? `${prefix}\n\n${cleanFinal}`
          : (cleanFinal || '...');

        b.caret.remove();
        b.body.classList.remove('border-cyan-400/25');
        b.body.classList.add('border-white/[0.09]');
        b.content.innerHTML = formatMessageHtml(textToRender);
        const ts = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
        b.meta.textContent = `JARVIS · ${ts}`;
        b.meta.className = 'font-mono-tech text-[10px] text-white/35 pl-1';

        state.lastCompletedAssistantBubble = {
          wrapper: b.wrapper,
          body: b.body,
          content: b.content,
          meta: b.meta,
          rawText: textToRender
        };
        state.lastAssistantText = textToRender;
        state.lastAssistantAt = performance.now();
        state.streamingBubble = null;
        state.streamingRaw = '';
        state.isProcessing = false;
        syncStopButton();
        scrollChatBottom();
      }

      function handleBackendLog(payload) {
        const text = String(payload?.text ?? payload ?? '').trim();
        if (!text) return;

        if (text.startsWith('You:') || text.startsWith('USER:')) {
          const clean = text.replace(/^(You:|USER:)\s*/, '').trim();
          const recentSame = (performance.now() - state.lastOptimisticAt) < 2500 && clean === state.lastOptimisticUserText;
          if (!recentSame) {
            appendMessage('user', clean);
          } else {
            state.lastCompletedAssistantBubble = null;
          }
          state.lastOptimisticUserText = '';
          return;
        }
        if (text.startsWith('JARVIS:')) {
          const clean = text.replace(/^JARVIS:\s*/, '').trim();
          if (state.streamingBubble) {
            finalizeStreamingBubble(clean);
          } else {
            appendMessage('jarvis', clean);
          }
          return;
        }
        if (text.startsWith('[TOOL]') || text.startsWith('EXEC:')) {
          const badge = $('activeToolBadge');
          const toolTxt = $('activeToolText');
          const clean = text.replace(/^(\[TOOL\]|EXEC:)\s*/, '').trim();
          if (badge && toolTxt) {
            toolTxt.textContent = clean.slice(0, 48);
            badge.classList.remove('hidden');
            badge.classList.add('flex');
            clearTimeout(window.__toolBadgeTimer);
            window.__toolBadgeTimer = setTimeout(() => {
              badge.classList.add('hidden');
              badge.classList.remove('flex');
            }, 3500);
          }
          appendMessage('system', clean);
          return;
        }
        const cleanSys = text.startsWith('SYS:') ? text.replace(/^SYS:\s*/, '').trim() : text;
        appendMessage('system', cleanSys);
      }

      $('clearChatBtn')?.addEventListener('click', () => {
        if (!chatMessages) return;
        chatMessages.innerHTML = '';
        state.streamingBubble = null;
        state.streamingRaw = '';
        appendMessage('system', 'Transcript cleared.');
      });

      function submitCommand(rawText) {
        const clean = String(rawText || '').trim();
        const file = state.attachedFile;
        if (!clean && !file) return;

        const displayText = clean || `Please examine attached file: ${file.name}`;
        state.lastOptimisticUserText = displayText;
        state.lastOptimisticAt = performance.now();
        appendMessage('user', displayText, file ? file.name : null);

        state.isProcessing = true;
        syncStopButton();
        triggerPulse(new THREE.Vector3(0, 0.25, 0.96).normalize());

        invoke('submit_command', {
          text: displayText,
          filePath: file?.path || null
        });

        const input = $('commandInput');
        if (input) input.value = '';
        clearAttachedFileUI(false);
      }

      $('commandForm')?.addEventListener('submit', (e) => {
        e.preventDefault();
        submitCommand($('commandInput')?.value);
      });

      document.querySelectorAll('[data-quick-prompt], [data-prompt]').forEach((btn) => {
        btn.addEventListener('click', () => {
          const p = btn.dataset.quickPrompt || btn.dataset.prompt;
          if (p) submitCommand(p);
        });
      });

      // -----------------------------------------------------------------------
      // File Attachment & Drag-and-Drop Pipeline
      // -----------------------------------------------------------------------
      function formatBytes(bytes) {
        const b = Number(bytes || 0);
        if (!b) return 'staged';
        if (b < 1024) return `${b} B`;
        if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
        return `${(b / (1024 * 1024)).toFixed(1)} MB`;
      }

      function showAttachedFileUI(name, sizeBytes = 0, path = null) {
        state.attachedFile = { name, sizeBytes, path };
        $('fileNameText').textContent = name;
        $('fileSizeText').textContent = `(${formatBytes(sizeBytes)})`;
        $('filePreviewChip').classList.remove('hidden');
        $('filePreviewChip').classList.add('flex');
      }

      function clearAttachedFileUI(notifyPython = true) {
        state.attachedFile = null;
        $('filePreviewChip').classList.add('hidden');
        $('filePreviewChip').classList.remove('flex');
        if ($('fileInput')) $('fileInput').value = '';
        if (notifyPython) invoke('clear_file');
      }

      async function ingestBrowserFile(file) {
        if (!file) return;
        showAttachedFileUI(file.name, file.size, file.path || null);
        if (file.path) {
          invoke('attach_file_path', { path: file.path });
          return;
        }
        // Fallback when browser strips local path: serialize up to 16 MB for Python staging
        if (file.size <= 16 * 1024 * 1024) {
          const reader = new FileReader();
          reader.onload = () => {
            invoke('ingest_dropped_file', {
              name: file.name,
              dataUrl: String(reader.result || ''),
              size: file.size
            });
          };
          reader.readAsDataURL(file);
        } else {
          appendMessage('system', 'Dropped file exceeds 16 MB browser buffer — click Attach to select via OS picker.');
        }
      }

      const dropZone = $('dropZone');
      const fileInput = $('fileInput');
      dropZone?.addEventListener('click', (e) => {
        if (Bridge && Bridge.mode === 'qwebchannel') {
          e.preventDefault();
          invoke('browse_file');
        }
      });
      fileInput?.addEventListener('change', (e) => {
        if (e.target.files?.[0]) ingestBrowserFile(e.target.files[0]);
      });
      ['dragenter', 'dragover'].forEach((evt) => {
        dropZone?.addEventListener(evt, (e) => {
          e.preventDefault();
          e.stopPropagation();
          dropZone.classList.add('border-cyan-400/70', 'bg-cyan-500/10');
        });
      });
      ['dragleave', 'drop'].forEach((evt) => {
        dropZone?.addEventListener(evt, (e) => {
          e.preventDefault();
          e.stopPropagation();
          dropZone.classList.remove('border-cyan-400/70', 'bg-cyan-500/10');
        });
      });
      dropZone?.addEventListener('drop', (e) => {
        const f = e.dataTransfer?.files?.[0];
        if (f && Bridge.mode !== 'qwebchannel') {
          ingestBrowserFile(f);
        }
      });
      $('removeFileBtn')?.addEventListener('click', () => clearAttachedFileUI(true));

      // -----------------------------------------------------------------------
      // Real Hardware Telemetry Handler
      // -----------------------------------------------------------------------
      function updateTelemetry(m) {
        if (!m || typeof m !== 'object') return;
        const clamp = (v) => Math.max(0, Math.min(100, Number(v || 0)));

        const cpu = clamp(m.cpu);
        $('telCpuVal').textContent = `${Math.round(cpu)}%`;
        $('telCpuBar').style.width = `${cpu}%`;

        const mem = clamp(m.mem_pct ?? m.mem);
        $('telMemVal').textContent = `${Math.round(mem)}%`;
        $('telMemBar').style.width = `${mem}%`;
        if (m.mem_used_gb !== undefined) {
          $('telMemVal').title = `${Number(m.mem_used_gb).toFixed(1)} / ${Number(m.mem_total_gb || 0).toFixed(1)} GB`;
        }

        const gpu = m.gpu !== null && m.gpu !== undefined ? clamp(m.gpu) : null;
        $('telGpuVal').textContent = gpu !== null ? `${Math.round(gpu)}%` : 'N/A';
        $('telGpuBar').style.width = `${gpu !== null ? gpu : 0}%`;

        const netMbps = Number(m.net_mbps ?? m.net ?? 0);
        const netLabel = netMbps >= 1 ? `${netMbps.toFixed(1)} MB/s` : `${Math.round(netMbps * 1024)} KB/s`;
        $('telNetVal').textContent = netLabel;
        $('telNetBar').style.width = `${clamp(Math.min(100, (netMbps / 25) * 100))}%`;

        const temp = m.temp !== null && m.temp !== undefined ? Number(m.temp) : null;
        $('telTempVal').textContent = temp !== null ? `${Math.round(temp)}°C` : 'N/A';
        $('telTempBar').style.width = `${temp !== null ? clamp((temp / 100) * 100) : 0}%`;
      }

      // -----------------------------------------------------------------------
      // Stage Overlays: Security Confirm, Camera, Video, Review/Content, Quiz, Clipboard
      // -----------------------------------------------------------------------
      $('confirmAllowBtn')?.addEventListener('click', () => {
        $('securityConfirmBanner').classList.add('hidden');
        invoke('resolve_confirm', { approved: true });
      });
      $('confirmDenyBtn')?.addEventListener('click', () => {
        $('securityConfirmBanner').classList.add('hidden');
        invoke('resolve_confirm', { approved: false });
      });

      $('closeCameraBtn')?.addEventListener('click', () => {
        $('cameraStageCard').classList.add('hidden');
        invoke('close_camera');
      });

      function reportVideoSurfaceBounds() {
        if (!state.videoActive) return;
        const surf = $('videoStageSurface');
        if (!surf) return;
        const rect = surf.getBoundingClientRect();
        if (rect.width > 10 && rect.height > 10) {
          invoke('video_bounds', {
            x: Math.round(rect.left),
            y: Math.round(rect.top),
            w: Math.round(rect.width),
            h: Math.round(rect.height)
          });
        }
      }
      window.addEventListener('resize', reportVideoSurfaceBounds);
      $('videoMuteBtn')?.addEventListener('click', () => invoke('toggle_video_mute'));
      $('videoStopBtn')?.addEventListener('click', () => invoke('stop_video'));

      function setClipboardBarVisible(visible) {
        const bar = $('clipboardBar');
        const badge = $('orbBadgeWrap');
        if (bar) bar.classList.toggle('hidden', !visible);
        if (badge) {
          badge.classList.toggle('bottom-24', !visible);
          badge.classList.toggle('sm:bottom-24', !visible);
          badge.classList.toggle('bottom-[124px]', visible);
          badge.classList.toggle('sm:bottom-[124px]', visible);
        }
      }

      $('clipboardAskBtn')?.addEventListener('click', () => {
        const preview = $('clipboardBar').dataset.rawText || $('clipboardPreviewText').textContent || '';
        setClipboardBarVisible(false);
        if (preview) {
          submitCommand(`Examine and help me with this clipboard content:\n\n${preview}`);
        }
      });
      $('clipboardDismissBtn')?.addEventListener('click', () => {
        setClipboardBarVisible(false);
      });

      $('contentCloseBtn')?.addEventListener('click', () => {
        $('contentStageDrawer').classList.add('hidden');
      });
      $('contentCopyBtn')?.addEventListener('click', () => {
        const txt = $('contentBody')?.innerText || '';
        invoke('copy_text', { text: txt });
        $('contentCopyBtn').textContent = 'Copied!';
        setTimeout(() => { $('contentCopyBtn').textContent = 'Copy'; }, 1400);
      });

      function renderContentOverlay(payload) {
        const kind = payload?.kind || 'content';
        $('contentKindBadge').textContent = kind === 'review' ? 'REVIEW' : 'BRIEF';
        $('contentTitle').textContent = payload?.title || 'Document Brief';
        const body = $('contentBody');
        body.innerHTML = '';

        if (kind === 'review') {
          if (payload.summary) {
            body.innerHTML += `<div class="p-3.5 rounded-2xl bg-white/[0.04] border border-white/10 text-white/90">${formatMessageHtml(payload.summary)}</div>`;
          }
          const findings = Array.isArray(payload.findings) ? payload.findings : [];
          findings.forEach((f) => {
            const sev = String(f?.severity || 'note').toLowerCase();
            const cls = sev === 'serious' ? 'review-serious' : sev === 'caution' ? 'review-caution' : 'review-note';
            const heading = f?.heading || f?.issue || '';
            const detail = f?.detail || f?.why || '';
            const quote = f?.quote || f?.where || '';
            body.innerHTML += `
              <div class="p-3.5 rounded-2xl border ${cls} space-y-1.5">
                <div class="flex items-center justify-between gap-2">
                  <span class="font-mono-tech text-[10px] uppercase tracking-wider font-semibold text-white/90">${escHtml(sev)}</span>
                  ${quote ? `<span class="font-mono-tech text-[10px] text-white/55 truncate max-w-[70%]">${escHtml(quote)}</span>` : ''}
                </div>
                <div class="text-xs font-medium text-white">${formatMessageHtml(heading)}</div>
                ${detail ? `<div class="text-xs text-white/75">${formatMessageHtml(detail)}</div>` : ''}
                ${f?.suggestion ? `<div class="text-xs text-cyan-200/90 pt-0.5">Suggestion: ${formatMessageHtml(f.suggestion)}</div>` : ''}
              </div>
            `;
          });
          const unclear = Array.isArray(payload.unclear) ? payload.unclear : [];
          if (unclear.length) {
            body.innerHTML += `
              <div class="p-3.5 rounded-2xl bg-white/[0.03] border border-white/10 space-y-1">
                <div class="font-mono-tech text-[10px] uppercase tracking-wider text-white/55">Unclear / Verify</div>
                <ul class="list-disc pl-4 text-xs text-white/75 space-y-1">${unclear.map((u) => `<li>${escHtml(u)}</li>`).join('')}</ul>
              </div>
            `;
          }
        } else {
          body.innerHTML = `<div class="whitespace-pre-wrap">${formatMessageHtml(payload?.text || '')}</div>`;
        }
        $('contentStageDrawer').classList.remove('hidden');
      }

      // Interactive Quiz UI
      function renderQuizStep() {
        const qz = state.quiz;
        const card = $('quizStageCard');
        if (!qz.questions || !qz.questions.length) {
          card.classList.add('hidden');
          return;
        }
        $('quizTopicTitle').textContent = qz.topic || 'Interactive Quiz';
        const cur = qz.questions[qz.index];
        $('quizProgressText').textContent = `${qz.index + 1} / ${qz.questions.length}`;
        $('quizQuestionText').textContent = cur.question || '';
        $('quizFeedbackBox').classList.add('hidden');
        $('quizNextBtn').classList.add('hidden');
        qz.awaitingNext = false;

        const optsBox = $('quizOptionsList');
        optsBox.innerHTML = '';
        const opts = Array.isArray(cur.options) ? cur.options : [];
        if (opts.length) {
          opts.forEach((optText, i) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'w-full text-left px-3.5 py-2.5 rounded-xl bg-white/[0.05] hover:bg-cyan-500/15 border border-white/10 hover:border-cyan-400/40 text-xs text-white/90 transition cursor-pointer';
            btn.textContent = optText;
            btn.addEventListener('click', () => handleQuizAnswer(String(optText), i));
            optsBox.appendChild(btn);
          });
        } else {
          const row = document.createElement('div');
          row.className = 'flex items-center gap-2';
          const inp = document.createElement('input');
          inp.type = 'text';
          inp.placeholder = 'Type your answer...';
          inp.className = 'flex-1 px-3 py-2 rounded-xl bg-black/50 border border-white/15 text-xs text-white outline-none';
          const sub = document.createElement('button');
          sub.type = 'button';
          sub.textContent = 'Submit';
          sub.className = 'px-3.5 py-2 rounded-xl bg-cyan-500/25 border border-cyan-400/40 text-xs text-cyan-100 cursor-pointer';
          const sendText = () => handleQuizAnswer(inp.value.trim(), -1);
          sub.addEventListener('click', sendText);
          inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') sendText(); });
          row.appendChild(inp);
          row.appendChild(sub);
          optsBox.appendChild(row);
        }
        card.classList.remove('hidden');
      }

      async function handleQuizAnswer(givenText, choiceIdx) {
        const qz = state.quiz;
        if (qz.awaitingNext) return;
        qz.awaitingNext = true;
        qz.answers[qz.index] = givenText;

        const cur = qz.questions[qz.index];
        const res = await invoke('submit_quiz_answer', { index: qz.index, given: givenText });
        const verdict = res?.verdict;

        document.querySelectorAll('#quizOptionsList button, #quizOptionsList input').forEach((el) => {
          el.disabled = true;
        });
        if (choiceIdx >= 0) {
          const btns = document.querySelectorAll('#quizOptionsList button');
          if (btns[choiceIdx]) {
            if (verdict === true) btns[choiceIdx].classList.add('bg-emerald-500/20', 'border-emerald-400/50', 'text-emerald-100');
            else if (verdict === false) btns[choiceIdx].classList.add('bg-rose-500/20', 'border-rose-400/50', 'text-rose-100');
            else btns[choiceIdx].classList.add('bg-cyan-500/20', 'border-cyan-400/45', 'text-cyan-100');
          }
        }

        const fb = $('quizFeedbackBox');
        const note = res?.note || cur.note || cur.explanation || '';
        if (verdict === true) {
          fb.className = 'rounded-xl p-3 text-xs border bg-emerald-500/15 border-emerald-400/35 text-emerald-100';
          fb.textContent = `✓ Correct${note ? ' — ' + note : ''}`;
        } else if (verdict === false) {
          fb.className = 'rounded-xl p-3 text-xs border bg-rose-500/15 border-rose-400/35 text-rose-100';
          fb.textContent = `✕ Expected: ${res?.answer ?? cur.answer ?? ''}${note ? ' — ' + note : ''}`;
        } else {
          fb.className = 'rounded-xl p-3 text-xs border bg-cyan-500/15 border-cyan-400/35 text-cyan-100';
          fb.textContent = `… Noted${note ? ' — ' + note : ''}`;
        }
        fb.classList.remove('hidden');

        const nextBtn = $('quizNextBtn');
        nextBtn.textContent = qz.index + 1 >= qz.questions.length ? 'Finish Quiz' : 'Next Question';
        nextBtn.classList.remove('hidden');
      }

      $('quizNextBtn')?.addEventListener('click', async () => {
        const qz = state.quiz;
        if (qz.index + 1 < qz.questions.length) {
          qz.index += 1;
          renderQuizStep();
          return;
        }
        const res = await invoke('finish_quiz', {});
        const fb = $('quizFeedbackBox');
        fb.className = 'rounded-xl p-3 text-xs border bg-cyan-500/15 border-cyan-400/35 text-cyan-100';
        fb.textContent = res?.summary || 'Quiz submitted.';
        fb.classList.remove('hidden');
        $('quizNextBtn').classList.add('hidden');
        setTimeout(() => $('quizStageCard').classList.add('hidden'), 1800);
      });

      $('quizCloseBtn')?.addEventListener('click', () => {
        $('quizStageCard').classList.add('hidden');
        invoke('hide_quiz_ui', {});
      });

      // -----------------------------------------------------------------------
      // Settings Console (6 Tabs) + Modals (Setup, Local, Remote QR)
      // -----------------------------------------------------------------------
      function switchSettingsTab(tabName) {
        document.querySelectorAll('.settings-tab-btn').forEach((btn) => {
          const active = btn.dataset.settingsTab === tabName;
          btn.classList.toggle('bg-cyan-500/20', active);
          btn.classList.toggle('text-cyan-200', active);
          btn.classList.toggle('border-cyan-400/35', active);
          btn.classList.toggle('text-white/60', !active);
          btn.classList.toggle('border-transparent', !active);
        });
        document.querySelectorAll('.settings-panel').forEach((panel) => {
          panel.classList.toggle('hidden', panel.id !== `tabPanel-${tabName}`);
        });
      }

      document.querySelectorAll('.settings-tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => switchSettingsTab(btn.dataset.settingsTab));
      });

      function setEngineChoiceUI(choice) {
        state.selectedEngineChoice = choice || 'gemini_live';
        document.querySelectorAll('.engine-choice-btn').forEach((btn) => {
          const active = btn.dataset.engineChoice === state.selectedEngineChoice;
          btn.classList.toggle('border-cyan-400/40', active);
          btn.classList.toggle('bg-cyan-500/15', active);
          btn.classList.toggle('border-white/10', !active);
          btn.classList.toggle('bg-white/[0.03]', !active);
        });
      }

      document.querySelectorAll('.engine-choice-btn').forEach((btn) => {
        btn.addEventListener('click', () => setEngineChoiceUI(btn.dataset.engineChoice));
      });

      function renderProvidersList(snap) {
        const box = $('providersListContainer');
        if (!box) return;
        const providers = snap?.providers || [];
        if (!providers.length) {
          box.innerHTML = '<div class="text-xs text-white/45">No modular providers registered.</div>';
          return;
        }
        box.innerHTML = '';
        providers.forEach((p) => {
          const card = document.createElement('div');
          card.className = 'p-4 rounded-2xl bg-white/[0.03] border border-white/[0.08] space-y-2.5';
          const badge = p.active
            ? '<span class="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-mono-tech text-[10px]">ACTIVE</span>'
            : '<span class="px-2 py-0.5 rounded-full bg-white/10 text-white/55 font-mono-tech text-[10px]">STANDBY</span>';
          const fieldsHtml = (p.fields || []).map((f) => {
            const val = p.config?.[f.key] ?? f.default ?? '';
            const typ = f.secret ? 'password' : 'text';
            return `
              <div>
                <label class="block text-[11px] text-white/65 mb-1">${escHtml(f.label || f.key)}</label>
                <input type="${typ}" data-provider-field="${escHtml(p.id)}:${escHtml(f.key)}" value="${escHtml(val)}"
                  class="w-full px-3 py-1.5 rounded-xl bg-black/45 border border-white/10 text-xs font-mono-tech text-white outline-none" />
              </div>
            `;
          }).join('');
          card.innerHTML = `
            <div class="flex items-center justify-between gap-2">
              <div>
                <div class="flex items-center gap-2">
                  <span class="font-medium text-xs text-white">${escHtml(p.name || p.id)}</span>
                  <span class="font-mono-tech text-[10px] text-cyan-300 uppercase">${escHtml(p.role || '')}</span>
                  ${badge}
                </div>
                <div class="text-[11px] text-white/50">${escHtml(p.description || '')}</div>
              </div>
              <input type="checkbox" data-provider-enable="${escHtml(p.id)}" data-provider-role="${escHtml(p.role || '')}" ${p.active ? 'checked' : ''} class="accent-cyan-400 w-4 h-4 cursor-pointer" />
            </div>
            ${p.missing?.length ? `<div class="text-[11px] text-amber-300">Missing config: ${escHtml(p.missing.join(', '))}</div>` : ''}
            <div class="grid grid-cols-1 md:grid-cols-2 gap-2.5">${fieldsHtml}</div>
          `;
          box.appendChild(card);
        });
      }

      function renderMemoryList(entries) {
        const box = $('memoryEntriesContainer');
        if (!box) return;
        const filter = ($('memorySearchInput')?.value || '').trim().toLowerCase();
        const filtered = (entries || []).filter((e) => {
          if (!filter) return true;
          return `${e.category} ${e.key} ${e.value}`.toLowerCase().includes(filter);
        });
        if (!filtered.length) {
          box.innerHTML = '<div class="text-xs text-white/45 py-4 text-center">No matching memory entries stored.</div>';
          return;
        }
        box.innerHTML = '';
        filtered.forEach((entry) => {
          const row = document.createElement('div');
          row.className = 'p-3 rounded-xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-between gap-3';
          row.innerHTML = `
            <div class="min-w-0">
              <div class="flex items-center gap-2">
                <span class="font-mono-tech text-[10px] uppercase px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300">${escHtml(entry.category)}</span>
                <span class="font-medium text-xs text-white truncate">${escHtml(entry.key)}</span>
              </div>
              <div class="text-xs text-white/65 mt-0.5 break-words">${escHtml(entry.value)}</div>
            </div>
            <button type="button" class="px-2.5 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/30 border border-rose-400/25 text-[11px] text-rose-200 cursor-pointer shrink-0">Forget</button>
          `;
          row.querySelector('button').addEventListener('click', async () => {
            const res = await invoke('forget_memory', { category: entry.category, key: entry.key });
            if (res?.entries) renderMemoryList(res.entries);
          });
          box.appendChild(row);
        });
      }

      function renderPluginsAndSchemas(plugins, schemas) {
        const listBox = $('pluginsListContainer');
        if (listBox) {
          if (!plugins?.length) {
            listBox.innerHTML = '<div class="text-xs text-white/45">No custom plugins discovered in app/marklv/plugins.</div>';
          } else {
            listBox.innerHTML = '';
            plugins.forEach((pl) => {
              const row = document.createElement('div');
              row.className = 'p-3 rounded-xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-between gap-3';
              row.innerHTML = `
                <div class="min-w-0">
                  <div class="flex items-center gap-2">
                    <span class="font-medium text-xs text-white">${escHtml(pl.name)}</span>
                    ${pl.valid ? '' : `<span class="text-[10px] text-rose-300 font-mono-tech">${escHtml(pl.error || 'INVALID')}</span>`}
                  </div>
                  <div class="text-[11px] text-white/50 truncate">${escHtml(pl.description || pl.file || '')}</div>
                </div>
                <input type="checkbox" ${pl.enabled ? 'checked' : ''} ${pl.valid ? '' : 'disabled'} class="accent-cyan-400 w-4 h-4 cursor-pointer shrink-0" />
              `;
              const cb = row.querySelector('input');
              cb.addEventListener('change', () => {
                invoke('toggle_plugin', { name: pl.name, enabled: cb.checked });
              });
              listBox.appendChild(row);
            });
          }
        }

        const schemaBox = $('pluginSettingsContainer');
        if (schemaBox) {
          if (!schemas?.length) {
            schemaBox.innerHTML = '<div class="text-xs text-white/45">No enabled plugins expose custom settings forms.</div>';
          } else {
            schemaBox.innerHTML = '';
            schemas.forEach((sec) => {
              const card = document.createElement('div');
              card.className = 'p-4 rounded-2xl bg-white/[0.03] border border-white/[0.08] space-y-3';
              card.innerHTML = `<div class="font-medium text-xs text-white">${escHtml(sec.title || sec.namespace)}</div>`;
              const formGrid = document.createElement('div');
              formGrid.className = 'grid grid-cols-1 md:grid-cols-2 gap-2.5';
              (sec.fields || []).forEach((f) => {
                const key = f.key;
                const val = sec.values?.[key] ?? f.default ?? '';
                const wrap = document.createElement('div');
                const typ = f.type === 'secret' ? 'password' : f.type === 'number' ? 'number' : 'text';
                wrap.innerHTML = `
                  <label class="block text-[11px] text-white/65 mb-1">${escHtml(f.label || key)}</label>
                  <input type="${typ}" data-plugin-ns="${escHtml(sec.namespace)}" data-plugin-key="${escHtml(key)}" value="${escHtml(val)}"
                    class="w-full px-3 py-1.5 rounded-xl bg-black/45 border border-white/10 text-xs font-mono-tech text-white outline-none" />
                `;
                formGrid.appendChild(wrap);
              });
              card.appendChild(formGrid);
              const btnRow = document.createElement('div');
              btnRow.className = 'flex justify-end gap-2';
              const saveBtn = document.createElement('button');
              saveBtn.type = 'button';
              saveBtn.className = 'px-3 py-1 rounded-lg bg-cyan-500/20 border border-cyan-400/35 text-xs text-cyan-100 cursor-pointer';
              saveBtn.textContent = 'Save Section';
              saveBtn.addEventListener('click', () => {
                const data = {};
                card.querySelectorAll('[data-plugin-key]').forEach((inp) => {
                  data[inp.dataset.pluginKey] = inp.value;
                });
                invoke('save_plugin_config', { namespace: sec.namespace, values: data });
              });
              btnRow.appendChild(saveBtn);
              card.appendChild(btnRow);
              schemaBox.appendChild(card);
            });
          }
        }
      }

      function populateAudioSelects(audio) {
        if (!audio) return;
        const inSel = $('setInputDeviceSelect');
        const outSel = $('setOutputDeviceSelect');
        if (inSel) {
          inSel.innerHTML = '<option value="">System Default Microphone</option>';
          (audio.inputs || []).forEach((d) => {
            const opt = document.createElement('option');
            opt.value = String(d.index);
            opt.textContent = d.name;
            if (String(audio.selected_input) === String(d.index)) opt.selected = true;
            inSel.appendChild(opt);
          });
        }
        if (outSel) {
          outSel.innerHTML = '<option value="">System Default Speaker</option>';
          (audio.outputs || []).forEach((d) => {
            const opt = document.createElement('option');
            opt.value = String(d.index);
            opt.textContent = d.name;
            if (String(audio.selected_output) === String(d.index)) opt.selected = true;
            outSel.appendChild(opt);
          });
        }
        if (audio.output_volume !== undefined) {
          const pct = Math.round(Number(audio.output_volume) * 100);
          $('setOutputVolumeSlider').value = pct;
          $('setOutputVolumeVal').textContent = `${pct}%`;
        }
      }

      function populateSettingsModal(snap) {
        if (!snap || typeof snap !== 'object') return;
        state.settingsSnapshot = snap;

        if ($('setGeminiKeyInput')) $('setGeminiKeyInput').value = snap.gemini_api_key || '';
        $('setBriefToggle').checked = Boolean(snap.brief_enabled);
        $('setPttToggle').checked = Boolean(snap.push_to_talk);
        if ($('setAutostartToggle')) $('setAutostartToggle').checked = Boolean(snap.autostart);
        updateWakeStatusUI(snap.wake);
        applyOrbSettings(snap.orb, true);

        // Engine & Voice
        setEngineChoiceUI(snap.ai_engine || 'gemini_live');
        const vSel = $('setVoiceSelect');
        if (vSel && Array.isArray(snap.available_voices)) {
          vSel.innerHTML = '';
          snap.available_voices.forEach((v) => {
            const opt = document.createElement('option');
            opt.value = v;
            opt.textContent = v;
            if (v === snap.voice) opt.selected = true;
            vSel.appendChild(opt);
          });
        }
        $('setMediaResSelect').value = snap.media_resolution || 'medium';
        $('setThinkingToggle').checked = Boolean(snap.thinking_enabled);
        $('setProactiveAudioToggle').checked = Boolean(snap.proactive_audio);
        $('setOllamaModelInput').value = snap.llm_model || '';

        const tt = snap.turn_tuning || {};
        $('setSilenceMs').value = tt.silence_ms || 700;
        $('valSilenceMs').textContent = $('setSilenceMs').value;
        $('setPrefixPadMs').value = tt.prefix_padding_ms || 200;
        $('valPrefixPadMs').textContent = $('setPrefixPadMs').value;
        $('setEndSensitivity').value = tt.end_sensitivity || 'low';

        // Providers
        $('setProviderModeSelect').value = snap.provider_mode || 'gemini_live';
        $('setSidecarProviderInput').value = snap.sidecar_provider || '';
        $('setSidecarFirstToggle').checked = Boolean(snap.sidecar_first);
        renderProvidersList(snap);

        // Audio & Memory & Plugins & Telegram
        populateAudioSelects(snap.audio);
        renderMemoryList(snap.memory || []);
        renderPluginsAndSchemas(snap.plugins || [], snap.plugin_schemas || []);

        const tg = snap.telegram || {};
        $('tgEnabledToggle').checked = Boolean(tg.enabled);
        $('tgTokenInput').value = tg.bot_token || '';
        $('tgOwnerIdInput').value = tg.owner_user_id ? String(tg.owner_user_id) : '';
        $('tgStatusBadge').textContent = tg.status || 'DISABLED';

        // Update top HUD header engine readout
        const engineLabel = (snap.ai_engine === 'local_llm')
          ? `LOCAL · ${snap.llm_model || 'OLLAMA'}`
          : (snap.ai_engine === 'providers' ? 'MODULAR · PROVIDERS' : 'NEURAL LINK · GEMINI LIVE');
        if ($('headerModeText')) $('headerModeText').textContent = engineLabel;
      }

      // Open/close Settings Modal
      $('btnSettings')?.addEventListener('click', async () => {
        settingsModal.classList.remove('panel-closed');
        const snap = await invoke('get_full_settings');
        if (snap && !snap.standalone) populateSettingsModal(snap);
      });
      $('closeSettingsBtn')?.addEventListener('click', () => settingsModal.classList.add('panel-closed'));
      $('doneSettingsBtn')?.addEventListener('click', () => settingsModal.classList.add('panel-closed'));

      // Live sliders & button actions inside Settings
      $('setGeminiShowBtn')?.addEventListener('click', () => {
        const inp = $('setGeminiKeyInput');
        const hidden = inp.type === 'password';
        inp.type = hidden ? 'text' : 'password';
        $('setGeminiShowBtn').textContent = hidden ? 'Hide' : 'Show';
      });
      $('tgTokenEyeBtn')?.addEventListener('click', () => {
        const inp = $('tgTokenInput');
        const hidden = inp.type === 'password';
        inp.type = hidden ? 'text' : 'password';
        $('tgTokenEyeBtn').textContent = hidden ? 'Hide' : 'Show';
      });
      $('setSilenceMs')?.addEventListener('input', (e) => { $('valSilenceMs').textContent = e.target.value; });
      $('setPrefixPadMs')?.addEventListener('input', (e) => { $('valPrefixPadMs').textContent = e.target.value; });
      $('setOutputVolumeSlider')?.addEventListener('input', (e) => {
        $('setOutputVolumeVal').textContent = `${e.target.value}%`;
        invoke('set_output_volume', { volume: Number(e.target.value) / 100 });
      });

      $('testOllamaBtn')?.addEventListener('click', async () => {
        $('ollamaTestResult').textContent = 'Checking Ollama server...';
        const res = await invoke('test_ollama', { model: $('setOllamaModelInput').value.trim() });
        $('ollamaTestResult').textContent = res?.message || (res?.ok ? 'Connected' : 'Unavailable');
      });

      $('refreshAudioBtn')?.addEventListener('click', async () => {
        const res = await invoke('refresh_audio');
        if (res?.audio) populateAudioSelects(res.audio);
      });
      $('testMicBtn')?.addEventListener('click', async () => {
        const res = await invoke('test_mic', { device: $('setInputDeviceSelect').value });
        const pct = Math.min(100, Math.round((res?.level || 0) * 140));
        $('audioTestMeterBar').style.width = `${pct}%`;
      });
      $('testToneBtn')?.addEventListener('click', () => {
        invoke('test_tone', { device: $('setOutputDeviceSelect').value });
      });

      $('memorySearchInput')?.addEventListener('input', () => {
        renderMemoryList(state.settingsSnapshot?.memory || []);
      });
      $('refreshMemoryBtn')?.addEventListener('click', async () => {
        const res = await invoke('get_memory');
        if (res?.entries && state.settingsSnapshot) {
          state.settingsSnapshot.memory = res.entries;
          renderMemoryList(res.entries);
        }
      });

      $('saveTelegramBtn')?.addEventListener('click', async () => {
        const res = await invoke('save_telegram', {
          enabled: $('tgEnabledToggle').checked,
          bot_token: $('tgTokenInput').value.trim(),
          owner_user_id: $('tgOwnerIdInput').value.trim()
        });
        if (res?.status) $('tgStatusBadge').textContent = res.status;
        $('settingsStatusMsg').textContent = res?.message || 'Telegram settings saved.';
      });

      $('openRemoteFromSettingsBtn')?.addEventListener('click', () => {
        settingsModal.classList.add('panel-closed');
        invoke('open_remote');
      });

      $('createDesktopIconBtn')?.addEventListener('click', async () => {
        const btn = $('createDesktopIconBtn');
        const statusEl = $('desktopIconStatus');
        if (btn) btn.disabled = true;
        if (statusEl) statusEl.textContent = 'Creating Desktop launcher...';
        try {
          const res = await invoke('create_desktop_shortcut');
          const ok = Boolean(res?.ok);
          const msg = res?.message || (ok ? 'Desktop shortcut created.' : 'Failed to create shortcut.');
          if (statusEl) {
            statusEl.textContent = ok && res?.path ? `${msg} (${res.path})` : msg;
            statusEl.classList.toggle('text-emerald-300', ok);
            statusEl.classList.toggle('text-rose-300', !ok);
            statusEl.classList.remove('text-white/45');
          }
          if ($('settingsStatusMsg')) $('settingsStatusMsg').textContent = msg;
        } finally {
          if (btn) btn.disabled = false;
        }
      });

      $('saveSettingsBtn')?.addEventListener('click', async () => {
        const providerConfigs = {};
        const pipeline = {};
        document.querySelectorAll('[data-provider-field]').forEach((inp) => {
          const [pid, key] = inp.dataset.providerField.split(':');
          providerConfigs[pid] = providerConfigs[pid] || {};
          providerConfigs[pid][key] = inp.value;
        });
        document.querySelectorAll('[data-provider-enable]').forEach((cb) => {
          if (cb.checked) pipeline[cb.dataset.providerRole] = cb.dataset.providerEnable;
        });

        const payload = {
          gemini_api_key: $('setGeminiKeyInput').value.trim(),
          ambient_grid: $('toggleGridCheckbox').checked,
          brief_enabled: $('setBriefToggle').checked,
          wake_enabled: $('setWakeWordToggle').checked,
          push_to_talk: $('setPttToggle').checked,
          autostart: Boolean($('setAutostartToggle')?.checked),
          ai_engine: state.selectedEngineChoice,
          voice: $('setVoiceSelect').value,
          media_resolution: $('setMediaResSelect').value,
          thinking_enabled: $('setThinkingToggle').checked,
          proactive_audio: $('setProactiveAudioToggle').checked,
          llm_model: $('setOllamaModelInput').value.trim(),
          turn_tuning: {
            silence_ms: Number($('setSilenceMs').value),
            prefix_padding_ms: Number($('setPrefixPadMs').value),
            end_sensitivity: $('setEndSensitivity').value
          },
          provider_mode: $('setProviderModeSelect').value,
          sidecar_provider: $('setSidecarProviderInput').value.trim(),
          sidecar_first: $('setSidecarFirstToggle').checked,
          provider_configs: providerConfigs,
          pipeline,
          input_device: $('setInputDeviceSelect').value,
          output_device: $('setOutputDeviceSelect').value,
          output_volume: Number($('setOutputVolumeSlider').value) / 100
        };
        const res = await invoke('save_settings', payload);
        $('settingsStatusMsg').textContent = res?.message || 'Settings saved.';
        if (res?.snapshot) populateSettingsModal(res.snapshot);
      });

      // Remote QR & Phone Access
      $('remoteAccessBtn')?.addEventListener('click', () => invoke('open_remote'));
      $('remoteQrCloseBtn')?.addEventListener('click', () => remoteQrModal.classList.add('panel-closed'));
      $('remoteNewKeyBtn')?.addEventListener('click', () => invoke('open_remote', { regenerate: true }));
      $('remoteCopyKeyBtn')?.addEventListener('click', () => {
        invoke('copy_text', { text: $('remoteKeyText').textContent || '' });
        $('remoteCopyKeyBtn').textContent = 'Copied!';
        setTimeout(() => { $('remoteCopyKeyBtn').textContent = 'Copy Key'; }, 1400);
      });

      // First-Run Setup Modal
      $('setupSaveKeyBtn')?.addEventListener('click', async () => {
        const key = $('setupApiKeyInput').value.trim();
        if (!key) {
          $('setupStatusMsg').textContent = 'Please paste a valid Gemini API key.';
          $('setupStatusMsg').classList.remove('hidden');
          return;
        }
        const res = await invoke('setup_save_key', { api_key: key });
        if (res?.ok) {
          setupModal.classList.add('panel-closed');
        } else {
          $('setupStatusMsg').textContent = res?.error || 'Could not save key.';
          $('setupStatusMsg').classList.remove('hidden');
        }
      });
      $('setupUseLocalBtn')?.addEventListener('click', async () => {
        await invoke('setup_use_local');
        setupModal.classList.add('panel-closed');
      });

      // Local Mode Confirm / Failure Modals
      $('localConfirmCancelBtn')?.addEventListener('click', () => {
        localConfirmModal.classList.add('panel-closed');
        invoke('local_confirm_decision', { approved: false });
      });
      $('localConfirmProceedBtn')?.addEventListener('click', () => {
        localConfirmModal.classList.add('panel-closed');
        invoke('local_confirm_decision', { approved: true });
      });
      $('localFailureOnlineBtn')?.addEventListener('click', () => {
        localFailureModal.classList.add('panel-closed');
        invoke('local_failure_action', { action: 'stay_online' });
      });
      $('localFailureRetryBtn')?.addEventListener('click', () => {
        localFailureModal.classList.add('panel-closed');
        invoke('local_failure_action', { action: 'retry' });
      });

      // Escape closes active HUD modal/overlay first, or interrupts active speech/generation
      window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
          if (!$('securityConfirmBanner').classList.contains('hidden')) {
            $('securityConfirmBanner').classList.add('hidden');
            invoke('resolve_confirm', { approved: false });
            return;
          }
          if (!settingsModal.classList.contains('panel-closed')) {
            settingsModal.classList.add('panel-closed');
            return;
          }
          if (!orbControlsDrawer.classList.contains('panel-closed')) {
            orbControlsDrawer.classList.add('panel-closed');
            return;
          }
          if (!remoteQrModal.classList.contains('panel-closed')) {
            remoteQrModal.classList.add('panel-closed');
            return;
          }
          if (!$('contentStageDrawer').classList.contains('hidden')) {
            $('contentStageDrawer').classList.add('hidden');
            return;
          }
          finalizeStreamingBubble();
          invoke('interrupt');
        }
      });

      // -----------------------------------------------------------------------
      // Bridge Event Subscriptions (Python -> HUD)
      // -----------------------------------------------------------------------
      if (Bridge) {
        Bridge.on('init_state', (p) => {
          if (p.user_name) state.userName = String(p.user_name);
          if (p.orb) applyOrbSettings(p.orb, true);
          if (p.state) applyRuntimeState({ state: p.state });
          if (p.muted !== undefined) {
            state.isMuted = Boolean(p.muted);
            updateMicVisuals();
          }
          if (p.wake) updateWakeStatusUI(p.wake);
          if (p.header_mode && $('headerModeText')) $('headerModeText').textContent = p.header_mode;
          if (p.telemetry) updateTelemetry(p.telemetry);
          if ($('winMaxBtn')) $('winMaxBtn').textContent = p.maximized ? '❐' : '□';
        });
        Bridge.on('window_state', (p) => {
          if ($('winMaxBtn')) $('winMaxBtn').textContent = p?.maximized ? '❐' : '□';
          if ($('customTitlebar')) {
            const hideBar = Boolean(p?.fullscreen);
            $('customTitlebar').classList.toggle('hidden', hideBar);
            const topCls = hideBar ? 'top-3.5' : 'top-10';
            const prevTop = hideBar ? 'top-10' : 'top-3.5';
            [$('mainHeader'), $('conversationDock')].forEach((el) => {
              el?.classList.remove(prevTop);
              el?.classList.add(topCls);
            });
          }
        });
        Bridge.on('state_change', applyRuntimeState);
        Bridge.on('header_mode', (p) => {
          if (p?.text && $('headerModeText')) $('headerModeText').textContent = p.text;
        });
        Bridge.on('mute_state', (p) => {
          state.isMuted = Boolean(p?.muted);
          updateMicVisuals();
        });
        Bridge.on('wake_state', updateWakeStatusUI);
        Bridge.on('voice_energy', updateVoiceEnergy);
        Bridge.on('telemetry', updateTelemetry);
        Bridge.on('write_log', handleBackendLog);
        Bridge.on('stream_token', handleStreamToken);
        Bridge.on('stream_end', (p) => finalizeStreamingBubble(p?.text ?? null));
        Bridge.on('orb_preferences', (p) => applyOrbSettings(p, true));

        Bridge.on('file_attached', (p) => {
          if (p?.name) showAttachedFileUI(p.name, p.sizeBytes || 0, p.path || null);
        });
        Bridge.on('file_cleared', () => clearAttachedFileUI(false));

        Bridge.on('show_confirm', (p) => {
          $('confirmTitle').textContent = p?.title || 'Confirmation Required';
          $('confirmDetail').textContent = p?.detail || '';
          $('securityConfirmBanner').classList.remove('hidden');
        });
        Bridge.on('hide_confirm', () => {
          $('securityConfirmBanner').classList.add('hidden');
        });

        Bridge.on('clipboard_update', (p) => {
          const text = String(p?.text || '');
          if (!text) return;
          $('clipboardBar').dataset.rawText = text;
          $('clipboardPreviewText').textContent = text.replace(/\s+/g, ' ').slice(0, 140);
          setClipboardBarVisible(true);
        });
        Bridge.on('hide_clipboard', () => setClipboardBarVisible(false));

        Bridge.on('camera_frame', (p) => {
          if (p?.dataUrl) {
            $('cameraFeedImg').src = p.dataUrl;
            $('cameraStageCard').classList.remove('hidden');
          }
        });
        Bridge.on('camera_closed', () => $('cameraStageCard').classList.add('hidden'));

        Bridge.on('video_state', (p) => {
          state.videoActive = Boolean(p?.playing);
          state.videoMuted = Boolean(p?.muted ?? true);
          $('videoTitleText').textContent = p?.title || 'Playing Media';
          $('videoMuteBtn').textContent = state.videoMuted ? 'MUTED' : 'SOUND ON';
          $('videoStageCard').classList.toggle('hidden', !state.videoActive);
          if (state.videoActive) requestAnimationFrame(reportVideoSurfaceBounds);
        });

        Bridge.on('show_content', (p) => renderContentOverlay({ ...(p || {}), kind: 'content' }));
        Bridge.on('show_review', (p) => renderContentOverlay({ ...(p || {}), kind: 'review' }));
        Bridge.on('show_quiz', (p) => {
          state.quiz = {
            topic: p?.topic || 'Knowledge Check',
            questions: Array.isArray(p?.questions) ? p.questions : [],
            index: 0,
            answers: [],
            awaitingNext: false
          };
          renderQuizStep();
        });
        Bridge.on('hide_quiz', () => $('quizStageCard').classList.add('hidden'));

        Bridge.on('show_setup', (p) => {
          if (p?.os) $('setupOsLabel').textContent = `Running on ${p.os} · Enter Gemini API key or switch local.`;
          $('setupStatusMsg').classList.add('hidden');
          setupModal.classList.remove('panel-closed');
        });
        Bridge.on('hide_setup', () => setupModal.classList.add('panel-closed'));

        Bridge.on('show_local_confirm', (p) => {
          const toolsBox = $('localConfirmTools');
          toolsBox.innerHTML = '';
          (p?.tools || []).forEach((t) => {
            const chip = document.createElement('span');
            chip.className = 'font-mono-tech text-[10px] px-2 py-0.5 rounded-full bg-white/10 text-amber-200';
            chip.textContent = t;
            toolsBox.appendChild(chip);
          });
          localConfirmModal.classList.remove('panel-closed');
        });
        Bridge.on('show_local_failure', (p) => {
          $('localFailureTitle').textContent = p?.title || 'Local Mode Unavailable';
          $('localFailureDetail').textContent = p?.detail || '';
          localFailureModal.classList.remove('panel-closed');
        });

        Bridge.on('show_remote_qr', (p) => {
          if (p?.qrDataUrl) $('remoteQrImg').src = p.qrDataUrl;
          $('remoteUrlText').textContent = p?.url || '';
          $('remoteKeyText').textContent = p?.key || '';
          remoteQrModal.classList.remove('panel-closed');
        });
        Bridge.on('phone_connected', () => {
          state.phoneConnected = true;
          $('remoteAccessDot').className = 'w-1.5 h-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]';
          $('remotePhoneStatus').textContent = '✓ Mobile device authenticated and paired.';
          $('remotePhoneStatus').classList.add('text-emerald-300');
        });

        Bridge.on('settings_snapshot', populateSettingsModal);
        Bridge.on('audio_devices', (p) => {
          if (p?.audio) populateAudioSelects(p.audio);
        });
        Bridge.on('ollama_test_result', (p) => {
          if ($('ollamaTestResult') && p?.message) $('ollamaTestResult').textContent = p.message;
        });
        Bridge.on('telegram_status', (p) => {
          if ($('tgStatusBadge') && p?.status) $('tgStatusBadge').textContent = p.status;
        });
        Bridge.on('audio_test_level', (p) => {
          const pct = Math.min(100, Math.round((p?.level || 0) * 140));
          if ($('audioTestMeterBar')) $('audioTestMeterBar').style.width = `${pct}%`;
        });
      }

      // =========================================================================
      // 7. MAIN ANIMATION LOOP (52,260-PARTICLE ORB WITH REAL AUDIO ENERGY)
      // =========================================================================
      const clock = new THREE.Clock();
      let orbNoisePhase = 0.0;

      function animate() {
        requestAnimationFrame(animate);

        const dt = Math.min(clock.getDelta(), 0.05);
        const elapsed = clock.getElapsedTime();
        uniforms.uTime.value = elapsed;

        // Smoothly drive voice energy exclusively from agent TTS playback (clamped <= 0.55, zero mic leakage)
        const energyAgeMs = performance.now() - (state.lastTtsEnergyAt || 0);
        const targetEnergy = (energyAgeMs < 450 && state.hasPlaybackEnergy)
          ? Math.max(0.0, Math.min(0.55, state.ttsVoiceEnergy || 0.0))
          : 0.0;
        const curEnergy = uniforms.uVoiceEnergy.value;
        const damp = targetEnergy > curEnergy ? 0.08 : 0.035;
        uniforms.uVoiceEnergy.value += (targetEnergy - curEnergy) * damp;

        // Monotonic noise phase integration prevents uTime * energy phase jumps / high-freq shaking
        orbNoisePhase += dt * (0.55 + uniforms.uVoiceEnergy.value * 0.14);
        uniforms.uNoisePhase.value = orbNoisePhase;

        // Smoothly glide orb X position when Conversation Dock expands/collapses
        if (Math.abs(state.targetOrbX - orbGroup.position.x) > 0.001) {
          orbGroup.position.x += (state.targetOrbX - orbGroup.position.x) * 0.14;
        } else {
          orbGroup.position.x = state.targetOrbX;
        }

        // Decay shockwave pulse
        if (uniforms.uPulseAmp.value > 0.001) {
          uniforms.uPulseTime.value += dt;
          uniforms.uPulseAmp.value *= 0.965;
        }

        // Shift and decay cursor trail ring buffer
        trailTimer += dt;
        if (trailTimer > 0.025) {
          trailTimer = 0;
          for (let i = TRAIL_LEN - 1; i > 0; i--) {
            trailPositions[i].copy(trailPositions[i - 1]);
            trailStrengths[i] = trailStrengths[i - 1] * 0.88;
          }
          if (!isPointerOnOrb) {
            trailStrengths[0] *= 0.84;
          }
        }

        // Auto-orbit & inertia
        if (!isDragging) {
          if (state.autoRotate) {
            orbGroup.rotation.y += dt * 0.16;
          }
          orbGroup.rotation.y += rotVelocity.y;
          orbGroup.rotation.x += rotVelocity.x;
          rotVelocity.x *= 0.92;
          rotVelocity.y *= 0.92;
        }

        if (renderer) renderer.render(scene, camera);
      }

      window.__jarvisOrbDebug = () => ({
        particleCount,
        cameraZ: camera.position.z,
        hasRenderer: Boolean(renderer),
        uVoiceEnergy: uniforms.uVoiceEnergy.value,
        preset: state.preset
      });

      animate();
    })();
