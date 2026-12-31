"""发布前读取项目配置，检查声明的版本与本地包版本是否一致。"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import tomli


def main():
    with (ROOT / "pyproject.toml").open("rb") as fp:
        config = tomli.load(fp)

    project = config["project"]
    print("项目", project["name"], project["version"])
    print("Python 要求", project["requires-python"])
    print("构建后端", config["build-system"]["build-backend"])

    if project["version"] != tomli.__version__:
        raise SystemExit(f"版本不一致，本地包版本为 {tomli.__version__}")
    print("版本检查通过，项目声明与本地包版本一致")


if __name__ == "__main__":
    main()
