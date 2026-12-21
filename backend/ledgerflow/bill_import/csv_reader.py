from __future__ import annotations

import csv
import io
from collections.abc import Iterator
from dataclasses import dataclass

CSV_TO_FIELD: dict[str, str] = {
    "交易时间": "transaction_time",
    "实际交易金额": "amount",
    "收支方向": "direction",
    "交易类型": "transaction_type",
    "交易分类": "category",
    "交易对方": "counterparty",
    "商品描述": "description",
    "商户全称": "merchant_name",
    "支付平台": "payment_platform",
    "资金账户": "account",
    "交易单号": "transaction_no",
    "备注": "note",
    "交易摘要": "summary",
    "交易附言": "memo",
}


@dataclass(frozen=True)
class CsvRow:
    line_number: int
    values: dict[str, str]


def iter_csv_rows(content: bytes, *, errors: list[str] | None = None) -> Iterator[CsvRow]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV 必须使用 UTF-8 编码") from exc

    if not text.strip():
        raise ValueError("CSV 文件为空")

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(reader)
    except StopIteration as exc:
        raise ValueError("CSV 文件为空") from exc
    except csv.Error as exc:
        raise ValueError(f"第 1 行：CSV 表头格式错误：{exc}") from exc

    if not header:
        raise ValueError("CSV 表头为空")

    seen: set[str] = set()
    for name in header:
        if name in seen:
            raise ValueError(f"重复表头：{name}")
        seen.add(name)

    missing = [name for name in CSV_TO_FIELD if name not in seen]
    if missing:
        raise ValueError("缺少表头：" + "、".join(missing))

    unknown = [name for name in header if name not in CSV_TO_FIELD]
    if unknown:
        raise ValueError("未知表头：" + "、".join(unknown))

    field_indexes = {
        CSV_TO_FIELD[name]: index for index, name in enumerate(header)
    }
    line_number = reader.line_num + 1
    first_data_line = line_number
    try:
        for raw in reader:
            if len(raw) != len(header):
                reason = "记录为空" if not raw else f"列数不正确，应为 {len(header)} 列"
                message = f"第 {line_number} 行：{reason}"
                if errors is None:
                    raise ValueError(message)
                errors.append(message)
                line_number = reader.line_num + 1
                continue
            yield CsvRow(
                line_number=line_number,
                values={field: raw[index] for field, index in field_indexes.items()},
            )
            line_number = reader.line_num + 1
    except csv.Error as exc:
        raise ValueError(f"第 {line_number} 行：CSV 格式错误：{exc}") from exc

    if line_number == first_data_line:
        raise ValueError("CSV 没有可导入的数据行")
