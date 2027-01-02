const COLOR_MAPS = Object.freeze({
  ocean: (t) => [
    Math.round(8 + 26 * t),
    Math.round(24 + 150 * t),
    Math.round(58 + 195 * t),
  ],
  sunset: (t) => [
    Math.round(35 + 220 * t),
    Math.round(12 + 95 * t * t),
    Math.round(75 + 150 * (1 - t)),
  ],
  neon: (t) => [
    Math.round(16 + 232 * Math.max(0, Math.sin(Math.PI * t))),
    Math.round(10 + 220 * t),
    Math.round(80 + 170 * (1 - t)),
  ],
  aurora: (t) => [
    Math.round(8 + 100 * t),
    Math.round(35 + 215 * t),
    Math.round(72 + 165 * (1 - t)),
  ],
  ember: (t) => [
    Math.round(28 + 227 * t),
    Math.round(12 + 130 * t * t),
    Math.round(8 + 42 * t),
  ],
});

export const COLORMAP_NAMES = Object.freeze(Object.keys(COLOR_MAPS));

function clampUnit(value) {
  return Math.min(1, Math.max(0, value));
}

function finiteOr(value, fallback) {
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback;
}

function mapValue(value, scale = 1) {
  const safeScale = Math.max(0.0001, Math.abs(finiteOr(scale, 1)));
  const safeValue = finiteOr(value, 0);
  return clampUnit(0.5 + safeValue / (safeScale * 2));
}

export function resolveColormap(name) {
  return COLOR_MAPS[name] ?? COLOR_MAPS.ocean;
}

export function sampleColormap(name, value, scale = 1) {
  const color = resolveColormap(name)(mapValue(value, scale));
  return color.map((channel) => Math.min(255, Math.max(0, channel)));
}

/** Build a reusable RGB palette so rendering never allocates per pixel. */
export function createPalette(name = 'ocean', size = 256) {
  const length = Math.max(2, Math.floor(finiteOr(size, 256)));
  const palette = new Uint8Array(length * 3);
  const colorMap = resolveColormap(name);
  for (let index = 0; index < length; index += 1) {
    const color = colorMap(index / (length - 1));
    const offset = index * 3;
    palette[offset] = Math.min(255, Math.max(0, color[0]));
    palette[offset + 1] = Math.min(255, Math.max(0, color[1]));
    palette[offset + 2] = Math.min(255, Math.max(0, color[2]));
  }
  return palette;
}

export function writePaletteColor(palette, value, scale, output, offset) {
  if (!(palette instanceof Uint8Array || palette instanceof Uint8ClampedArray) ||
      !output || offset < 0 || offset + 2 >= output.length) return;
  const colorCount = Math.max(1, Math.floor(palette.length / 3));
  const index = Math.min(colorCount - 1, Math.max(0, Math.round(mapValue(value, scale) * (colorCount - 1))));
  const source = index * 3;
  output[offset] = palette[source];
  output[offset + 1] = palette[source + 1];
  output[offset + 2] = palette[source + 2];
}

export { COLOR_MAPS };
