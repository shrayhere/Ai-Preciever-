document.addEventListener('DOMContentLoaded', () => {
  const reducedMotion =
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const hash = (x, y) => {
    const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
    return s - Math.floor(s);
  };

  // 1. Mobile nav toggle
  const nav = document.getElementById('dvNav');
  const menuBtn = document.getElementById('dvMenuBtn');
  if (nav && menuBtn) {
    menuBtn.addEventListener('click', () => {
      const open = nav.classList.toggle('is-open');
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // 2. Local timestamps in Recent checks table
  document.querySelectorAll('time.local-time[data-iso]').forEach((el) => {
    const iso = el.getAttribute('data-iso');
    if (!iso) return;
    const dt = new Date(iso);
    if (!Number.isNaN(dt.getTime())) {
      el.textContent = dt.toLocaleString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    }
  });

  // 3. Canvas Particle Fingerprint (~800 dots on 15 elliptical ridges)
  const fpCanvas = document.getElementById('dvFingerprint');
  if (fpCanvas) {
    const ctx = fpCanvas.getContext('2d');
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    fpCanvas.width = 720 * dpr;
    fpCanvas.height = 720 * dpr;

    const dots = [];
    for (let k = 0; k < 15; k++) {
      const rx = 26 + k * 17;
      const ry = rx * 1.22;
      const n = Math.round(rx * 0.42);
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        if (k > 3 && Math.abs(Math.sin(a * 1.0 + k * 0.4)) > 0.985) continue;
        const wob = Math.sin(a * 5 + k) * 3;
        const px = Math.cos(a) * (rx + wob);
        const py = Math.sin(a) * (ry + wob) + 18;
        const tam = a > 0.25 && a < 0.95 && k > 6 && k < 13;
        const h = hash(i + k * 31, k);
        const h2 = hash(k, i);
        dots.push({
          bx: 360 + px * 1.2,
          by: 360 + py * 1.2,
          ox: 0,
          oy: 0,
          tx: 0,
          ty: 0,
          sz: tam ? 4.4 : 3,
          tam,
          tw: tam || h > 0.82,
          baseAlpha: 0.35 + h * 0.5,
          phase: h * Math.PI * 2,
          h,
          h2,
        });
      }
    }

    let pointerX = null;
    let pointerY = null;
    let isVisible = true;
    let rafId = null;
    let scatterTimer = null;

    function updateTargets() {
      for (let i = 0; i < dots.length; i++) {
        const d = dots[i];
        if (pointerX !== null && !reducedMotion) {
          const dx = d.bx - pointerX;
          const dy = d.by - pointerY;
          const dd = Math.hypot(dx, dy) || 1;
          if (dd < 210) {
            const f = Math.pow(1 - dd / 210, 1.3) * 120 * (0.7 + d.h * 0.6);
            d.tx = (dx / dd) * f + (d.h - 0.5) * 14;
            d.ty = (dy / dd) * f + (d.h2 - 0.5) * 14;
            continue;
          }
        }
        d.tx = 0;
        d.ty = 0;
      }
    }

    function drawFrame(now) {
      rafId = null;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, 720, 720);

      let moving = false;
      const tSec = now * 0.001;

      for (let i = 0; i < dots.length; i++) {
        const d = dots[i];
        const ease = d.tx !== 0 || d.ty !== 0 ? 0.16 : 0.055;
        d.ox += (d.tx - d.ox) * ease;
        d.oy += (d.ty - d.oy) * ease;
        if (Math.abs(d.tx - d.ox) > 0.15 || Math.abs(d.ty - d.oy) > 0.15) {
          moving = true;
        }

        let alpha = d.baseAlpha;
        if (d.tw && !reducedMotion) {
          alpha = d.baseAlpha * (0.35 + 0.65 * (0.5 + 0.5 * Math.sin(tSec * 2.6 + d.phase)));
        }

        ctx.globalAlpha = alpha;
        ctx.fillStyle = d.tam ? '#FBBF24' : '#5EEAD4';
        ctx.beginPath();
        ctx.arc(d.bx + d.ox, d.by + d.oy, d.sz * 0.5, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      if (!reducedMotion && isVisible && document.visibilityState !== 'hidden' && (moving || pointerX !== null || true)) {
        rafId = requestAnimationFrame(drawFrame);
      }
    }

    function ensureRunning() {
      if (reducedMotion) {
        drawFrame(0);
        return;
      }
      if (!rafId && isVisible && document.visibilityState !== 'hidden') {
        rafId = requestAnimationFrame(drawFrame);
      }
    }

    function setPointerFromClient(cx, cy) {
      if (reducedMotion) return;
      const r = fpCanvas.getBoundingClientRect();
      const sc = r.width / 720 || 1;
      const x = (cx - r.left) / sc;
      const y = (cy - r.top) / sc;
      if (x < -150 || y < -150 || x > 870 || y > 870) {
        pointerX = null;
        pointerY = null;
      } else {
        pointerX = x;
        pointerY = y;
      }
      updateTargets();
      ensureRunning();
    }

    const pageEl = document.getElementById('dvPage');
    if (pageEl) {
      pageEl.addEventListener('mousemove', (e) => setPointerFromClient(e.clientX, e.clientY));
      pageEl.addEventListener('mouseleave', () => {
        pointerX = null;
        pointerY = null;
        updateTargets();
      });
      pageEl.addEventListener(
        'touchstart',
        (e) => {
          if (e.touches && e.touches[0]) {
            setPointerFromClient(e.touches[0].clientX, e.touches[0].clientY);
            if (scatterTimer) clearTimeout(scatterTimer);
            scatterTimer = setTimeout(() => {
              pointerX = null;
              pointerY = null;
              updateTargets();
            }, 650);
          }
        },
        { passive: true }
      );
    }

    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver((entries) => {
        isVisible = entries[0] ? entries[0].isIntersecting : true;
        if (isVisible) ensureRunning();
        else if (rafId) {
          cancelAnimationFrame(rafId);
          rafId = null;
        }
      });
      io.observe(fpCanvas);
    }

    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden' && rafId) {
        cancelAnimationFrame(rafId);
        rafId = null;
      } else if (document.visibilityState === 'visible') {
        ensureRunning();
      }
    });

    ensureRunning();
  }

  // 4. Interactive Demo Panel (#demo)
  const T = '#5EEAD4';
  const A = '#FBBF24';
  const P = '#F472B6';

  const SAMPLES = [
    {
      label: 'Phone photo',
      sampleUrl: '/static/samples/phone_photo.jpg',
      sampleName: 'IMG_sample_phone.jpg',
      fname: 'IMG_sample_phone.jpg · iPhone 15 Pro',
      pct: 64,
      col: T,
      verdict: 'No editing\nsigns found',
      why: 'Compression is even across the photo, the grain looks like a real sensor, and the camera tags are intact.',
      st1k: 'EXIF',
      st1: 'iPhone 15 Pro',
      st2k: 'NOISE',
      st2: 'Camera grain found',
      st2bg: T,
      sigs: [
        { name: 'Error level', val: 'Low', pct: 18, color: T },
        { name: 'Noise pattern', val: 'Camera-like', pct: 24, color: T },
        { name: 'Metadata', val: 'Camera original', pct: 16, color: T },
      ],
    },
    {
      label: 'Edited photo',
      sampleUrl: '/static/samples/edited_photo.jpg',
      sampleName: 'edited_sample.jpg',
      fname: 'IMG_2041.jpg · 4032×3024',
      pct: 62,
      col: A,
      verdict: 'Likely\nmanipulated',
      why: 'The bright patch on the right compresses differently from the rest of the photo, and the file was saved by editing software.',
      st1k: 'METADATA',
      st1: 'Adobe Photoshop found',
      st2k: 'ELA',
      st2: 'Pasted region detected',
      st2bg: A,
      sigs: [
        { name: 'Error level', val: 'High', pct: 82, color: A },
        { name: 'Noise pattern', val: 'Camera-like', pct: 28, color: T },
        { name: 'Metadata', val: 'Edited', pct: 70, color: A },
      ],
    },
    {
      label: 'AI image',
      sampleUrl: '/static/samples/ai_image.jpg',
      sampleName: 'ai_sample.jpg',
      fname: 'ai_sample.jpg · 1024×1024',
      pct: 65,
      col: P,
      verdict: 'Likely\nAI-generated',
      why: 'The noise repeats in a tidy grid no camera makes, and the file carries Content Credentials from ChatGPT.',
      st1k: 'CREDENTIALS',
      st1: 'Made with ChatGPT',
      st2k: 'NOISE',
      st2: 'Repeating grid',
      st2bg: P,
      sigs: [
        { name: 'Error level', val: 'Medium', pct: 44, color: A },
        { name: 'Noise pattern', val: 'Repeating grid', pct: 86, color: P },
        { name: 'Metadata', val: 'AI credentials', pct: 92, color: P },
      ],
    },
  ];

  let activeSample = 1;
  let splitPct = 50;

  const demoCanvas = document.getElementById('dvDemoCanvas');
  const demoDivider = document.getElementById('demoDivider');
  const demoHandle = document.getElementById('demoHandle');
  const demoSplitInput = document.getElementById('demoSplitInput');
  const demoFname = document.getElementById('demoFname');
  const demoRingBox = document.getElementById('demoRingBox');
  const demoPct = document.getElementById('demoPct');
  const demoVerdict = document.getElementById('demoVerdict');
  const demoSigs = document.getElementById('demoSigs');
  const demoWhy = document.getElementById('demoWhy');
  const demoSt1k = document.getElementById('demoSt1k');
  const demoSt1 = document.getElementById('demoSt1');
  const demoSt2k = document.getElementById('demoSt2k');
  const demoSt2 = document.getElementById('demoSt2');
  const demoSt2Box = document.getElementById('demoSt2Box');

  function mixRgb(a, b, t) {
    return [
      Math.round(a[0] + (b[0] - a[0]) * t),
      Math.round(a[1] + (b[1] - a[1]) * t),
      Math.round(a[2] + (b[2] - a[2]) * t),
    ];
  }

  function drawDemoCanvas() {
    if (!demoCanvas) return;
    const cctx = demoCanvas.getContext('2d');
    const W = 32;
    const H = 20;
    const cellW = demoCanvas.width / W;
    const cellH = demoCanvas.height / H;
    const splitCol = Math.round((splitPct / 100) * W);

    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        let col;
        if (x < splitCol) {
          const ridge = 11 + Math.round(2.2 * Math.sin(x / 2.6) + 1.4 * Math.cos(x / 1.3));
          const sun = Math.hypot(x - 10, y - 5) < 2.6;
          if (sun) col = [244, 214, 160];
          else if (y < ridge) col = mixRgb([28, 54, 64], [214, 150, 112], y / ridge);
          else if (y < 16) col = mixRgb([44, 40, 46], [22, 22, 26], (y - ridge) / 6);
          else col = mixRgb([60, 92, 100], [24, 40, 46], (y - 16) / 4);
          const n = (hash(x, y) - 0.5) * 18;
          col = col.map((v) => Math.max(0, Math.min(255, Math.round(v + n))));
        } else {
          const d = Math.hypot(x - 23, y - 6);
          let e = 0.12 + hash(x, y) * 0.12;
          if (activeSample === 1) {
            if (d < 3.2) e = 0.95 - d * 0.12;
            if (y >= 11 && y <= 12) e += 0.1;
          }
          if (activeSample === 2) {
            e =
              ((x + y) % 2 === 0 ? 0.42 : 0.26) +
              hash(x, y) * 0.04 +
              (x % 4 === 0 && y % 4 === 0 ? 0.3 : 0);
          }
          col =
            e > 0.7
              ? mixRgb([94, 234, 212], [251, 191, 36], (e - 0.7) / 0.3)
              : mixRgb([14, 14, 16], [40, 90, 84], e / 0.7);
        }
        cctx.fillStyle = `rgb(${col[0]},${col[1]},${col[2]})`;
        cctx.fillRect(x * cellW, y * cellH, Math.ceil(cellW), Math.ceil(cellH));
      }
    }
  }

  function renderDemo() {
    const d = SAMPLES[activeSample];
    if (demoFname) demoFname.textContent = d.fname;
    if (demoPct) demoPct.textContent = `${d.pct}%`;
    if (demoVerdict) demoVerdict.textContent = d.verdict;
    if (demoWhy) demoWhy.textContent = d.why;
    if (demoRingBox) {
      demoRingBox.style.background = `conic-gradient(${d.col} 0 ${d.pct}%, rgba(255,255,255,0.08) ${d.pct}% 100%)`;
    }
    if (demoSt1k) demoSt1k.textContent = d.st1k;
    if (demoSt1) demoSt1.textContent = d.st1;
    if (demoSt2k) demoSt2k.textContent = d.st2k;
    if (demoSt2) demoSt2.textContent = d.st2;
    if (demoSt2Box) demoSt2Box.style.background = d.st2bg;

    if (demoSigs) {
      demoSigs.innerHTML = d.sigs
        .map(
          (g) =>
            `<div><div class="dv-sig-top"><span>${g.name}</span><span class="dv-sig-val">${g.val}</span></div><div class="dv-sig-track"><div class="dv-sig-bar" style="width:${g.pct}%;background:${g.color}"></div></div></div>`
        )
        .join('');
    }

    document.querySelectorAll('.dv-tab[data-sample-idx]').forEach((btn) => {
      const idx = Number(btn.getAttribute('data-sample-idx'));
      btn.setAttribute('aria-pressed', idx === activeSample ? 'true' : 'false');
    });

    if (demoDivider) demoDivider.style.left = `${splitPct}%`;
    if (demoHandle) demoHandle.style.left = `${splitPct}%`;
    if (demoSplitInput && Number(demoSplitInput.value) !== splitPct) {
      demoSplitInput.value = splitPct;
    }

    drawDemoCanvas();
  }

  document.querySelectorAll('.dv-tab[data-sample-idx]').forEach((btn) => {
    btn.addEventListener('click', () => {
      activeSample = Number(btn.getAttribute('data-sample-idx'));
      splitPct = 50;
      renderDemo();
    });
  });

  if (demoSplitInput) {
    const onSplit = (e) => {
      splitPct = Number(e.target.value);
      if (demoDivider) demoDivider.style.left = `${splitPct}%`;
      if (demoHandle) demoHandle.style.left = `${splitPct}%`;
      drawDemoCanvas();
    };
    demoSplitInput.addEventListener('input', onSplit);
    demoSplitInput.addEventListener('change', onSplit);
  }

  renderDemo();

  // 5. Pipeline ELA 10x6 grid (#dvPipeEla)
  const pipeEla = document.getElementById('dvPipeEla');
  if (pipeEla) {
    const frag = document.createDocumentFragment();
    for (let y = 0; y < 6; y++) {
      for (let x = 0; x < 10; x++) {
        const cell = document.createElement('div');
        const dist = Math.hypot(x - 6.5, y - 2.5);
        const hot = dist < 1.9;
        cell.style.borderRadius = '2px';
        if (hot) {
          cell.className = 'dv-hotc';
          cell.style.background = '#1E2A28';
          cell.style.animationDelay = `${(dist * 0.15).toFixed(2)}s`;
        } else {
          cell.style.background = `rgba(94,234,212,${(0.05 + hash(x + 40, y) * 0.18).toFixed(2)})`;
        }
        frag.appendChild(cell);
      }
    }
    pipeEla.appendChild(frag);
  }

  // 6. Real upload, drag-and-drop (hero + CTA), and "Run this sample for real"
  const fileInput = document.getElementById('fileInput');
  const heroDropBtn = document.getElementById('heroDropBtn');
  const ctaBrowseBtn = document.getElementById('ctaBrowseBtn');
  const ctaSampleBtn = document.getElementById('ctaSampleBtn');
  const runSampleRealBtn = document.getElementById('runSampleRealBtn');
  const uploadStatus = document.getElementById('uploadStatus');
  const heroDropZone = document.getElementById('dvHeroDrop');
  const ctaDropZone = document.getElementById('check');

  function showStatus(msg, isError) {
    if (!uploadStatus) return;
    uploadStatus.textContent = msg;
    uploadStatus.className = 'dv-upload-status ' + (isError ? 'is-error' : 'is-loading');
  }

  async function buildThumbDataUrl(fileOrBlob) {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = (e) => {
        const img = new Image();
        img.onload = () => {
          const maxDim = 640;
          const scale = Math.min(1, maxDim / Math.max(img.width || 1, img.height || 1));
          const canvas = document.createElement('canvas');
          canvas.width = Math.max(1, Math.round(img.width * scale));
          canvas.height = Math.max(1, Math.round(img.height * scale));
          canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
          try {
            resolve(canvas.toDataURL('image/jpeg', 0.82));
          } catch (err) {
            resolve(e.target.result);
          }
        };
        img.onerror = () => resolve('');
        img.src = e.target.result;
      };
      reader.onerror = () => resolve('');
      reader.readAsDataURL(fileOrBlob);
    });
  }

  async function submitFile(file) {
    if (!file) return;
    if (file.size > 8 * 1024 * 1024) {
      showStatus('File size exceeds 8 MB limit.', true);
      if (ctaDropZone) ctaDropZone.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }

    showStatus(`Inspecting ${file.name}…`, false);
    if (ctaDropZone) ctaDropZone.scrollIntoView({ behavior: 'smooth', block: 'center' });

    const thumbUrl = await buildThumbDataUrl(file);
    const formData = new FormData();
    formData.append('image', file);

    try {
      const res = await fetch('/analyze', { method: 'POST', body: formData });
      const isJson = res.headers.get('content-type')?.includes('application/json');
      const data = isJson ? await res.json() : null;
      if (!res.ok || !data || !data.success) {
        throw new Error((data && data.error) || `Server error (${res.status})`);
      }
      if (data.scan_id && thumbUrl) {
        try {
          sessionStorage.setItem('dv_thumb_' + data.scan_id, thumbUrl);
        } catch (e) {}
      }
      window.location.href = data.redirect_url;
    } catch (err) {
      showStatus(err.message || 'Analysis failed. Please try again.', true);
    }
  }

  async function runActiveSample() {
    const sample = SAMPLES[activeSample];
    if (!sample) return;
    showStatus(`Running ${sample.label}…`, false);
    try {
      const resp = await fetch(sample.sampleUrl);
      if (!resp.ok) throw new Error('Could not load sample image.');
      const blob = await resp.blob();
      const file = new File([blob], sample.sampleName, { type: blob.type || 'image/jpeg' });
      await submitFile(file);
    } catch (err) {
      showStatus(err.message || 'Failed to run sample.', true);
    }
  }

  [heroDropBtn, ctaBrowseBtn].forEach((btn) => {
    if (btn && fileInput) {
      btn.addEventListener('click', () => fileInput.click());
    }
  });

  if (ctaSampleBtn) {
    ctaSampleBtn.addEventListener('click', runActiveSample);
  }
  if (runSampleRealBtn) {
    runSampleRealBtn.addEventListener('click', runActiveSample);
  }

  if (fileInput) {
    fileInput.addEventListener('change', () => {
      if (fileInput.files && fileInput.files[0]) {
        submitFile(fileInput.files[0]);
      }
    });
  }

  [heroDropZone, ctaDropZone].forEach((zone) => {
    if (!zone) return;
    ['dragenter', 'dragover'].forEach((ev) => {
      zone.addEventListener(ev, (e) => {
        e.preventDefault();
        e.stopPropagation();
        zone.classList.add('is-dragover');
      });
    });
    ['dragleave', 'drop'].forEach((ev) => {
      zone.addEventListener(ev, (e) => {
        e.preventDefault();
        e.stopPropagation();
        zone.classList.remove('is-dragover');
      });
    });
    zone.addEventListener('drop', (e) => {
      if (e.dataTransfer.files && e.dataTransfer.files[0]) {
        submitFile(e.dataTransfer.files[0]);
      }
    });
  });

  // 7. Clear history
  const btnClearHistory = document.getElementById('btnClearHistory');
  if (btnClearHistory) {
    btnClearHistory.addEventListener('click', () => {
      if (!confirm('Clear your scan history for this browser session?')) return;
      fetch('/clear_history', {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
      })
        .then((res) => res.json())
        .then((data) => {
          if (data.success) window.location.reload();
          else alert('Failed to clear history: ' + (data.error || 'Unknown error'));
        })
        .catch(() => alert('Error clearing history.'));
    });
  }
});
