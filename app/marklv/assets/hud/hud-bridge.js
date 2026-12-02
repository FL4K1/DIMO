/**
 * JARVIS_DIMO Spatial HUD IPC Bridge
 * Connects the Spatial Glassmorphism HUD (index.html) to Python runtime via:
 *   1. Qt QWebChannel (window.qt.webChannelTransport) in Desktop QWebEngineView
 *   2. Optional WebSocket/REST fallback when served standalone
 */
(function () {
  const listeners = new Map();

  function on(event, handler) {
    if (!listeners.has(event)) listeners.set(event, new Set());
    listeners.get(event).add(handler);
    return () => listeners.get(event)?.delete(handler);
  }

  function emit(event, payload) {
    const set = listeners.get(event);
    if (!set) return;
    set.forEach((fn) => {
      try {
        fn(payload);
      } catch (err) {
        console.error(`[HUD-Bridge] Listener error on '${event}':`, err);
      }
    });
  }

  class JarvisBridgeClient {
    constructor() {
      this._qtBridge = null;
      this._ready = false;
      this._readyWaiters = [];
      this._mode = 'standalone';
      this._initTransport();
    }

    _initTransport() {
      // 1. Qt WebChannel path (desktop PyQt6 QWebEngineView)
      if (window.qt && window.qt.webChannelTransport && typeof QWebChannel === 'function') {
        this._mode = 'qwebchannel';
        new QWebChannel(window.qt.webChannelTransport, (channel) => {
          this._qtBridge = channel.objects.jarvisBridge;
          if (this._qtBridge && this._qtBridge.hudEvent) {
            this._qtBridge.hudEvent.connect((eventJson) => {
              try {
                const msg = JSON.parse(eventJson);
                if (msg && msg.type) {
                  emit(msg.type, msg.payload || {});
                }
              } catch (e) {
                console.error('[HUD-Bridge] Invalid event JSON:', e);
              }
            });
          }
          this._markReady();
        });
        return;
      }

      // 2. HTTP / WebSocket fallback when served over http(s)://
      if (window.location.protocol.startsWith('http') && window.location.host) {
        this._initWebSocket();
        return;
      }

      // 3. Standalone file preview without backend
      setTimeout(() => this._markReady(), 0);
    }

    _initWebSocket() {
      try {
        const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        this._ws = new WebSocket(`${wsProto}//${window.location.host}/ws/hud`);
        this._ws.onopen = () => {
          this._mode = 'websocket';
          this._markReady();
        };
        this._ws.onmessage = (e) => {
          try {
            const msg = JSON.parse(e.data);
            if (msg && msg.type) emit(msg.type, msg.payload || {});
          } catch (err) {
            console.error('[HUD-Bridge] WS message error:', err);
          }
        };
        this._ws.onerror = () => this._markReady();
      } catch (_err) {
        this._markReady();
      }
    }

    _markReady() {
      this._ready = true;
      const waiters = this._readyWaiters.splice(0);
      waiters.forEach((fn) => fn(this));
      emit('bridge_ready', { mode: this._mode });
      this.invoke('notifyReady', {});
    }

    whenReady() {
      if (this._ready) return Promise.resolve(this);
      return new Promise((resolve) => this._readyWaiters.push(resolve));
    }

    get mode() {
      return this._mode;
    }

    async invoke(action, payload = {}) {
      const jsonPayload = JSON.stringify(payload || {});
      if (this._qtBridge && typeof this._qtBridge.dispatch === 'function') {
        return new Promise((resolve) => {
          this._qtBridge.dispatch(String(action), jsonPayload, (resJson) => {
            try {
              resolve(resJson ? JSON.parse(resJson) : { ok: true });
            } catch (_e) {
              resolve({ ok: true, raw: resJson });
            }
          });
        });
      }
      if (this._ws && this._ws.readyState === WebSocket.OPEN) {
        const reqId = `req_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
        this._ws.send(JSON.stringify({ id: reqId, action, payload }));
        return { ok: true, async: true };
      }
      return { ok: false, standalone: true };
    }

    on(event, handler) {
      return on(event, handler);
    }

    emitLocal(event, payload) {
      emit(event, payload);
    }
  }

  window.JarvisBridge = new JarvisBridgeClient();
})();
