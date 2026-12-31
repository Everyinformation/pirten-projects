"""汇总一批任务的运行日志，列出失败任务和累计耗时。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


# 虚构的日志样本，最后一行缺少有效耗时。
LOG_LINES = [
    "job=import_csv status=OK elapsed=120ms",
    "job=build_index status=FAIL elapsed=45ms",
    "job=export_csv status=OK elapsed=235ms",
    "job=archive status=OK elapsed=?ms",
]


def summarize(lines):
    parser = parse.compile(
        "job={job:w} status={status:w} elapsed={ms:d}ms", case_sensitive=True
    )
    succeeded = 0
    failed_jobs = []
    total_ms = 0
    skipped = 0

    for line in lines:
        result = parser.parse(line)
        if (
            result is None
            or result["status"] not in ("OK", "FAIL")
            or result["ms"] < 0
        ):
            skipped += 1
            continue

        total_ms += result["ms"]
        if result["status"] == "OK":
            succeeded += 1
        else:
            failed_jobs.append(result["job"])

    return succeeded, failed_jobs, total_ms, skipped


def main():
    succeeded, failed_jobs, total_ms, skipped = summarize(LOG_LINES)
    print(f"成功 {succeeded} 项，失败 {len(failed_jobs)} 项")
    print("失败任务", ", ".join(failed_jobs) or "无")
    print(f"累计耗时 {total_ms} ms")
    print(f"跳过无效日志 {skipped} 行")


if __name__ == "__main__":
    main()
