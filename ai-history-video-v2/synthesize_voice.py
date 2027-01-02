from __future__ import annotations
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ENGINES = ("edge-tts", "piper", "espeak")

def detect() -> dict[str, str | None]:
    return {name: shutil.which(name) for name in ENGINES}

def print_status() -> dict[str, str | None]:
    found = detect()
    print("可用配音引擎检测：")
    for name, path in found.items():
        print(f"- {name}: {path or '未安装'}")
    return found

def main() -> int:
    parser = argparse.ArgumentParser(description="真实配音引擎接口，不在缺少引擎时伪造音频")
    parser.add_argument("--check", action="store_true", help="仅检测引擎")
    parser.add_argument("--engine", choices=["auto", *ENGINES], default="auto")
    parser.add_argument("--text", default="narration.txt")
    parser.add_argument("--output", default="voice.wav")
    parser.add_argument("--voice", default="zh-CN-XiaoxiaoNeural")
    args = parser.parse_args()
    found = print_status()
    if args.check:
        return 0
    text = Path(args.text)
    if not text.exists():
        print(f"错误：找不到配音稿 {text}", file=sys.stderr)
        return 2
    engine = args.engine
    if engine == "auto":
        engine = next((name for name in ENGINES if found[name]), "")
    if not engine or not found.get(engine):
        print("错误：本机未安装可用 TTS 引擎。请安装 edge-tts、piper 或 espeak 后重新运行。", file=sys.stderr)
        print("当前脚本不会生成伪造音频。", file=sys.stderr)
        return 3
    output = Path(args.output)
    if engine == "edge-tts":
        cmd = [found[engine], "--voice", args.voice, "--text", text.read_text(encoding="utf-8"), "--write-media", str(output)]
    elif engine == "espeak":
        cmd = [found[engine], "-v", "cmn", "-f", str(text), "-w", str(output)]
    else:
        print("错误：piper 需要额外的本地模型路径，当前接口只完成引擎检测。", file=sys.stderr)
        return 4
    print("执行真实 TTS：", engine)
    subprocess.run(cmd, check=True)
    print(f"已生成 {output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
