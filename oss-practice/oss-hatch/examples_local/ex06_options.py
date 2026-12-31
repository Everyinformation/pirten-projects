"""对比 Hatch 环境矩阵中 dependencies 和 set-dependencies 的行为。"""

import sys
from pathlib import Path


def main() -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    from hatch.project.env import apply_overrides

    # 只为并行测试选择 pytest-xdist，不安装任何依赖。
    rule = {"value": "pytest-xdist", "if": ["parallel"]}
    for option in ("dependencies", "set-dependencies"):
        print(option)
        for mode in ("serial", "parallel"):
            # apply_overrides 会原地修改配置，每次都从相同的基础依赖开始。
            config = {"dependencies": ["pytest"]}
            apply_overrides(
                env_name="test",
                source="matrix",
                condition="mode",
                condition_value=mode,
                options={option: [rule]},
                new_config=config,
            )
            print(f"  {mode} -> {config['dependencies']}")


if __name__ == "__main__":
    main()
