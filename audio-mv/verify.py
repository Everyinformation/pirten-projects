#!/usr/bin/env python3
"""Video/audio synchronization checks for the generated MV."""
from __future__ import annotations
import json
import subprocess
from pathlib import Path
import numpy as np


def _frame_at(video: str, t: float) -> np.ndarray:
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{max(0.0, t):.6f}', '-i', video, '-frames:v', '1', '-f', 'image2pipe', '-vcodec', 'png', '-']
    data = subprocess.check_output(cmd)
    from PIL import Image
    from io import BytesIO
    return np.asarray(Image.open(BytesIO(data)).convert('RGB'), dtype=np.float32)


def _video_brightness(video: str, width: int = 120, height: int = 68) -> np.ndarray:
    cmd = ['ffmpeg', '-v', 'error', '-i', video, '-vf', f'scale={width}:{height},format=gray', '-f', 'rawvideo', '-pix_fmt', 'gray', '-']
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, dtype=np.uint8)
    count = arr.size // (width * height)
    return arr[:count * width * height].reshape(count, height, width).mean(axis=(1, 2))


def verify(analysis_path: str = 'analysis.json', video_path: str = 'final-mv.mp4') -> dict:
    analysis = json.loads(Path(analysis_path).read_text(encoding='utf-8'))
    segments = analysis['segments']
    fps = 24.0
    duration = float(analysis['source']['duration'])
    times = np.asarray(analysis['rms_envelope']['times'], dtype=np.float64)
    env = np.asarray(analysis['rms_envelope']['values'], dtype=np.float64)
    bright = _video_brightness(video_path)
    frame_times = np.arange(len(bright), dtype=np.float64) / fps
    env_frames = np.interp(frame_times, times, env)
    if np.std(bright) and np.std(env_frames):
        correlation = float(np.corrcoef(bright, env_frames)[0, 1])
    else:
        correlation = 0.0
    segment_checks = []
    for seg in segments:
        t = 0.5 * (float(seg['start']) + float(seg['end']))
        frame = _frame_at(video_path, t)
        segment_checks.append({'label': seg['label'], 'time': round(t, 6), 'mean_brightness': round(float(frame.mean()), 4), 'std': round(float(frame.std()), 4)})
    onset_checks = []
    onset_times = analysis['onsets']['times']
    onset_strengths = analysis['onsets']['strengths']
    for t, strength in list(zip(onset_times, onset_strengths))[:80]:
        t = float(t)
        idx = int(np.clip(round(t * fps), 0, len(bright) - 1))
        lo = max(0, idx - 4)
        hi = min(len(bright), idx + 5)
        local = bright[lo:hi]
        peak_offset = int(np.argmax(local)) + lo - idx
        onset_checks.append({'time': round(t, 6), 'strength': round(float(strength), 6), 'frame': idx, 'peak_offset_frames': peak_offset, 'onset_brightness': round(float(bright[idx]), 4), 'local_peak_brightness': round(float(local.max()), 4)})
    offsets = np.asarray([x['peak_offset_frames'] for x in onset_checks], dtype=np.float64)
    result = {
        'video': video_path,
        'frame_count': int(len(bright)),
        'brightness_mean': round(float(bright.mean()), 6),
        'brightness_std': round(float(bright.std()), 6),
        'envelope_brightness_correlation': round(correlation, 6),
        'segment_midpoints': segment_checks,
        'onset_checks': onset_checks,
        'onset_offset_summary': {
            'checked': int(len(offsets)),
            'within_2_frames': int(np.sum(np.abs(offsets) <= 2)),
            'mean_abs_frames': round(float(np.mean(np.abs(offsets))) if offsets.size else 0.0, 6),
            'max_abs_frames': int(np.max(np.abs(offsets))) if offsets.size else 0,
        },
        'criteria': {
            'non_black': bool(bright.mean() > 1.0 and bright.std() > 1.0),
            'energy_correlation_positive': bool(correlation > 0.0),
            'onsets_mostly_aligned': bool(np.mean(np.abs(offsets) <= 2) >= 0.70) if offsets.size else False,
            'duration_seconds': duration,
        },
    }
    return result


def main() -> None:
    result = verify()
    Path('verify.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f"brightness mean={result['brightness_mean']:.3f} std={result['brightness_std']:.3f}")
    print(f"envelope correlation={result['envelope_brightness_correlation']:.4f}")
    print('onset alignment:', result['onset_offset_summary'])
    print('criteria:', result['criteria'])

if __name__ == '__main__':
    main()
