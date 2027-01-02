import test from 'node:test';
import assert from 'node:assert/strict';
import { PointerTracker, interpolatePointerSegment } from '../src/pointer.js';

test('interpolates a long segment and rejects invalid points', () => {
  const points = [];
  const count = interpolatePointerSegment({ x: 0, y: 0 }, { x: 5, y: 0 }, (x, y) => points.push([x, y]), 2);
  assert.equal(count, 3);
  assert.equal(points.length, 3);
  assert.ok(Math.abs(points[0][0] - 5 / 3) < 1e-12);
  assert.ok(Math.abs(points[1][0] - 10 / 3) < 1e-12);
  assert.deepEqual([points[0][1], points[1][1], points[2][1]], [0, 0, 0]);
  assert.equal(points[2][0], 5);
  assert.equal(interpolatePointerSegment({ x: 0, y: 0 }, { x: NaN, y: 1 }, () => {}), 0);
});

test('keeps multiple touch pointers independent through move and end', () => {
  const points = [];
  const tracker = new PointerTracker((x, y) => points.push([x, y]), 1);
  assert.equal(tracker.start(11, { x: 0, y: 0 }), true);
  assert.equal(tracker.start(22, { x: 10, y: 10 }), true);
  assert.equal(tracker.size, 2);
  assert.equal(tracker.move(11, { x: 2, y: 0 }), true);
  assert.equal(tracker.move(22, { x: 10, y: 12 }), true);
  assert.equal(tracker.end(11), true);
  assert.equal(tracker.move(11, { x: 4, y: 0 }), false);
  assert.equal(tracker.move(22, { x: 11, y: 12 }), true);
  assert.equal(tracker.size, 1);
  assert.equal(tracker.end(22), true);
  assert.equal(tracker.size, 0);
  assert.deepEqual(points.at(-1), [11, 12]);
});

test('cancel and clear remove active pointers without affecting other input', () => {
  const tracker = new PointerTracker(() => {});
  tracker.start(1, { x: 1, y: 1 });
  tracker.start(2, { x: 2, y: 2 });
  assert.equal(tracker.cancel(1), true);
  assert.equal(tracker.cancel(1), false);
  assert.equal(tracker.size, 1);
  tracker.clear();
  assert.equal(tracker.size, 0);
});
