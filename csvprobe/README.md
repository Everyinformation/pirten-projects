# csvprobe

纯 Python 标准库 CSV 数据画像 CLI：行数、重复行、每列非空/空值/唯一值计数、类型推断（integer/float/boolean/date/string/empty）、数值统计（min/max/mean/median）、字符串 top 值。

## 用法

```bash
python3 csvprobe.py data.csv
python3 csvprobe.py data.csv --json --top 5
cat data.csv | python3 csvprobe.py - --json
python3 csvprobe.py data.csv --delimiter ';' --encoding gbk
python3 csvprobe.py data.csv --sample 100   # 只画像前 100 条数据记录
python3 csvprobe.py example.csv
```

## 说明

- 自动嗅探分隔符，失败回退逗号；`--delimiter` 可手动指定（支持 `\t`）。
- 类型推断基于整列非空值：整数+浮点混合为 float，其他混合为 string；仅 `true/false`（忽略大小写）为 boolean；`YYYY-MM-DD` 且日期有效为 date；NaN/Infinity/下划线数字/十六进制按 string 处理。
- 重复列名自动加后缀，空列名按位置生成，多字段自动扩展列，少字段按空值计。
- `--sample N` 的所有指标只反映样本，不代表全量分布。
- 错误退出码：1 文件/解码/CSV 格式错误，2 参数错误。

## 测试

```bash
python3 -B -m unittest discover
```
