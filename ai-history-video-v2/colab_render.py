"""Colab/local entry point for the v2 master and 4K60 HDR10 encode.

Examples
--------
python colab_render.py --repo /content/ai-history-video-v2 --preview-scenes s02,s21,s33
python colab_render.py --repo . --full --encode-method minterpolate
"""
from __future__ import annotations
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path


def gpu_report() -> str:
    try:
        out = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], text=True)
        return "GPU detected: " + out.strip().replace("\n", " | ")
    except (FileNotFoundError, subprocess.CalledProcessError):
        return "GPU not detected. Rendering will use CPU and libx265."


def run(cmd: list[str], cwd: Path) -> None:
    print("$", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--repo", default=".")
    p.add_argument("--preview-scenes", default=None)
    p.add_argument("--preview", type=float, default=None)
    p.add_argument("--full", action="store_true")
    p.add_argument("--encode-method", choices=["minterpolate", "copy"], default="minterpolate")
    p.add_argument("--skip-encode", action="store_true")
    args = p.parse_args()
    root = Path(args.repo).resolve()
    if not (root / "render_v2.py").exists():
        raise SystemExit(f"render_v2.py not found under {root}. Clone/upload the project first.")
    print(gpu_report())
    if args.preview_scenes:
        run([sys.executable, "render_v2.py", "--preview-scenes", args.preview_scenes], root)
        return
    if args.preview is not None:
        run([sys.executable, "render_v2.py", "--preview", str(args.preview), "--output", "preview_v2.mp4"], root)
        return
    if not args.full:
        raise SystemExit("choose --preview-scenes, --preview, or --full")
    run([sys.executable, "render_v2.py", "--full", "--output", "final-silent-v2.mp4"], root)
    if not args.skip_encode:
        run(["bash", "encode_4k60.sh", "final-silent-v2.mp4", "final-4k60-hdr10.mp4", args.encode_method], root)
    print("resume support: rerun the same command. Valid segments in segments_v2/ are reused.")


if __name__ == "__main__":
    main()
