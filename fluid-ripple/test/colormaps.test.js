import test from 'node:test';
import assert from 'node:assert/strict';
import {
  COLORMAP_NAMES,
  createPalette,
  sampleColormap,
  writePaletteColor,
} from '../src/colormaps.js';

function relativeLuminance(red, green, blue) {
  const linear = (channel) => {
    const value = channel / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue);
}

test('provides at least four deterministic colormaps', () => {
  assert.ok(COLORMAP_NAMES.length >= 4);
  for (const name of COLORMAP_NAMES) {
    assert.deepEqual(sampleColormap(name, 0.4), sampleColormap(name, 0.4));
  }
});

test('every colormap has useful endpoint and overall luminance contrast', () => {
  for (const name of COLORMAP_NAMES) {
    const palette = createPalette(name, 64);
    const firstLuminance = relativeLuminance(palette[0], palette[1], palette[2]);
    const lastOffset = palette.length - 3;
    const lastLuminance = relativeLuminance(palette[lastOffset], palette[lastOffset + 1], palette[lastOffset + 2]);
    let minimum = Infinity;
    let maximum = -Infinity;
    for (let offset = 0; offset < palette.length; offset += 3) {
      const luminance = relativeLuminance(palette[offset], palette[offset + 1], palette[offset + 2]);
      minimum = Math.min(minimum, luminance);
      maximum = Math.max(maximum, luminance);
    }
    assert.ok(Math.abs(firstLuminance - lastLuminance) > 0.05, `${name} endpoints are too similar`);
    assert.ok(maximum - minimum > 0.2, `${name} has insufficient luminance range`);
  }
});

test('palette has RGB bytes and clamps extreme values', () => {
  const palette = createPalette('sunset', 32);
  assert.equal(palette.length, 96);
  assert.ok(palette.every((value) => value >= 0 && value <= 255));
  assert.deepEqual(sampleColormap('unknown-map', Infinity), sampleColormap('ocean', 0));
});

test('palette writer maps signed heights without allocation', () => {
  const palette = createPalette('neon', 16);
  const output = new Uint8ClampedArray(8);
  writePaletteColor(palette, -100, 1, output, 1);
  assert.deepEqual(Array.from(output.slice(1, 4)), Array.from(palette.slice(0, 3)));
  writePaletteColor(palette, 100, 1, output, 4);
  assert.deepEqual(Array.from(output.slice(4, 7)), Array.from(palette.slice(-3)));
});

