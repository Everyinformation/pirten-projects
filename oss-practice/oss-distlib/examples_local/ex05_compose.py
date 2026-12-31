"""Compose distlib utilities with pathlib, tempfile, hashlib, json and zipfile."""

import hashlib
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile


# Prefer the distlib package in this checkout over an installed copy.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from distlib.util import iglob, normalize_name, zip_dir


def main():
    with tempfile.TemporaryDirectory() as temporary_directory:
        root = Path(temporary_directory) / "project"
        package = root / "pkg"
        package.mkdir(parents=True)
        (root / "README.txt").write_text("local example\n", encoding="utf-8")
        (package / "__init__.py").write_text("VALUE = 42\n", encoding="utf-8")
        (package / "data.json").write_text(
            '{"kind": "example"}\n', encoding="utf-8"
        )

        file_paths = sorted(
            Path(path)
            for path in iglob(str(root / "**"))
            if Path(path).is_file()
        )
        files = []
        for path in file_paths:
            relative_path = path.relative_to(root).as_posix()
            digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
            files.append({"path": relative_path, "sha256_prefix": digest})

        data = json.loads((package / "data.json").read_text(encoding="utf-8"))
        archive = zip_dir(str(root))
        archive.seek(0)
        with ZipFile(archive) as zip_file:
            archive_entries = sorted(zip_file.namelist())

        report = {
            "archive_entries": archive_entries,
            "data_kind": data["kind"],
            "files": files,
            "normalized_project": normalize_name("Demo_Project"),
        }
        print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
