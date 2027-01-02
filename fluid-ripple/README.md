# Fluid Ripple Studio

Fluid Ripple Studio is a self-contained interactive wave surface. It uses a small deterministic height field to create expanding, decaying ripples from mouse, touch, and pen input. The page has no third-party libraries, remote assets, or network dependencies.

## Usage

Open `index.html` in a modern browser. A local static server is useful when a browser blocks ES modules from `file://` URLs, for example:

```sh
python3 -m http.server 8000
```

Then visit `http://localhost:8000/` and drag across the canvas. The controls change damping through viscosity, disturbance strength, and the color palette. Gentle, Pulse, and Storm presets set a coordinated starting state. Clear Surface removes all wave state.

Keyboard shortcuts are `C` to clear, `P` or Space to pause and resume, `R` to restore the Pulse preset, and `1` through `5` to select a colormap. The surface pauses when its document is hidden and resumes when it becomes visible again.

## Architecture

- `src/wave.js` contains the deterministic `WaveField` core. Three `Float32Array` buffers hold the current, previous, and next states. `step`, `inject`, `clear`, `resize`, and `valueAt` are independent of the DOM and can be used from Node.
- `src/colormaps.js` contains five authored colormaps, palette construction, signed-height normalization, and an RGB palette writer.
- `src/pointer.js` tracks independent pointer IDs for mouse, touch, and pen input. It interpolates fast drag segments and handles pointer release or cancellation without mixing touches.
- `src/layout.js` calculates device-pixel-ratio canvas dimensions and a capped simulation grid without depending on browser globals.
- `src/controls.js` defines the published slider ranges and preset values used by the page.
- `src/app.js` owns browser behavior. It maps pointer coordinates into grid coordinates, uses the pointer tracker, advances the field in `requestAnimationFrame`, renders through a reusable low-resolution `ImageData`, and scales that image to the device-pixel-ratio canvas.
- `styles.css` provides the full-screen layout, translucent control panel, focus states, safe-area handling, and a compact mobile layout.
- `index.html` supplies semantic labels, keyboard-focusable controls, status announcements, and the canvas entry point.

The simulation grid is capped at 44,000 cells and the device pixel ratio is capped at 2. This keeps continuous pointer interaction responsive on large and high-density displays. Rendering allocates image buffers only when the viewport or grid size changes. Each animation frame reuses those buffers.

## Tests and checks

Run the deterministic Node tests with:

```sh
npm test
```

The browser modules can be syntax-checked without a browser:

```sh
node --check src/app.js
node --check src/wave.js
node --check src/colormaps.js
node --check src/pointer.js
node --check src/layout.js
node --check src/controls.js
```

The tests cover typed-array construction, bounded and deterministic injection, viscosity extremes, long-run energy decay, finite wave stepping, clear and resize remapping, colormap availability and contrast, signed-height mapping, RGB writes, multi-pointer interpolation and cancellation, DPR and grid sizing, preset bounds, and control listener wiring.
