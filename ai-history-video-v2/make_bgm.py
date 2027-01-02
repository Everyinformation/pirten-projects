from __future__ import annotations
import argparse
import wave
from pathlib import Path
import numpy as np


def write_bgm(path: str = "bgm.wav", duration: float = 915.0, sample_rate: int = 22050) -> None:
    frames_total = int(round(duration * sample_rate))
    rng = np.random.default_rng(20260102)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        block = sample_rate
        for start in range(0, frames_total, block):
            n = min(block, frames_total - start)
            t = (np.arange(start, start + n, dtype=np.float64) / sample_rate)
            # 低音量氛围底，便于后续替换为已授权音乐或真实配音。
            tone = 0.045 * np.sin(2 * np.pi * 55 * t)
            tone += 0.018 * np.sin(2 * np.pi * 110 * t + 0.4)
            shimmer = 0.006 * np.sin(2 * np.pi * (220 + 0.04 * t) * t)
            noise = rng.normal(0, 0.0025, n)
            left = tone + shimmer + noise
            right = tone * 0.92 - shimmer + noise * 0.9
            stereo = np.stack([left, right], axis=1)
            wav.writeframes(np.int16(np.clip(stereo, -0.98, 0.98) * 32767).tobytes())
    print(f"wrote {path} duration={duration:.3f}s sample_rate={sample_rate}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--duration", type=float, default=915.0)
    parser.add_argument("--output", default="bgm.wav")
    args = parser.parse_args()
    write_bgm(args.output, args.duration)
