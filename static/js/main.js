document.addEventListener('DOMContentLoaded', () => {
  // 1. Theme toggle (Light by default, Dark optional)
  const themeToggle = document.getElementById('themeToggle');
  const themeToggleText = document.getElementById('themeToggleText');

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('deepverify-theme', theme);
    } catch (e) {}
    if (themeToggle && themeToggleText) {
      if (theme === 'dark') {
        themeToggleText.textContent = 'Light mode';
        themeToggle.setAttribute('aria-label', 'Switch to light theme');
      } else {
        themeToggleText.textContent = 'Dark mode';
        themeToggle.setAttribute('aria-label', 'Switch to dark theme');
      }
    }
  }

  const initialTheme = document.documentElement.getAttribute('data-theme') || 'light';
  applyTheme(initialTheme);

  if (themeToggle) {
    themeToggle.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-theme') || 'light';
      applyTheme(current === 'dark' ? 'light' : 'dark');
    });
  }

  // 2. Format UTC timestamps into viewer's local time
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

  // 3. Results page comparison slider + client-side original thumbnail
  const compareStage = document.getElementById('compareStage');
  if (compareStage) {
    const mainEl = document.querySelector('main[data-scan-id]');
    const scanId = mainEl ? mainEl.getAttribute('data-scan-id') : null;
    const origImg = document.getElementById('compareOriginalImg');
    const origFallback = document.getElementById('compareOriginalFallback');

    if (scanId && origImg) {
      try {
        const thumbUrl = sessionStorage.getItem('dv_thumb_' + scanId);
        if (thumbUrl) {
          origImg.src = thumbUrl;
          origImg.style.display = 'block';
          if (origFallback) origFallback.style.display = 'none';
        }
      } catch (e) {}
    }

    const origLayer = document.getElementById('compareOriginalLayer');
    const divider = document.getElementById('compareDivider');
    const handle = document.getElementById('compareHandle');
    const rangeOverlay = document.getElementById('compareRangeOverlay');
    const rangeControl = document.getElementById('compareRangeControl');

    function setSliderPosition(pct) {
      const clamped = Math.max(0, Math.min(100, Number(pct)));
      if (origLayer) {
        origLayer.style.clipPath = `inset(0 ${100 - clamped}% 0 0)`;
      }
      if (divider) divider.style.left = `${clamped}%`;
      if (handle) handle.style.left = `${clamped}%`;
      if (rangeOverlay && Number(rangeOverlay.value) !== clamped) rangeOverlay.value = clamped;
      if (rangeControl && Number(rangeControl.value) !== clamped) rangeControl.value = clamped;
    }

    [rangeOverlay, rangeControl].forEach((input) => {
      if (!input) return;
      input.addEventListener('input', (e) => setSliderPosition(e.target.value));
      input.addEventListener('change', (e) => setSliderPosition(e.target.value));
    });
    setSliderPosition(50);
  }

  // 4. Dashboard upload, samples, analysing steps, and history clearing
  const dropzone = document.getElementById('dropzone');
  const fileInput = document.getElementById('fileInput');
  const btnBrowse = document.getElementById('btnBrowse');
  const previewContainer = document.getElementById('previewContainer');
  const previewImg = document.getElementById('previewImg');
  const previewFilename = document.getElementById('previewFilename');
  const previewMeta = document.getElementById('previewMeta');
  const btnRemove = document.getElementById('btnRemove');
  const btnAnalyze = document.getElementById('btnAnalyze');
  const loadingOverlay = document.getElementById('loadingOverlay');
  const scanPreviewImg = document.getElementById('scanPreviewImg');
  const errorBanner = document.getElementById('errorBanner');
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
          if (data.success) {
            window.location.reload();
          } else {
            alert('Failed to clear history: ' + (data.error || 'Unknown error'));
          }
        })
        .catch(() => {
          alert('Error clearing history.');
        });
    });
  }

  if (!dropzone || !fileInput) return;

  let selectedFile = null;
  let selectedPreviewUrl = '';
  let stepTimer = null;

  function showError(msg) {
    if (!errorBanner) return;
    errorBanner.textContent = msg;
    errorBanner.style.display = 'block';
  }

  function hideError() {
    if (!errorBanner) return;
    errorBanner.style.display = 'none';
  }

  function setBusyState(busy) {
    if (btnAnalyze) btnAnalyze.disabled = busy;
    document.querySelectorAll('.sample-btn').forEach((btn) => {
      btn.disabled = busy;
    });
  }

  function startAnalyzingAnimation(previewSrc) {
    if (scanPreviewImg && previewSrc) {
      scanPreviewImg.src = previewSrc;
    }
    if (loadingOverlay) loadingOverlay.style.display = 'block';

    const steps = Array.from(document.querySelectorAll('#scanStepsList .scan-step'));
    steps.forEach((el, idx) => {
      el.classList.remove('is-done', 'is-active');
      if (idx === 0) el.classList.add('is-active');
    });

    let activeStep = 0;
    if (stepTimer) clearInterval(stepTimer);
    stepTimer = setInterval(() => {
      if (activeStep < steps.length - 1) {
        steps[activeStep].classList.remove('is-active');
        steps[activeStep].classList.add('is-done');
        activeStep += 1;
        steps[activeStep].classList.add('is-active');
      }
    }, 350);
  }

  function stopAnalyzingAnimation() {
    if (stepTimer) {
      clearInterval(stepTimer);
      stepTimer = null;
    }
    if (loadingOverlay) loadingOverlay.style.display = 'none';
  }

  async function buildThumbnailDataUrl(fileOrBlob) {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = (e) => {
        const img = new Image();
        img.onload = () => {
          const maxDim = 640;
          const scale = Math.min(1, maxDim / Math.max(img.width || 1, img.height || 1));
          const w = Math.max(1, Math.round(img.width * scale));
          const h = Math.max(1, Math.round(img.height * scale));
          const canvas = document.createElement('canvas');
          canvas.width = w;
          canvas.height = h;
          const ctx = canvas.getContext('2d');
          ctx.drawImage(img, 0, 0, w, h);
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

  async function submitImageFile(file, thumbUrl) {
    hideError();
    setBusyState(true);
    startAnalyzingAnimation(thumbUrl);

    const formData = new FormData();
    formData.append('image', file);

    try {
      const res = await fetch('/analyze', { method: 'POST', body: formData });
      const isJson = res.headers.get('content-type')?.includes('application/json');
      const data = isJson ? await res.json() : null;
      if (!res.ok) {
        throw new Error((data && data.error) || `Server error (${res.status})`);
      }
      if (!data || !data.success) {
        throw new Error((data && data.error) || 'Analysis failed.');
      }

      if (data.scan_id && thumbUrl) {
        try {
          sessionStorage.setItem('dv_thumb_' + data.scan_id, thumbUrl);
        } catch (e) {}
      }

      const steps = Array.from(document.querySelectorAll('#scanStepsList .scan-step'));
      steps.forEach((el) => {
        el.classList.remove('is-active');
        el.classList.add('is-done');
      });

      window.location.href = data.redirect_url;
    } catch (err) {
      stopAnalyzingAnimation();
      setBusyState(false);
      showError(err.message || 'Analysis failed. Please try again.');
    }
  }

  if (btnBrowse) {
    btnBrowse.addEventListener('click', (e) => {
      e.stopPropagation();
      fileInput.click();
    });
  }

  dropzone.addEventListener('click', (e) => {
    if (e.target === btnBrowse) return;
    fileInput.click();
  });

  dropzone.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      fileInput.click();
    }
  });

  ['dragenter', 'dragover'].forEach((eventName) => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add('dragover');
    });
  });

  ['dragleave', 'drop'].forEach((eventName) => {
    dropzone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove('dragover');
    });
  });

  dropzone.addEventListener('drop', (e) => {
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileSelection(e.dataTransfer.files[0]);
    }
  });

  fileInput.addEventListener('change', () => {
    if (fileInput.files && fileInput.files.length > 0) {
      handleFileSelection(fileInput.files[0]);
    }
  });

  async function handleFileSelection(file) {
    hideError();

    if (file.size > 8 * 1024 * 1024) {
      showError('File size exceeds 8 MB limit.');
      return;
    }

    selectedFile = file;
    selectedPreviewUrl = await buildThumbnailDataUrl(file);
    if (previewImg) {
      previewImg.src = selectedPreviewUrl || '';
    }
    if (previewFilename) previewFilename.textContent = file.name;
    if (previewMeta) {
      previewMeta.textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB · ${file.type || 'Image'}`;
    }
    if (previewContainer) previewContainer.style.display = 'block';
  }

  if (btnRemove) {
    btnRemove.addEventListener('click', () => {
      selectedFile = null;
      selectedPreviewUrl = '';
      fileInput.value = '';
      if (previewContainer) previewContainer.style.display = 'none';
      hideError();
    });
  }

  if (btnAnalyze) {
    btnAnalyze.addEventListener('click', () => {
      if (!selectedFile) {
        showError('Please choose an image first.');
        return;
      }
      submitImageFile(selectedFile, selectedPreviewUrl);
    });
  }

  // Instant sample buttons
  document.querySelectorAll('.sample-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const sampleUrl = btn.getAttribute('data-sample-url');
      const sampleName = btn.getAttribute('data-sample-name') || 'sample.jpg';
      if (!sampleUrl) return;
      hideError();
      setBusyState(true);
      try {
        const resp = await fetch(sampleUrl);
        if (!resp.ok) throw new Error('Could not load sample image.');
        const blob = await resp.blob();
        const file = new File([blob], sampleName, { type: blob.type || 'image/jpeg' });
        const thumbUrl = await buildThumbnailDataUrl(blob);
        await submitImageFile(file, thumbUrl);
      } catch (err) {
        stopAnalyzingAnimation();
        setBusyState(false);
        showError(err.message || 'Failed to run sample check.');
      }
    });
  });
});
