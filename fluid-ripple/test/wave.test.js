import test from 'node:test';
import assert from 'node:assert/strict';
import { WaveField, createWaveField } from '../src/wave.js';

function waveEnergy(field) {
  let total = 0;
  for (let index = 0; index < field.size; index += 1) {
    total += field.current[index] ** 2 + field.previous[index] ** 2;
  }
  return total;
}

test('creates typed buffers and clamps dimensions', () => {
  const field = createWaveField(0, -4);
  assert.equal(field.width, 2);
  assert.equal(field.height, 2);
  assert.ok(field.current instanceof Float32Array);
  assert.equal(field.current.length, 4);
});

test('injection is deterministic, bounded, and produces a wave', () => {
  const first = new WaveField(24, 16, { viscosity: 0.02 });
  const second = new WaveField(24, 16, { viscosity: 0.02 });
  assert.equal(first.inject(12, 8, 3, 2), second.inject(12, 8, 3, 2));
  assert.deepEqual(Array.from(first.current), Array.from(second.current));
  const before = first.valueAt(12, 8);
  first.step();
  assert.notEqual(first.valueAt(12, 8), before);
  assert.equal(first.inject(-100, 100, 1, 2) > 0, true);
  assert.equal(first.current.some(Number.isNaN), false);
});

test('viscosity is clamped and higher viscosity decays energy faster', () => {
  const low = new WaveField(30, 30, { viscosity: -1 });
  const high = new WaveField(30, 30, { viscosity: 2 });
  assert.equal(low.viscosity, 0);
  assert.equal(high.viscosity, 1);
  low.inject(15, 15, 2, 1);
  high.inject(15, 15, 2, 1);
  low.step();
  high.step();
  const lowEnergy = low.current.reduce((sum, value) => sum + Math.abs(value), 0);
  const highEnergy = high.current.reduce((sum, value) => sum + Math.abs(value), 0);
  assert.ok(lowEnergy > highEnergy);
});

test('clear removes all state and resize retains finite values', () => {
  const field = new WaveField(10, 8);
  field.inject(2, 3, 5, 2);
  field.step(2);
  field.resize(19, 13);
  assert.equal(field.current.length, 247);
  assert.equal(field.current.some((value) => !Number.isFinite(value)), false);
  field.clear();
  assert.equal(field.current.some((value) => value !== 0), false);
  assert.equal(field.previous.some((value) => value !== 0), false);
});

test('step count handles invalid values without creating NaN', () => {
  const field = new WaveField(8, 8);
  field.inject(4, 4, 1, 2);
  field.step(NaN).step(-2);
  assert.equal(field.current.some((value) => !Number.isFinite(value)), false);
});

test('zero-radius injection is a finite point disturbance and invalid inputs are ignored', () => {
  const field = new WaveField(6, 6);
  assert.equal(field.inject(2.2, 3.7, 4, 0), 1);
  assert.equal(field.valueAt(2, 4), 4);
  assert.equal(field.inject(NaN, 2, 1, 1), 0);
  assert.equal(field.inject(2, Infinity, 1, 1), 0);
  assert.equal(field.inject(2, 2, Infinity, 1), 0);
  assert.equal(field.current.some((value) => !Number.isFinite(value)), false);
});

test('long-running edge fields stay finite', () => {
  for (const viscosity of [0, 0.12, 1]) {
    const field = new WaveField(18, 14, { viscosity });
    field.inject(0, 0, 3, 1.5);
    for (let iteration = 0; iteration < 250; iteration += 1) field.step();
    assert.equal(field.current.some((value) => !Number.isFinite(value)), false);
  }
});

test('viscous waves remain bounded and lose energy over a long run', () => {
  const field = new WaveField(48, 36, { viscosity: 0.018 });
  field.inject(24, 18, 3, 2);
  const initialEnergy = waveEnergy(field);
  let peakEnergy = initialEnergy;
  for (let iteration = 0; iteration < 1200; iteration += 1) {
    field.step();
    peakEnergy = Math.max(peakEnergy, waveEnergy(field));
  }
  const finalEnergy = waveEnergy(field);
  assert.ok(Number.isFinite(peakEnergy));
  assert.ok(peakEnergy < initialEnergy * 25, `unstable peak energy ${peakEnergy}`);
  assert.ok(finalEnergy < initialEnergy * 1e-5, `energy did not decay: ${finalEnergy}`);
  assert.equal(field.current.some((value) => !Number.isFinite(value)), false);
});

test('resize remaps corners and center while retaining both wave states', () => {
  const field = new WaveField(3, 3);
  field.current.set([1, 0, 2, 0, 5, 0, 3, 0, 4]);
  field.previous.set([11, 0, 12, 0, 15, 0, 13, 0, 14]);
  field.resize(5, 5);
  assert.equal(field.valueAt(0, 0), 1);
  assert.equal(field.valueAt(4, 0), 2);
  assert.equal(field.valueAt(2, 2), 5);
  assert.equal(field.valueAt(0, 4), 3);
  assert.equal(field.valueAt(4, 4), 4);
  assert.equal(field.previous[0], 11);
  assert.equal(field.previous[24], 14);
  field.resize(2, 2);
  assert.deepEqual(Array.from(field.current), [1, 2, 3, 4]);
});
