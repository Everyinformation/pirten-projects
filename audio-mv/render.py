#!/usr/bin/env python3
"""Deterministic NumPy/Pillow renderer for the coded music video."""
from __future__ import annotations
import argparse
import json
import subprocess
from pathlib import Path
from typing import Iterable
import numpy as np
from PIL import Image, ImageDraw

WIDTH, HEIGHT, FPS = 960, 540, 24
SEED = 2027

PALETTES = [
    ((5, 8, 33), (18, 96, 150), (180, 240, 255)),
    ((4, 22, 35), (18, 151, 143), (180, 255, 225)),
    ((19, 5, 47), (154, 33, 167), (255, 145, 53)),
    ((7, 14, 48), (25, 124, 159), (200, 225, 255)),
    ((29, 5, 52), (185, 40, 119), (255, 180, 62)),
    ((5, 13, 39), (50, 92, 157), (160, 220, 255)),
    ((35, 4, 48), (220, 43, 145), (255, 195, 80)),
]


def _mix(a: np.ndarray, b: np.ndarray, amount: float) -> np.ndarray:
    return a * (1.0 - amount) + b * amount


class Renderer:
    def __init__(self, analysis_path: str | Path = 'analysis.json', width: int = WIDTH, height: int = HEIGHT):
        self.analysis = json.loads(Path(analysis_path).read_text(encoding='utf-8'))
        self.width, self.height = width, height
        self.duration = float(self.analysis['source']['duration'])
        self.bpm = float(self.analysis['bpm'])
        self.times = np.asarray(self.analysis['rms_envelope']['times'], dtype=np.float64)
        self.env = np.asarray(self.analysis['rms_envelope']['values'], dtype=np.float32)
        self.low = np.asarray(self.analysis['bands']['low']['values'], dtype=np.float32)
        self.mid = np.asarray(self.analysis['bands']['mid']['values'], dtype=np.float32)
        self.high = np.asarray(self.analysis['bands']['high']['values'], dtype=np.float32)
        self.onset_times = np.asarray(self.analysis['onsets']['times'], dtype=np.float64)
        self.onset_strengths = np.asarray(self.analysis['onsets']['strengths'], dtype=np.float32)
        self.segments = self.analysis['segments']
        yy, xx = np.mgrid[0:height, 0:width]
        self.xx = (xx.astype(np.float32) - width * 0.5) / (height * 0.5)
        self.yy = (yy.astype(np.float32) - height * 0.5) / (height * 0.5)
        self.rr = np.sqrt(self.xx * self.xx + self.yy * self.yy)
        rng = np.random.default_rng(SEED)
        self.star_xy = rng.uniform(-1.25, 1.25, (180, 2)).astype(np.float32)
        self.star_phase = rng.uniform(0, 2 * np.pi, 180).astype(np.float32)
        self.star_size = rng.uniform(0.4, 2.2, 180).astype(np.float32)
        self.particle_xy = rng.normal(0, 0.35, (120, 2)).astype(np.float32)
        self.particle_angle = rng.uniform(0, 2 * np.pi, 120).astype(np.float32)
        self.particle_radius = rng.uniform(0.15, 1.0, 120).astype(np.float32)

    def features(self, t: float) -> dict[str, float | int]:
        t = float(np.clip(t, 0.0, self.duration))
        env = float(np.interp(t, self.times, self.env))
        low = float(np.interp(t, self.times, self.low))
        mid = float(np.interp(t, self.times, self.mid))
        high = float(np.interp(t, self.times, self.high))
        # Segment interpolation in a short window makes palette changes smooth.
        idx = len(self.segments) - 1
        for i, seg in enumerate(self.segments):
            if t < float(seg['end']):
                idx = i
                break
        blend = 0.0
        if idx < len(self.segments) - 1:
            boundary = float(self.segments[idx]['end'])
            blend = float(np.clip((t - (boundary - 0.75)) / 1.5, 0.0, 1.0))
        onset = 0.0
        if self.onset_times.size:
            distance = np.abs(self.onset_times - t)
            j = int(np.argmin(distance))
            dt = float(distance[j])
            if dt < 0.22:
                onset = float(self.onset_strengths[j]) * max(0.0, 1.0 - dt / 0.22)
        beat_phase = (t * self.bpm / 60.0) % 1.0
        pulse = 0.5 + 0.5 * np.cos(2 * np.pi * beat_phase)
        return {'env': env, 'low': low, 'mid': mid, 'high': high, 'onset': onset, 'pulse': pulse, 'segment': idx, 'blend': blend}

    @staticmethod
    def body_radius(low: float, pulse: float = 0.0, onset: float = 0.0) -> float:
        """Normalized central body radius, monotone in low-frequency energy."""
        return 0.075 + 0.13 * float(np.clip(low, 0.0, 1.0)) + 0.025 * float(np.clip(pulse, 0.0, 1.0)) + 0.10 * float(np.clip(onset, 0.0, 1.0))

    @staticmethod
    def bar_extension(mid: float, high: float, harmonic: float) -> float:
        """Normalized radial-bar extension, monotone in mid-band energy."""
        return (0.12 + 0.34 * float(np.clip(mid, 0.0, 1.0)) + 0.10 * float(np.clip(high, 0.0, 1.0))) * float(np.clip(harmonic, 0.0, 1.0))

    def _palette(self, idx: int, blend: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        p = [np.asarray(c, dtype=np.float32) / 255.0 for c in PALETTES[idx % len(PALETTES)]]
        if blend > 0 and idx + 1 < len(PALETTES):
            q = [np.asarray(c, dtype=np.float32) / 255.0 for c in PALETTES[(idx + 1) % len(PALETTES)]]
            p = [_mix(a, b, blend) for a, b in zip(p, q)]
        return p[0], p[1], p[2]

    def _draw_line(self, image: np.ndarray, points: np.ndarray, color: np.ndarray, alpha: float, width: int = 1) -> None:
        # Pillow line drawing is used for crisp vector accents after NumPy composition.
        layer = Image.fromarray(np.uint8(np.clip(image * 255, 0, 255)), 'RGB')
        draw = ImageDraw.Draw(layer)
        pts = [(int(x), int(y)) for x, y in points]
        if len(pts) > 1:
            draw.line(pts, fill=tuple(np.uint8(np.clip(color * 255, 0, 255))), width=max(1, width), joint='curve')
        image[:] = np.asarray(layer).astype(np.float32) / 255.0

    def frame_array(self, t: float) -> np.ndarray:
        f = self.features(t)
        bg, accent, bright = self._palette(int(f['segment']), float(f['blend']))
        env, low, mid, high, onset, pulse = (float(f[k]) for k in ('env', 'low', 'mid', 'high', 'onset', 'pulse'))
        # Background radial field and subtle scanline texture.
        radial = np.exp(-1.9 * self.rr * self.rr)
        halo = np.exp(-((self.rr - (0.18 + 0.16 * low)) / 0.16) ** 2)
        arr = bg[None, None, :] * (0.75 + 0.16 * env) + accent[None, None, :] * (0.18 * radial[..., None] + 0.14 * halo[..., None])
        arr += bright[None, None, :] * (0.035 * high * (0.5 + 0.5 * np.sin(2 * np.pi * (self.yy + t * 0.04))))[..., None]
        # Stable stars, with high-frequency brightness modulation.
        star_brightness = (0.25 + 0.75 * high) * (0.45 + 0.55 * np.sin(self.star_phase + t * (0.8 + self.star_size)))
        sx = (self.star_xy[:, 0] * 0.5 + 0.5) * self.width
        sy = (self.star_xy[:, 1] * 0.5 + 0.5) * self.height
        for x, y, size, sb in zip(sx, sy, self.star_size, star_brightness):
            if sb <= 0.15 or x < 0 or x >= self.width or y < 0 or y >= self.height:
                continue
            ix, iy = int(x), int(y)
            r = max(1, int(size * (0.7 + high)))
            y0, y1 = max(0, iy-r), min(self.height, iy+r+1)
            x0, x1 = max(0, ix-r), min(self.width, ix+r+1)
            arr[y0:y1, x0:x1] += bright * (0.018 * float(sb))
        # Choose scene geometry by segment.
        seg = int(f['segment'])
        cx, cy = self.width * 0.5, self.height * 0.5
        theta = t * self.bpm / 60.0 * 2 * np.pi
        radius = 0.17 + 0.28 * low + 0.06 * pulse
        if seg in (0, 1, 3, 5):
            # Rings and geometric orbit lines.
            for k in range(3 + (seg == 3)):
                r = radius + 0.11 * k + 0.025 * np.sin(theta * (k + 1))
                ring = np.abs(self.rr - r)
                glow = np.exp(-(ring / (0.006 + 0.008 * high)) ** 2) * (0.16 + 0.16 * env)
                arr += bright[None, None, :] * glow[..., None]
            # Bridge gets a perspective tunnel grid.
            if seg == 5:
                lines = np.abs(np.sin((self.xx * 4.0 + theta * 0.05) * np.pi))
                arr += accent[None, None, :] * ((1.0 - lines) ** 18 * 0.10 * (0.3 + high))[..., None]
        elif seg in (2, 4, 6):
            # Radial frequency bars. Each bar height is driven by mid energy and a deterministic harmonic profile.
            nbar = 72 if seg != 6 else 96
            angles = np.linspace(0, 2 * np.pi, nbar, endpoint=False) + theta * 0.08
            harmonic = 0.45 + 0.55 * np.abs(np.sin(np.arange(nbar) * 2.37 + theta * 0.7))
            lengths = radius + np.asarray([self.bar_extension(mid, high, h) for h in harmonic], dtype=np.float32)
            layer = Image.fromarray(np.uint8(np.clip(arr * 255, 0, 255)), 'RGB')
            draw = ImageDraw.Draw(layer)
            for angle, length in zip(angles, lengths):
                x0, y0 = cx + np.cos(angle) * radius * self.height * 0.5, cy + np.sin(angle) * radius * self.height * 0.5
                x1, y1 = cx + np.cos(angle) * length * self.height * 0.5, cy + np.sin(angle) * length * self.height * 0.5
                col = _mix(accent, bright, 0.35 + 0.35 * (np.sin(angle) * 0.5 + 0.5))
                draw.line((int(x0), int(y0), int(x1), int(y1)), fill=tuple(np.uint8(np.clip(col * 255, 0, 255))), width=2 if seg == 6 else 1)
            arr = np.asarray(layer).astype(np.float32) / 255.0
        # Central low-frequency body, always present as the anchor.
        body_r = self.body_radius(low, pulse, onset) * self.height
        body = np.exp(-((self.rr * self.height - body_r) / (8.0 + 12.0 * low)) ** 2)
        core = np.exp(-((self.rr * self.height) / max(1.0, body_r * 0.8)) ** 2)
        arr += bright[None, None, :] * (0.45 * core + 0.35 * body)[..., None]
        # Onsets add a short, time-localized shock ring and radial sparks.
        shock_r = body_r / self.height + 0.24 * onset
        shock = np.exp(-((self.rr - shock_r) / 0.014) ** 2) * onset
        arr += np.asarray([1.0, 0.88, 0.62], dtype=np.float32)[None, None, :] * (0.55 * shock)[..., None]
        if onset > 0.05:
            p = (self.particle_radius + 0.45 * onset) * self.height * 0.45
            ang = self.particle_angle + theta * 0.2
            px = cx + np.cos(ang) * p
            py = cy + np.sin(ang) * p
            layer = Image.fromarray(np.uint8(np.clip(arr * 255, 0, 255)), 'RGB')
            draw = ImageDraw.Draw(layer)
            for x, y, r in zip(px, py, 1.0 + 2.5 * onset * (0.5 + self.particle_radius)):
                draw.ellipse((int(x-r), int(y-r), int(x+r), int(y+r)), fill=(255, 220, 130))
            arr = np.asarray(layer).astype(np.float32) / 255.0
        # Gentle beat vignette and clipped output.
        arr *= 0.82 + 0.20 * env + 0.07 * pulse
        vignette = np.clip(1.12 - 0.28 * self.rr * self.rr, 0.72, 1.0)
        arr *= vignette[..., None]
        return np.uint8(np.clip(arr * 255.0, 0, 255))

    def render_video(self, output: str | Path, start: float = 0.0, end: float | None = None, fps: int = FPS) -> None:
        end = self.duration if end is None else min(float(end), self.duration)
        start = max(0.0, float(start))
        frames = max(0, int(np.ceil((end - start) * fps)))
        cmd = ['ffmpeg', '-y', '-f', 'rawvideo', '-vcodec', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{self.width}x{self.height}', '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(output)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None
        try:
            for i in range(frames):
                t = start + i / fps
                proc.stdin.write(self.frame_array(t).tobytes())
            proc.stdin.close()
            stderr = proc.stderr.read().decode('utf-8', errors='replace') if proc.stderr else ''
            code = proc.wait()
        except Exception:
            proc.kill()
            proc.wait()
            raise
        if code != 0:
            raise RuntimeError(f'ffmpeg render failed ({code}): {stderr[-2000:]}')


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--analysis', default='analysis.json')
    parser.add_argument('--output', default='video.mp4')
    parser.add_argument('--start', type=float, default=0.0)
    parser.add_argument('--end', type=float, default=None)
    parser.add_argument('--fps', type=int, default=FPS)
    args = parser.parse_args()
    renderer = Renderer(args.analysis)
    renderer.render_video(args.output, args.start, args.end, args.fps)
    print(f'wrote {args.output}')

if __name__ == '__main__':
    main()
