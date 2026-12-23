(() => {
  const share = document.querySelector('#share');
  const preference = 'parcels.sharePerformance';
  try { share.checked = localStorage.getItem(preference) === 'yes'; } catch {}
  share.onchange = () => {
    try { localStorage.setItem(preference, share.checked ? 'yes' : 'no'); } catch {}
  };

  function deviceInfo(canvas) {
    let gpu = 'unknown';
    try {
      const gl = canvas.getContext('webgl2');
      const info = gl.getExtension('WEBGL_debug_renderer_info');
      gpu = gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER);
    } catch {}
    const ua = navigator.userAgent;
    return {
      gpu: String(gpu).slice(0, 200),
      threads: navigator.hardwareConcurrency || 0,
      ramGB: navigator.deviceMemory || 0,
      browser: ua.match(/Edg\/\d+|Firefox\/\d+|CriOS\/\d+/)?.[0]
        || ua.match(/Chrome\/\d+|Version\/\d+.*?Safari/)?.[0].split(' ')[0] || 'unknown',
      os: ua.match(/Android|iPhone|iPad|Windows|Macintosh|CrOS|Linux/)?.[0] || 'unknown',
      dpr: devicePixelRatio
    };
  }

  window.startPerformanceMonitor = (module, version) => {
    const canvas = document.querySelector('#game');
    const video = document.querySelector('#loading-video');
    const output = document.querySelector('#fps');
    const heapMiB = () => Math.round((module.HEAPU8?.byteLength || 0) / 1048576);
    const startupMs = Math.round(performance.now());
    const createSession = () => ({
      id: Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, '0')).join(''),
      version, startupMs, ...deviceInfo(canvas)
    });
    let session = share.checked && createSession();
    let segment = 0, sequence = 0, last = 0, elapsed = 0, count = 0, frames = [];
    let visible = true, windowStart = 0;
    function flush() {
      if (!session || !frames.length) return;
      const sorted = frames.sort((a, b) => a - b);
      frames = [];
      const percentile = p => Math.round(sorted[Math.ceil(sorted.length * p) - 1] * 10) / 10;
      const report = {
        ...session, segment, sequence: ++sequence, width: canvas.width, height: canvas.height,
        frames: sorted.length, durationMs: Math.round(sorted.reduce((a, b) => a + b, 0)),
        p95: percentile(.95), p99: percentile(.99), maxMs: percentile(1),
        slow50: sorted.filter(ms => ms >= 50).length,
        stalls100: sorted.filter(ms => ms >= 100).length,
        heapMB: heapMiB()
      };
      fetch('/api/game-performance', {
        method: 'POST', credentials: 'omit', referrerPolicy: 'no-referrer', keepalive: true,
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(report)
      }).catch(() => {});
    }
    function reset() {
      last = elapsed = count = 0;
      output.hidden = true;
      flush();
    }
    share.addEventListener('change', () => {
      frames = [];
      session = share.checked && createSession();
      sequence = 0;
      reset();
      canvas.focus();
    });
    new MutationObserver(() => {
      reset();
      if (video.hidden) segment++;
      share.parentElement.hidden = !video.hidden || segment > 1;
    }).observe(video, { attributes: true, attributeFilter: ['hidden'] });
    document.addEventListener('visibilitychange', reset);
    window.addEventListener('pagehide', reset);
    window.addEventListener('keydown', e => {
      if (e.code !== 'F3' || e.repeat) return;
      e.preventDefault();
      visible = !visible;
      output.hidden = !visible || !last || !output.textContent;
    }, true);

    // Emscripten calls this after a Unity main-loop iteration, even with a capped frame rate.
    const previous = module.postMainLoop;
    module.postMainLoop = function () {
      previous?.call(this);
      if (document.hidden || !video.hidden) return;
      const now = performance.now();
      if (!last) {
        last = windowStart = now;
        return;
      }
      const delta = now - last;
      last = now;
      if (delta <= 0) return;
      elapsed += delta;
      count++;
      if (session) frames.push(delta);
      if (elapsed >= 500) {
        const memory = heapMiB();
        output.textContent = Math.round(count * 1000 / elapsed) + ' FPS' +
          (memory ? ' · ' + memory + ' MiB' : '');
        output.hidden = !visible;
        elapsed = count = 0;
      }
      if (session && (frames.length >= 10000 || now - windowStart >= 15000)) {
        flush();
        windowStart = now;
      }
    };
  };
})();
