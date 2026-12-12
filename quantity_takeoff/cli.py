"""Command line: takeoff a dimension sheet, summarise it, or calc one item."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .loader import load_takeoff
from .model import SHAPES, Takeoff, TakeoffError, TakeoffLine
from .report import (
    boq_csv,
    fmt_money,
    fmt_qty,
    json_report,
    markdown_report,
    summary_report,
    text_report,
)

FORMATS = ("text", "markdown", "json")


def _render(takeoff: Takeoff, fmt: str) -> str:
    if fmt == "markdown":
        return markdown_report(takeoff)
    if fmt == "json":
        return json_report(takeoff)
    return text_report(takeoff)


def _write(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"Wrote {output}")
    else:
        print(text, end="")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quantity_takeoff",
        description=(
            "Quantity takeoff calculator. Feed it a dimension sheet CSV and "
            "it works out net quantities by element, adds wastage, rounds "
            "order quantities up to pack sizes, and can price the result "
            "into a BOQ CSV."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    takeoff = sub.add_parser(
        "takeoff", help="measure every line on a dimension sheet"
    )
    takeoff.add_argument("sheet", help="dimension sheet CSV")
    takeoff.add_argument("--format", choices=FORMATS, default="text")
    takeoff.add_argument("--output", help="write the report to this file")
    takeoff.add_argument(
        "--csv", help="also write a priced BOQ CSV to this file"
    )

    summary = sub.add_parser(
        "summary", help="totals by trade and unit, and the priced total"
    )
    summary.add_argument("sheet", help="dimension sheet CSV")
    summary.add_argument("--format", choices=FORMATS, default="text")
    summary.add_argument("--output", help="write the report to this file")

    calc = sub.add_parser("calc", help="work out one item on the spot")
    calc.add_argument("shape", choices=sorted(SHAPES), help="shape to measure")
    calc.add_argument("--count", type=int, default=1)
    calc.add_argument("--length", type=float)
    calc.add_argument("--width", type=float)
    calc.add_argument("--height", type=float)
    calc.add_argument("--diameter", type=float)
    calc.add_argument("--top-width", type=float)
    calc.add_argument("--openings", type=float, default=0.0, help="m2 to deduct")
    calc.add_argument("--factor", type=float, default=1.0)
    calc.add_argument("--wastage", type=float, default=0.0, help="percent")
    calc.add_argument("--pack-size", type=float)
    calc.add_argument("--unit", default="m3")
    calc.add_argument("--rate", type=float, help="SGD per unit")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "calc":
            line = TakeoffLine(
                id="CALC",
                description="One-off calculation",
                trade="Calc",
                shape=args.shape,
                unit=args.unit,
                count=args.count,
                length=args.length,
                width=args.width,
                height=args.height,
                diameter=args.diameter,
                top_width=args.top_width,
                openings=args.openings,
                factor=args.factor,
                wastage_pct=args.wastage,
                pack_size=args.pack_size,
                rate=args.rate,
            )
            print(f"{args.shape}: {line.formula()}")
            print(f"net quantity: {fmt_qty(line.net_quantity())} {line.unit}")
            if line.wastage_pct or line.pack_size:
                packs = f" ({line.packs()} packs)" if line.packs() else ""
                print(
                    f"with {line.wastage_pct:g}% wastage: "
                    f"{fmt_qty(line.quantity_with_wastage())} {line.unit}, "
                    f"order {fmt_qty(line.order_quantity())} {line.unit}{packs}"
                )
            if line.rate is not None:
                print(
                    f"amount at {fmt_money(line.rate)} per {line.unit}: "
                    f"{fmt_money(line.amount())}"
                )
            return 0

        takeoff = load_takeoff(args.sheet)
        if args.command == "summary" and args.format == "text":
            _write(summary_report(takeoff), args.output)
        else:
            _write(_render(takeoff, args.format), args.output)
        if getattr(args, "csv", None):
            Path(args.csv).write_text(boq_csv(takeoff), encoding="utf-8")
            print(f"Wrote {args.csv}")
        return 0
    except TakeoffError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
