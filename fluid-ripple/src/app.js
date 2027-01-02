import { createPalette, COLORMAP_NAMES } from './colormaps.js';
import { getPreset } from './controls.js';
import { getCanvasLayout } from './layout.js';
import { PointerTracker } from './pointer.js';
import { createWaveField } from './wave.js';

const canvas = document.querySelector('#ripple-canvas');
const context = canvas?.getContext('2d', { alpha: false });
const viscosityInput = document.querySelector('#viscosity');
const viscosityValue = document.querySelector('#viscosity-value');
const strengthInput = document.querySelector('#strength');
const strengthValue = document.querySelector('#strength-value');
const colormapInput = document.querySelector('#colormap');
const clearButton = document.querySelector('#clear-surface');
const pauseButton = document.querySelector('#pause-surface');
const fpsOutput = document.querySelector('#fps');
const gridOutput = document.querySelector('#grid-size');
const statusOutput = document.querySelector('#surface-status');

if (!canvas || !context) {
  if (statusOutput) statusOutput.textContent = 'Canvas is unavailable';
} else {
  let field = createWaveField(120, 80, { viscosity: Number(viscosityInput.value) });
  let palette = createPalette(colormapInput.value);
  let smallCanvas = document.createElement('canvas');
  let smallContext = smallCanvas.getContext('2d', { alpha: false });
  let smallImage;
  let dpr = 1;
  let pointerTracker;
  let manuallyPaused = false;
  let hiddenPaused = document.hidden;
  let animationId = 0;
  let resizePending = true;
  let lastStatsTime = performance.now();
  let frameCount = 0;

  function setStatus(message) {
    statusOutput.textContent = message;
  }

  function updateLabels() {
    viscosityValue.value = Number(field.viscosity).toFixed(3);
    strengthValue.value = Number(strengthInput.value).toFixed(1);
  }

  function resize() {
    const bounds = canvas.getBoundingClientRect();
    const layout = getCanvasLayout(bounds.width, bounds.height, window.devicePixelRatio);
    dpr = layout.dpr;
    if (canvas.width !== layout.pixelWidth || canvas.height !== layout.pixelHeight) {
      canvas.width = layout.pixelWidth;
      canvas.height = layout.pixelHeight;
    }
    field.resize(layout.simWidth, layout.simHeight);
    if (smallCanvas.width !== layout.simWidth || smallCanvas.height !== layout.simHeight || !smallImage) {
      smallCanvas.width = layout.simWidth;
      smallCanvas.height = layout.simHeight;
      smallImage = smallContext.createImageData(layout.simWidth, layout.simHeight);
    }
    context.imageSmoothingEnabled = true;
    gridOutput.textContent = `${layout.simWidth} × ${layout.simHeight}`;
    resizePending = false;
  }

  function schedule() {
    if (!animationId) animationId = requestAnimationFrame(frame);
  }

  function isPaused() {
    return manuallyPaused || hiddenPaused;
  }

  function render() {
    const data = smallImage.data;
    const values = field.current;
    const scale = Math.max(1.2, Number(strengthInput.value) * 1.65);
    let outputIndex = 0;
    for (let index = 0; index < values.length; index += 1) {
      const value = values[index];
      const normalized = Math.min(1, Math.max(0, 0.5 + (Number.isFinite(value) ? value : 0) / (scale * 2)));
      const colorIndex = Math.round(normalized * 255) * 3;
      data[outputIndex] = palette[colorIndex];
      data[outputIndex + 1] = palette[colorIndex + 1];
      data[outputIndex + 2] = palette[colorIndex + 2];
      data[outputIndex + 3] = 255;
      outputIndex += 4;
    }
    smallContext.putImageData(smallImage, 0, 0);
    context.drawImage(smallCanvas, 0, 0, canvas.width, canvas.height);
  }

  function updateStats(now) {
    frameCount += 1;
    const elapsed = now - lastStatsTime;
    if (elapsed >= 500) {
      fpsOutput.textContent = String(Math.round(frameCount * 1000 / elapsed));
      frameCount = 0;
      lastStatsTime = now;
    }
  }

  function frame(now) {
    animationId = 0;
    if (resizePending) resize();
    if (!isPaused()) {
      field.step();
      render();
      updateStats(now);
    }
    if (!isPaused()) schedule();
  }

  function pointToGrid(event) {
    const bounds = canvas.getBoundingClientRect();
    return {
      x: ((event.clientX - bounds.left) / Math.max(1, bounds.width)) * (field.width - 1),
      y: ((event.clientY - bounds.top) / Math.max(1, bounds.height)) * (field.height - 1),
    };
  }

  function injectPoint(x, y) {
    const strength = Number(strengthInput.value);
    field.inject(x, y, strength, 2.2);
  }

  function startPointer(event) {
    const point = pointToGrid(event);
    if (!pointerTracker.start(event.pointerId, point)) return;
    canvas.setPointerCapture?.(event.pointerId);
    setStatus('Surface disturbed');
    event.preventDefault();
  }

  function movePointer(event) {
    const point = pointToGrid(event);
    if (!pointerTracker.move(event.pointerId, point)) return;
    event.preventDefault();
  }

  function endPointer(event) {
    if (!pointerTracker.end(event.pointerId)) return;
    setStatus(isPaused() ? 'Paused' : 'Ready');
  }

  function cancelPointer(event) {
    if (!pointerTracker.cancel(event.pointerId)) return;
    setStatus(isPaused() ? 'Paused' : 'Ready');
  }

  function clearSurface() {
    field.clear();
    setStatus('Surface cleared');
    render();
  }

  function setPreset(name) {
    const preset = getPreset(name);
    if (!preset) return;
    viscosityInput.value = String(preset.viscosity);
    strengthInput.value = String(preset.strength);
    colormapInput.value = preset.colormap;
    field.setViscosity(preset.viscosity);
    palette = createPalette(preset.colormap);
    updateLabels();
    clearSurface();
    setStatus(`${name[0].toUpperCase()}${name.slice(1)} preset`);
  }

  function togglePause() {
    manuallyPaused = !manuallyPaused;
    pauseButton.setAttribute('aria-pressed', String(manuallyPaused));
    pauseButton.textContent = manuallyPaused ? 'Resume' : 'Pause';
    setStatus(manuallyPaused ? 'Paused' : (hiddenPaused ? 'Paused while hidden' : 'Ready'));
    if (!manuallyPaused && !hiddenPaused) schedule();
  }

  viscosityInput.addEventListener('input', () => {
    field.setViscosity(viscosityInput.value);
    updateLabels();
  });
  strengthInput.addEventListener('input', updateLabels);
  colormapInput.addEventListener('change', () => {
    palette = createPalette(colormapInput.value);
    render();
  });
  clearButton.addEventListener('click', clearSurface);
  pauseButton.addEventListener('click', togglePause);
  document.querySelectorAll('[data-preset]').forEach((button) => {
    button.addEventListener('click', () => setPreset(button.dataset.preset));
  });
  canvas.addEventListener('pointerdown', startPointer, { passive: false });
  canvas.addEventListener('pointermove', movePointer, { passive: false });
  canvas.addEventListener('pointerup', endPointer);
  canvas.addEventListener('pointercancel', cancelPointer);
  canvas.addEventListener('lostpointercapture', (event) => { pointerTracker.end(event.pointerId); });
  window.addEventListener('resize', () => { resizePending = true; schedule(); }, { passive: true });
  document.addEventListener('visibilitychange', () => {
    hiddenPaused = document.hidden;
    if (hiddenPaused) {
      setStatus('Paused while hidden');
    } else {
      resizePending = true;
      setStatus(manuallyPaused ? 'Paused' : 'Ready');
      schedule();
    }
  });
  window.addEventListener('keydown', (event) => {
    const tagName = event.target?.tagName;
    if (tagName === 'INPUT' || tagName === 'SELECT' || tagName === 'TEXTAREA' ||
        tagName === 'BUTTON' || event.target?.isContentEditable) return;
    const key = event.key.toLowerCase();
    if (key === 'c') clearSurface();
    else if (key === 'p' || event.key === ' ') { event.preventDefault(); togglePause(); }
    else if (key === 'r') setPreset('pulse');
    else if (/^[1-5]$/.test(key)) {
      const mapName = COLORMAP_NAMES[Number(key) - 1];
      if (mapName) {
        colormapInput.value = mapName;
        palette = createPalette(mapName);
        render();
        setStatus(`${mapName[0].toUpperCase()}${mapName.slice(1)} colormap`);
      }
    }
  });

  updateLabels();
  pointerTracker = new PointerTracker(injectPoint);
  resize();
  render();
  schedule();
}
