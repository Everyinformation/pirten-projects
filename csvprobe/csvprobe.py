"""统计 CSV 数据行数、重复行数、各列的非空数、空值数、唯一值数、类型及分布。

默认统计全部数据。--sample N 只读取前 N 条数据记录，表头和空行不占名额，
引号内的换行不拆分记录。行数、类型和所有统计仅反映样本，不能据此推算全表。

第一条非空记录为表头。列名去掉首尾空白，重名追加 _2、_3 等后缀。
空列名及超出表头的字段按位置命名为 column_1、column_2 等，避开已有列名。
缺少的字段按空值统计。跳过空行，只有分隔符的记录仍计入行数。
按全部非空值推断类型，忽略首尾空白。无非空值为 empty。
唯一值数（unique）按不同的非空文本计数，01 和 1 视为两个值。
重复行数（duplicate_rows）比较原始字段数量及去掉首尾空白后的值，每组从第二行起计数。
十进制整数为 integer，含小数或科学计数法的数值列为 float。
NaN、Infinity、下划线数字、十六进制及浮点转换时溢出或下溢为零的值按文本处理。
仅完整的 true/false（不区分大小写）为 boolean，有效的 YYYY-MM-DD 日期为 date。
除整数与浮点数可混合外，类型不一致或无法识别时为 string。
数值列计算 min、max、mean、median，字符串列按频次降序显示 top 值和次数。
统计忽略空值，字符串区分大小写，次数相同时按首次出现顺序排列。
"""

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from itertools import chain
from math import isfinite
from statistics import mean, median
from typing import NamedTuple


_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_DELIMITERS = ",;\t|"


class ColumnProfile(NamedTuple):
    name: str
    non_empty: int
    empty: int
    type: str
    stats: dict
    unique: int


class CsvProfile(NamedTuple):
    rows: int
    columns: list[ColumnProfile]
    duplicate_rows: int


def _value_type(value):
    if value.lower() in ("true", "false"):
        return "boolean"
    if _NUMBER.fullmatch(value):
        if "." not in value and "e" not in value.lower():
            return "integer"
        try:
            number = Decimal(value)
        except InvalidOperation:
            return "string"
        # 只用 float 检查范围，避免 JSON 默认解析成无穷大或把非零值读成零。
        # 统计仍使用原文构造的 Decimal，保留精度。
        approx = float(number)
        if not isfinite(approx) or (approx == 0 and not number.is_zero()):
            return "string"
        return "float"
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            date.fromisoformat(value)
        except ValueError:
            return "string"
        return "date"
    return "string"


def _column_type(types):
    if not types:
        return "empty"
    if len(types) == 1:
        return next(iter(types))
    if types == {"integer", "float"}:
        return "float"
    return "string"


def _column_stats(counts, column_type, top):
    if column_type == "string":
        return {"top": counts.most_common(top)}
    if column_type in ("integer", "float"):
        numbers = []
        for value, count in counts.items():
            numbers.extend([Decimal(value)] * count)
        return {
            "min": min(numbers),
            "max": max(numbers),
            "mean": mean(numbers),
            "median": median(numbers),
        }
    return {}


def _open_input(path, encoding, errors):
    if path == "-":
        # 按指定编码解码输入，关闭文本流时保留标准输入的文件描述符。
        return open(sys.stdin.fileno(), encoding=encoding, errors=errors, newline="", closefd=False)
    return open(path, encoding=encoding, errors=errors, newline="")


def _checked_lines(source):
    # 文本流会预读后续字节。采样时先用 surrogateescape 保留坏字节，
    # 仅在实际读取到对应行时报告错误，避免样本外的坏字节中断画像。
    for line in source:
        if re.search(r"[\udc80-\udcff]", line):
            raise UnicodeError("输入包含无法解码的字节")
        yield line


def _read_header(reader):
    # 空行解析为 []，只有分隔符的表头仍然给出了列数。
    return next((row for row in reader if row), [])


def _sniff_delimiter(sample):
    try:
        return csv.Sniffer().sniff("".join(sample), delimiters=_DELIMITERS).delimiter
    except csv.Error:
        pass

    # 行宽不一致时整段嗅探可能失败。按 CSV 引号规则检查表头，避免误拆引号内的符号。
    possible = []
    for delimiter in _DELIMITERS:
        reader = csv.reader(sample, delimiter=delimiter, strict=True)
        try:
            if len(_read_header(reader)) > 1:
                return delimiter
            if any(len(row) > 1 for row in reader):
                possible.append(delimiter)
        except csv.Error:
            continue
    # 单列表头无法提供分隔符时，仅采纳数据行中唯一的候选项。
    return possible[0] if len(possible) == 1 else ","


def _delimiter_preview(source, sample):
    if sample is None:
        return source.readlines(8192)

    # 限制嗅探范围，管道提供足够的记录后无需等待 EOF。
    preview = []
    size = non_blank = 0
    for line in source:
        preview.append(line)
        size += len(line)
        if size >= 8192:
            break
        if not line.rstrip("\r\n"):
            continue
        non_blank += 1
        if non_blank <= sample:  # 还要留一行给表头。
            continue
        if non_blank > sample + 1 and '"' not in line:
            continue  # 尚未遇到闭引号，无需逐行重新解析整个预览。
        # 首字段跨行时分隔符可能还未出现。只有所有候选都无法解析时才继续预览。
        for delimiter in _DELIMITERS:
            try:
                list(csv.reader(preview, delimiter=delimiter, strict=True))
            except csv.Error:
                continue
            return preview
    return preview


def _csv_reader(source, delimiter, sample):
    if sample is not None:
        source = _checked_lines(source)
    if delimiter is None:
        preview = _delimiter_preview(source, sample)
        delimiter = _sniff_delimiter(preview)
        source = chain(preview, source)
    return csv.reader(source, delimiter=delimiter, strict=True)


def _column_names(header, width):
    names = [name.strip() for name in header]
    names.extend([""] * (width - len(names)))
    # 预留所有原始名称，生成的名称不能抢占后面才出现的 id_2、column_3 等。
    taken = set(names)
    seen = set()
    suffixes = Counter()
    for position, name in enumerate(names, 1):
        if name and name not in seen:
            seen.add(name)
            yield name
            continue
        base = name or f"column_{position}"
        candidate = base
        while candidate in taken:
            suffixes[base] += 1
            candidate = f"{base}_{suffixes[base] + 1}"
        taken.add(candidate)
        yield candidate


def profile_csv(path, top=3, *, delimiter=None, encoding="utf-8-sig", sample=None) -> CsvProfile:
    """统计全部或前 sample 条数据记录，返回行数、列画像和重复行数。"""
    if sample is not None and sample < 1:
        raise ValueError("sample 必须为正整数")
    errors = "strict" if sample is None else "surrogateescape"
    with _open_input(path, encoding, errors) as source:
        reader = _csv_reader(source, delimiter, sample)
        header = _read_header(reader)
        # unique 直接取每列频次表的大小，无需另建去重集合。
        frequencies = [Counter() for _ in header]
        # 为精确去重保存完整元组，避免仅存哈希值导致碰撞误判。
        # 额外内存随不同记录的总大小增长，所有行都不同时接近保存整份数据。
        seen_rows = set()
        row_count = 0
        for row in reader:
            if not row:
                continue
            row_count += 1
            fields = tuple(value.strip() for value in row)
            seen_rows.add(fields)
            # 按最宽记录扩列。空值数由总行数减去非空数得到，之前的短行无需回填。
            while len(frequencies) < len(fields):
                frequencies.append(Counter())
            for counts, value in zip(frequencies, fields):
                if value:
                    counts[value] += 1
            if row_count == sample:
                break

    duplicate_rows = row_count - len(seen_rows)
    del seen_rows  # 在为数值列展开中位数计算所需的列表之前释放集合。
    columns = []
    for name, counts in zip(_column_names(header, len(frequencies)), frequencies):
        count = sum(counts.values())
        column_type = _column_type({_value_type(value) for value in counts})
        stats = _column_stats(counts, column_type, top)
        columns.append(ColumnProfile(
            name=name,
            non_empty=count,
            empty=row_count - count,
            type=column_type,
            stats=stats,
            unique=len(counts),
        ))
    return CsvProfile(row_count, columns, duplicate_rows)


def _json_report(profile):
    report = {"rows": profile.rows, "duplicate_rows": profile.duplicate_rows, "columns": []}
    for column in profile.columns:
        stats = column.stats.copy()
        top = stats.pop("top", [])
        report["columns"].append({
            "name": column.name,
            "type": column.type,
            "non_empty": column.non_empty,
            "empty": column.empty,
            "unique": column.unique,
            "stats": stats,
            "top": [{"value": value, "count": count} for value, count in top],
        })
    return report


def _encode_json(value):
    """将 Decimal 直接写成 JSON 数字，避免转为 float 时丢失精度。"""
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("JSON 数值必须是有限数")
        return str(value)
    if isinstance(value, dict):
        fields = (f"{json.dumps(k)}: {_encode_json(v)}" for k, v in value.items())
        return "{" + ", ".join(fields) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_encode_json(item) for item in value) + "]"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _parse_delimiter(value):
    if value == r"\t":
        return "\t"
    if len(value) != 1 or value in "\r\n\0":
        raise argparse.ArgumentTypeError("分隔符必须是单个字符，且不能是换行符或空字符")
    return value


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("path", help="CSV 文件路径，使用 - 从标准输入读取")
    parser.add_argument(
        "--delimiter", type=_parse_delimiter, metavar="CHAR",
        help=r"手动指定单字符分隔符（制表符可用 \t），默认自动嗅探",
    )
    parser.add_argument(
        "--encoding", default="utf-8-sig", help="输入编码（默认 utf-8-sig，兼容无 BOM 的 UTF-8）"
    )
    parser.add_argument("--json", action="store_true", help="以 JSON 输出行数和各列统计")
    parser.add_argument(
        "--sample", type=int, metavar="N", help="只统计前 N 条数据记录（正整数，默认全量）"
    )
    parser.add_argument(
        "--top", type=int, default=3, metavar="N", help="字符串列显示前 N 个高频值（默认 3）"
    )
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top 必须为正整数")
    if args.sample is not None and args.sample < 1:
        parser.error("--sample 必须为正整数")

    label = "标准输入" if args.path == "-" else f"文件 {args.path!r}"
    try:
        profile = profile_csv(
            args.path, top=args.top, delimiter=args.delimiter, encoding=args.encoding,
            sample=args.sample,
        )
    except FileNotFoundError:
        parser.exit(1, f"{parser.prog}: {label} 不存在\n")
    except IsADirectoryError:
        parser.exit(1, f"{parser.prog}: {args.path!r} 是目录，请指定 CSV 文件\n")
    except PermissionError:
        parser.exit(1, f"{parser.prog}: 没有权限读取{label}\n")
    except OSError as exc:
        parser.exit(1, f"{parser.prog}: 无法读取{label}（{exc.strerror}）\n")
    except LookupError:
        parser.error(f"--encoding 不支持的文本编码 {args.encoding!r}")
    except UnicodeError:
        parser.exit(1, f"{parser.prog}: 无法用 {args.encoding!r} 解码{label}，请检查 --encoding\n")
    except csv.Error as exc:
        parser.exit(1, f"{parser.prog}: {label} 的 CSV 格式错误（{exc}）\n")

    if args.json:
        print(_encode_json(_json_report(profile)))
        return

    print(f"行数: {profile.rows}")
    print(f"重复行数: {profile.duplicate_rows}")
    print("列名\t非空\t空值\t唯一值数\t类型\t统计")
    for column in profile.columns:
        stats = column.stats
        if "top" in stats:
            summary = "top=" + json.dumps(dict(stats["top"]), ensure_ascii=False)
        else:
            summary = " ".join(f"{key}={value}" for key, value in stats.items())
        print(
            column.name, column.non_empty, column.empty, column.unique,
            column.type, summary or "-", sep="\t",
        )


if __name__ == "__main__":
    main()
