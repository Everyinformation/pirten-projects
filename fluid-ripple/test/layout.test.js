import test from 'node:test';
import assert from 'node:assert/strict';
import { getCanvasLayout } from '../src/layout.js';

test('layout clamps DPR, creates positive pixel dimensions, and honors the cell cap', () => {
  const layout = getCanvasLayout(3840, 2160, 4);
  assert.equal(layout.dpr, 2);
  assert.equal(layout.pixelWidth, 7680);
  assert.equal(layout.pixelHeight, 4320);
  assert.ok(layout.cells <= 44000);
  assert.ok(layout.simWidth >= 32 && layout.simHeight >= 24);
});

test('layout remains usable for invalid or tiny viewport values', () => {
  const layout = getCanvasLayout(NaN, -20, Infinity);
  assert.deepEqual(layout, {
    dpr: 1,
    pixelWidth: 1,
    pixelHeight: 1,
    simWidth: 72,
    simHeight: 48,
    cells: 3456,
  });
});

test('layout remaps proportionally as viewport dimensions change', () => {
  const small = getCanvasLayout(400, 300, 1);
  const large = getCanvasLayout(1200, 800, 1);
  assert.ok(large.simWidth > small.simWidth);
  assert.ok(large.simHeight > small.simHeight);
  assert.ok(large.cells <= 44000);
});
