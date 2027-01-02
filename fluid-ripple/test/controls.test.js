import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { COLORMAP_NAMES } from '../src/colormaps.js';
import { CONTROL_RANGES, getPreset, PRESETS, clampControlValue } from '../src/controls.js';

test('all presets use values inside the published control ranges', () => {
  for (const [name, preset] of Object.entries(PRESETS)) {
    assert.ok(preset.viscosity >= CONTROL_RANGES.viscosity.min && preset.viscosity <= CONTROL_RANGES.viscosity.max, name);
    assert.ok(preset.strength >= CONTROL_RANGES.strength.min && preset.strength <= CONTROL_RANGES.strength.max, name);
    assert.ok(COLORMAP_NAMES.includes(preset.colormap), `${name} colormap`);
    assert.deepEqual(getPreset(name), preset);
  }
  assert.equal(getPreset('missing'), null);
});

test('control values clamp safely at both ends', () => {
  assert.equal(clampControlValue('viscosity', -10), 0);
  assert.equal(clampControlValue('viscosity', 10), 0.12);
  assert.equal(clampControlValue('strength', 'bad'), 0.2);
  assert.equal(clampControlValue('unknown', 2), 0);
});

test('HTML ranges and app listeners expose every required control', async () => {
  const html = await readFile(new URL('../index.html', import.meta.url), 'utf8');
  const app = await readFile(new URL('../src/app.js', import.meta.url), 'utf8');
  assert.match(html, /id="viscosity" type="range" min="0" max="0\.12" step="0\.001"/);
  assert.match(html, /id="strength" type="range" min="0\.2" max="4" step="0\.1"/);
  for (const name of COLORMAP_NAMES) assert.match(html, new RegExp(`value="${name}"`));
  for (const pattern of [
    /viscosityInput\.addEventListener\('input'/,
    /strengthInput\.addEventListener\('input'/,
    /colormapInput\.addEventListener\('change'/,
    /clearButton\.addEventListener\('click'/,
    /pauseButton\.addEventListener\('click'/,
    /querySelectorAll\('\[data-preset\]'\)/,
  ]) assert.match(app, pattern);
});
