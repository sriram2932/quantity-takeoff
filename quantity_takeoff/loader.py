"""Reading a dimension sheet CSV.

The sheet is the thing a QS actually writes: one row per measured item,
dimensions in metres, blank where a dimension does not apply. Numbers may
carry commas, a dollar sign or an SGD prefix, because that is how they
arrive from spreadsheets.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

from .model import Takeoff, TakeoffError, TakeoffLine

REQUIRED_COLUMNS = ("id", "description", "trade", "shape", "unit")

NUMBER_COLUMNS = {
    "length_m": "length",
    "width_m": "width",
    "height_m": "height",
    "diameter_m": "diameter",
    "top_width_m": "top_width",
    "openings_m2": "openings",
    "factor": "factor",
    "wastage_pct": "wastage_pct",
    "pack_size": "pack_size",
    "rate_sgd": "rate",
}


def parse_number(raw: str, where: str) -> float:
    text = raw.strip().replace(",", "").replace("$", "")
    if text.upper().startswith("SGD"):
        text = text[3:].strip()
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    try:
        return float(text)
    except ValueError:
        raise TakeoffError(f"{where}: {raw!r} is not a number") from None


def parse_count(raw: str, where: str) -> int:
    value = parse_number(raw, where)
    if value != int(value):
        raise TakeoffError(f"{where}: count {raw!r} is not a whole number")
    return int(value)


def load_takeoff_text(text: str) -> Takeoff:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise TakeoffError("the dimension sheet is empty")
    headers = [(name or "").strip().lower() for name in reader.fieldnames]
    missing = [name for name in REQUIRED_COLUMNS if name not in headers]
    if missing:
        raise TakeoffError(
            "the dimension sheet is missing column(s): " + ", ".join(missing)
        )
    lines: list[TakeoffLine] = []
    for row_number, raw_row in enumerate(reader, start=2):
        row = {
            (key or "").strip().lower(): (value or "").strip()
            for key, value in raw_row.items()
            if key is not None
        }
        if not any(row.values()):
            continue  # blank spacer row
        line_id = row.get("id", "") or f"row {row_number}"
        kwargs: dict = {
            "id": row.get("id", ""),
            "description": row.get("description", ""),
            "trade": row.get("trade", ""),
            "shape": row.get("shape", ""),
            "unit": row.get("unit", ""),
            "note": row.get("note", ""),
        }
        if row.get("count"):
            kwargs["count"] = parse_count(row["count"], f"{line_id} count")
        for column, field_name in NUMBER_COLUMNS.items():
            if row.get(column):
                kwargs[field_name] = parse_number(row[column], f"{line_id} {column}")
        try:
            lines.append(TakeoffLine(**kwargs))
        except TakeoffError as error:
            raise TakeoffError(f"row {row_number}: {error}") from None
    return Takeoff(lines)


def load_takeoff(path: str | Path) -> Takeoff:
    path = Path(path)
    if not path.exists():
        raise TakeoffError(f"no such file: {path}")
    return load_takeoff_text(path.read_text(encoding="utf-8-sig"))
