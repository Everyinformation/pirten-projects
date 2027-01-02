#!/usr/bin/env python3
"""Analyze input.wav into deterministic audio features for the coded MV."""
from __future__ import annotations
import json
import math
import wave
from pathlib import Path
import numpy as np

INPUT = Path('input.wav')
OUTPUT = Path('analysis.json')


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), 'rb') as wf:
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        rate = wf.getframerate()
        frames = wf.getnframes()
        raw = wf.readframes(frames)
    if width == 2:
        data = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    elif width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 4:
        data = np.frombuffer(raw, dtype='<i4').astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f'unsupported PCM width {width}')
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def _smooth(x: np.ndarray, width: int) -> np.ndarray:
    width = max(1, int(width))
    if width == 1:
        return x.copy()
    kernel = np.ones(width, dtype=np.float64) / width
    return np.convolve(x, kernel, mode='same')


def _peaks(values: np.ndarray, threshold: float, min_distance: int) -> np.ndarray:
    if values.size < 3:
        return np.empty(0, dtype=int)
    candidates = np.flatnonzero((values[1:-1] >= values[:-2]) & (values[1:-1] > values[2:]) & (values[1:-1] > threshold)) + 1
    selected: list[int] = []
    for idx in candidates:
        if not selected or idx - selected[-1] >= min_distance:
            selected.append(int(idx))
        elif values[idx] > values[selected[-1]]:
            selected[-1] = int(idx)
    return np.asarray(selected, dtype=int)


def analyze(path: Path = INPUT) -> dict:
    signal, sample_rate = _read_wav(path)
    n = len(signal)
    duration = n / sample_rate
    frame_size = 2048
    hop = 512
    # Pad so the final frame is represented and has a timestamp inside the clip.
    starts = np.arange(0, max(1, n), hop, dtype=int)
    starts = starts[starts < n]
    padded = np.zeros((len(starts), frame_size), dtype=np.float32)
    for i, start in enumerate(starts):
        end = min(n, start + frame_size)
        padded[i, :end-start] = signal[start:end]
    window = np.hanning(frame_size).astype(np.float32)
    windowed = padded * window
    rms = np.sqrt(np.mean(padded * padded, axis=1) + 1e-12)
    # Normalize by a robust peak so the mapping remains stable for quiet masters.
    rms_scale = float(np.percentile(rms, 99.5)) or 1.0
    envelope = np.clip(rms / rms_scale, 0.0, 1.0)
    spectrum = np.abs(np.fft.rfft(windowed, axis=1)).astype(np.float64)
    freqs = np.fft.rfftfreq(frame_size, 1.0 / sample_rate)
    bands = {
        'low': (20.0, 180.0),
        'mid': (180.0, 2200.0),
        'high': (2200.0, sample_rate / 2.0),
    }
    band_energy = {}
    for name, (lo, hi) in bands.items():
        mask = (freqs >= lo) & (freqs < hi)
        band_energy[name] = np.sqrt(np.mean(spectrum[:, mask] ** 2, axis=1) + 1e-12)
    for name, values in band_energy.items():
        scale = float(np.percentile(values, 99.0)) or 1.0
        band_energy[name] = np.clip(values / scale, 0.0, 1.0)
    # Spectral flux and adaptive onset threshold.
    mag = np.log1p(spectrum)
    flux = np.maximum(0.0, np.diff(mag, axis=0, prepend=mag[:1])).mean(axis=1)
    flux = _smooth(flux, 3)
    flux_scale = float(np.percentile(flux, 98.0)) or 1.0
    flux_norm = np.clip(flux / flux_scale, 0.0, 1.0)
    baseline = _smooth(flux_norm, max(3, int(round(1.25 * sample_rate / hop))))
    onset_strength = np.maximum(0.0, flux_norm - baseline)
    onset_threshold = max(0.08, float(np.percentile(onset_strength, 78.0)))
    onset_idx = _peaks(onset_strength, onset_threshold, max(2, int(round(0.16 * sample_rate / hop))))
    onset_times = (onset_idx * hop / sample_rate).tolist()
    # Autocorrelation BPM estimate on the onset/envelope novelty curve.
    novelty = np.maximum(0.0, np.diff(_smooth(envelope, 3), prepend=envelope[:1])) + 0.65 * onset_strength
    novelty -= novelty.mean()
    min_bpm, max_bpm = 70.0, 180.0
    lag_min = int(round(60.0 / max_bpm * sample_rate / hop))
    lag_max = int(round(60.0 / min_bpm * sample_rate / hop))
    ac = np.correlate(novelty, novelty, mode='full')[len(novelty)-1:]
    search = ac[lag_min:min(lag_max + 1, len(ac))]
    if search.size:
        lag = lag_min + int(np.argmax(search))
        bpm = 60.0 * sample_rate / (lag * hop)
    else:
        bpm = 120.0
    # Keep musically useful range by octave folding.
    while bpm < 90.0:
        bpm *= 2.0
    while bpm > 180.0:
        bpm /= 2.0
    # Segment around smoothed energy changes, with fixed minimum lengths.
    smooth_env = _smooth(envelope, max(3, int(round(2.0 * sample_rate / hop))))
    change = np.abs(np.diff(smooth_env, prepend=smooth_env[:1]))
    change_score = _smooth(change, max(3, int(round(1.2 * sample_rate / hop))))
    min_len = int(round(12.0 * sample_rate / hop))
    candidates = _peaks(change_score, float(np.percentile(change_score, 82.0)), min_len)
    # Add musically meaningful boundaries while retaining detected changes.
    boundaries = [0]
    for idx in candidates.tolist():
        if idx > min_len and idx < len(envelope) - min_len and idx - boundaries[-1] >= min_len:
            boundaries.append(int(idx))
    if len(boundaries) == 1 or (len(envelope) - boundaries[-1]) < min_len:
        if len(boundaries) > 1:
            boundaries.pop()
    boundaries.append(len(envelope))
    # Limit to a readable number of sections by selecting strongest changes.
    if len(boundaries) > 8:
        inner = boundaries[1:-1]
        keep = sorted(inner, key=lambda x: change_score[x], reverse=True)[:6]
        boundaries = [0] + sorted(keep) + [len(envelope)]
    labels = ['intro', 'verse', 'chorus', 'verse', 'chorus', 'bridge', 'outro', 'outro']
    segments = []
    for i, (a, b) in enumerate(zip(boundaries[:-1], boundaries[1:])):
        start = a * hop / sample_rate
        end = min(duration, b * hop / sample_rate)
        label = labels[min(i, len(labels)-1)]
        segments.append({'label': label, 'start': round(float(start), 6), 'end': round(float(end), 6), 'duration': round(float(end-start), 6)})
    times = (starts / sample_rate).tolist()
    result = {
        'source': {'file': path.name, 'sample_rate': int(sample_rate), 'channels': 1, 'samples': int(n), 'duration': round(float(duration), 6)},
        'frame': {'size': frame_size, 'hop': hop, 'count': int(len(times)), 'fps_equivalent': round(sample_rate / hop, 6)},
        'bpm': round(float(bpm), 4),
        'rms_envelope': {'times': [round(float(x), 6) for x in times], 'values': [round(float(x), 6) for x in envelope]},
        'bands': {k: {'times': [round(float(x), 6) for x in times], 'values': [round(float(v), 6) for v in vals]} for k, vals in band_energy.items()},
        'onsets': {'times': [round(float(x), 6) for x in onset_times], 'strengths': [round(float(onset_strength[i]), 6) for i in onset_idx.tolist()]},
        'segments': segments,
    }
    return result


def main() -> None:
    result = analyze()
    OUTPUT.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(f"duration={result['source']['duration']:.3f}s sample_rate={result['source']['sample_rate']}Hz")
    print(f"BPM={result['bpm']:.2f} onset_count={len(result['onsets']['times'])}")
    print('segments:')
    for seg in result['segments']:
        print(f"  {seg['label']:>7} {seg['start']:7.2f}s - {seg['end']:7.2f}s ({seg['duration']:6.2f}s)")

if __name__ == '__main__':
    main()
