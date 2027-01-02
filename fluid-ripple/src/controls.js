export const CONTROL_RANGES = Object.freeze({
  viscosity: Object.freeze({ min: 0, max: 0.12, step: 0.001 }),
  strength: Object.freeze({ min: 0.2, max: 4, step: 0.1 }),
});

export const PRESETS = Object.freeze({
  gentle: Object.freeze({ viscosity: 0.045, strength: 1.1, colormap: 'ocean' }),
  pulse: Object.freeze({ viscosity: 0.018, strength: 2.1, colormap: 'aurora' }),
  storm: Object.freeze({ viscosity: 0.008, strength: 3.4, colormap: 'neon' }),
});

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function clampControlValue(name, value) {
  const range = CONTROL_RANGES[name];
  const number = Number(value);
  if (!range || !Number.isFinite(number)) return range ? range.min : 0;
  return clamp(number, range.min, range.max);
}

export function getPreset(name) {
  return PRESETS[name] ?? null;
}
