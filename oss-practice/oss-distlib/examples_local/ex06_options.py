"""Demonstrate less common options on manifest, glob and cache helpers."""

from pathlib import Path
import sys
import tempfile


# Prefer the distlib package in this checkout over an installed copy.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from distlib.manifest import Manifest
from distlib.util import iglob, path_to_cache_dir


def relative_paths(paths, root):
    return sorted(Path(path).relative_to(root).as_posix() for path in paths)


def main():
    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory) / "source"
        (root / "src" / "nested").mkdir(parents=True)
        (root / "docs").mkdir()
        (root / "src" / "a.py").write_text("A = 1\n", encoding="utf-8")
        (root / "src" / "nested" / "b.py").write_text("B = 2\n", encoding="utf-8")
        (root / "docs" / "guide.txt").write_text("Guide\n", encoding="utf-8")
        (root / "top.txt").write_text("Top\n", encoding="utf-8")

        manifest = Manifest(base=str(root))
        manifest.findall()
        manifest.process_directive("recursive-include src *.py")
        manifest.process_directive("global-include *.txt")
        manifest.process_directive("prune src/nested")

        brace_matches = relative_paths(
            iglob(str(root / "{top.txt,docs/guide.txt}")), root
        )
        print("manifest files:", relative_paths(manifest.files, root))
        print("manifest files and dirs:", relative_paths(manifest.sorted(wantdirs=True), root))
        print("brace glob matches:", brace_matches)
        print(
            "relative cache key:",
            path_to_cache_dir("build/output", use_abspath=False),
        )


if __name__ == "__main__":
    main()
