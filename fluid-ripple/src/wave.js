const MIN_DIMENSION = 2;

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function dimension(value) {
  const number = Number(value);
  return Number.isFinite(number) ? Math.max(MIN_DIMENSION, Math.floor(number)) : MIN_DIMENSION;
}

function finiteOr(value, fallback) {
  const number = Number(value);
  return Number.isFinite(number) ? number : fallback;
}

/**
 * A deterministic, allocation-free-per-step two-dimensional wave field.
 * The current and previous buffers are swapped after each integration step.
 */
export class WaveField {
  constructor(width, height, options = {}) {
    this.width = dimension(width);
    this.height = dimension(height);
    this.size = this.width * this.height;
    this.current = new Float32Array(this.size);
    this.previous = new Float32Array(this.size);
    this.next = new Float32Array(this.size);
    this.setViscosity(options.viscosity ?? 0.018);
  }

  setViscosity(value) {
    this.viscosity = clamp(finiteOr(value, 0.018), 0, 1);
    this.damping = 1 - this.viscosity;
    return this.viscosity;
  }

  /** Advance the wave equation by one or more deterministic steps. */
  step(iterations = 1) {
    const count = Math.max(0, Math.floor(finiteOr(iterations, 1)));
    const width = this.width;
    const height = this.height;
    const damping = this.damping;
    for (let iteration = 0; iteration < count; iteration += 1) {
      const current = this.current;
      const previous = this.previous;
      const next = this.next;
      next.fill(0);
      for (let y = 1; y < height - 1; y += 1) {
        const row = y * width;
        for (let x = 1; x < width - 1; x += 1) {
          const index = row + x;
          const neighbours = current[index - 1] + current[index + 1] +
            current[index - width] + current[index + width];
          next[index] = (neighbours * 0.5 - previous[index]) * damping;
        }
      }
      this.current = next;
      this.previous = current;
      this.next = previous;
    }
    return this;
  }

  /** Add a soft circular disturbance in simulation-grid coordinates. */
  inject(x, y, amount = 1, radius = 2.5) {
    const centerX = finiteOr(x, NaN);
    const centerY = finiteOr(y, NaN);
    const strength = Number(amount);
    const radiusValue = Number(radius);
    const spread = Math.abs(radiusValue);
    if (!Number.isFinite(centerX) || !Number.isFinite(centerY) ||
        !Number.isFinite(strength) || !Number.isFinite(radiusValue)) {
      return 0;
    }
    const clampedX = clamp(centerX, 0, this.width - 1);
    const clampedY = clamp(centerY, 0, this.height - 1);
    if (spread === 0) {
      const index = Math.round(clampedY) * this.width + Math.round(clampedX);
      this.current[index] += strength;
      return 1;
    }
    const radiusSquared = spread * spread;
    const reach = Math.max(1, Math.ceil(spread * 2.5));
    const minX = Math.max(0, Math.floor(clampedX - reach));
    const maxX = Math.min(this.width - 1, Math.ceil(clampedX + reach));
    const minY = Math.max(0, Math.floor(clampedY - reach));
    const maxY = Math.min(this.height - 1, Math.ceil(clampedY + reach));
    let changed = 0;
    for (let gridY = minY; gridY <= maxY; gridY += 1) {
      const dy = gridY - clampedY;
      const row = gridY * this.width;
      for (let gridX = minX; gridX <= maxX; gridX += 1) {
        const dx = gridX - clampedX;
        const falloff = Math.exp(-(dx * dx + dy * dy) / (2 * radiusSquared));
        this.current[row + gridX] += strength * falloff;
        changed += 1;
      }
    }
    return changed;
  }

  clear() {
    this.current.fill(0);
    this.previous.fill(0);
    this.next.fill(0);
    return this;
  }

  /** Resize while retaining the nearest values from the old field. */
  resize(width, height) {
    const nextWidth = dimension(width);
    const nextHeight = dimension(height);
    if (nextWidth === this.width && nextHeight === this.height) return this;
    const oldWidth = this.width;
    const oldHeight = this.height;
    const oldCurrent = this.current;
    const oldPrevious = this.previous;
    this.width = nextWidth;
    this.height = nextHeight;
    this.size = nextWidth * nextHeight;
    this.current = new Float32Array(this.size);
    this.previous = new Float32Array(this.size);
    this.next = new Float32Array(this.size);
    for (let y = 0; y < nextHeight; y += 1) {
      const sourceY = Math.min(oldHeight - 1, Math.round(y * (oldHeight - 1) / Math.max(1, nextHeight - 1)));
      for (let x = 0; x < nextWidth; x += 1) {
        const sourceX = Math.min(oldWidth - 1, Math.round(x * (oldWidth - 1) / Math.max(1, nextWidth - 1)));
        const targetIndex = y * nextWidth + x;
        const sourceIndex = sourceY * oldWidth + sourceX;
        this.current[targetIndex] = oldCurrent[sourceIndex];
        this.previous[targetIndex] = oldPrevious[sourceIndex];
      }
    }
    return this;
  }

  valueAt(x, y) {
    const gridX = Math.floor(finiteOr(x, -1));
    const gridY = Math.floor(finiteOr(y, -1));
    if (gridX < 0 || gridX >= this.width || gridY < 0 || gridY >= this.height) return 0;
    return this.current[gridY * this.width + gridX];
  }
}

export function createWaveField(width, height, options) {
  return new WaveField(width, height, options);
}

export { clamp };
