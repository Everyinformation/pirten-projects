function validPointerId(pointerId) {
  return Number.isFinite(Number(pointerId));
}

function validPoint(point) {
  return point && Number.isFinite(Number(point.x)) && Number.isFinite(Number(point.y));
}

/**
 * Interpolate a pointer segment so fast drags cannot leave gaps in the field.
 * The callback is invoked with grid coordinates and no temporary point objects.
 */
export function interpolatePointerSegment(from, to, callback, spacing = 1.8) {
  if (!validPoint(to) || typeof callback !== 'function') return 0;
  const start = validPoint(from) ? from : to;
  const endX = Number(to.x);
  const endY = Number(to.y);
  const startX = Number(start.x);
  const startY = Number(start.y);
  const gap = Math.max(0.25, Number.isFinite(Number(spacing)) ? Math.abs(Number(spacing)) : 1.8);
  const distance = Math.hypot(endX - startX, endY - startY);
  const segments = Math.max(1, Math.ceil(distance / gap));
  for (let index = 1; index <= segments; index += 1) {
    const amount = index / segments;
    callback(startX + (endX - startX) * amount, startY + (endY - startY) * amount);
  }
  return segments;
}

/** Track independent mouse, touch, or pen pointers. */
export class PointerTracker {
  constructor(onPoint, spacing = 1.8) {
    this.onPoint = onPoint;
    this.spacing = spacing;
    this.active = new Map();
  }

  start(pointerId, point) {
    if (!validPointerId(pointerId) || !validPoint(point) || typeof this.onPoint !== 'function') return false;
    const current = { x: Number(point.x), y: Number(point.y) };
    this.active.set(pointerId, current);
    this.onPoint(current.x, current.y);
    return true;
  }

  move(pointerId, point) {
    const previous = this.active.get(pointerId);
    if (!previous || !validPoint(point)) return false;
    const current = { x: Number(point.x), y: Number(point.y) };
    interpolatePointerSegment(previous, current, this.onPoint, this.spacing);
    previous.x = current.x;
    previous.y = current.y;
    return true;
  }

  end(pointerId) {
    return this.active.delete(pointerId);
  }

  cancel(pointerId) {
    return this.active.delete(pointerId);
  }

  clear() {
    this.active.clear();
  }

  get size() {
    return this.active.size;
  }
}
