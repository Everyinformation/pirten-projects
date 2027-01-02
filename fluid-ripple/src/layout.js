function finiteDimension(value) {
  const number = Number(value);
  return Number.isFinite(number) ? Math.max(0, number) : 0;
}

/** Return canvas pixels and simulation dimensions for a CSS viewport. */
export function getCanvasLayout(cssWidth, cssHeight, devicePixelRatio = 1, maxCells = 44000) {
  const width = finiteDimension(cssWidth);
  const height = finiteDimension(cssHeight);
  const safeDpr = Number(devicePixelRatio);
  const dpr = Math.min(2, Math.max(1, Number.isFinite(safeDpr) ? safeDpr : 1));
  const pixelWidth = Math.max(1, Math.round(width * dpr));
  const pixelHeight = Math.max(1, Math.round(height * dpr));
  const targetWidth = Math.min(280, Math.max(72, Math.round(width / 4)));
  const targetHeight = Math.min(180, Math.max(48, Math.round(height / 4)));
  const cellLimit = Math.max(768, Math.floor(Number.isFinite(Number(maxCells)) ? Number(maxCells) : 44000));
  const scale = Math.min(1, Math.sqrt(cellLimit / (targetWidth * targetHeight)));
  let simWidth = Math.max(32, Math.floor(targetWidth * scale));
  let simHeight = Math.max(24, Math.floor(targetHeight * scale));
  while (simWidth * simHeight > cellLimit && simWidth > 32) simWidth -= 1;
  while (simWidth * simHeight > cellLimit && simHeight > 24) simHeight -= 1;
  return { dpr, pixelWidth, pixelHeight, simWidth, simHeight, cells: simWidth * simHeight };
}
