"""Reports: plain text for the terminal, Markdown, JSON and a BOQ CSV."""

from __future__ import annotations

import csv
import io
import json

from .model import Takeoff, TakeoffLine


def fmt_qty(value: float) -> str:
    return f"{value:,.2f}"


def fmt_money(value: float) -> str:
    return f"SGD {value:,.2f}"


def _line_dict(line: TakeoffLine) -> dict:
    return {
        "id": line.id,
        "description": line.description,
        "trade": line.trade,
        "shape": line.shape,
        "formula": line.formula(),
        "count": line.count,
        "length_m": line.length,
        "width_m": line.width,
        "height_m": line.height,
        "diameter_m": line.diameter,
        "top_width_m": line.top_width,
        "openings_m2": line.openings,
        "factor": line.factor,
        "unit": line.unit,
        "net_quantity": round(line.net_quantity(), 4),
        "wastage_pct": line.wastage_pct,
        "quantity_with_wastage": round(line.quantity_with_wastage(), 4),
        "pack_size": line.pack_size,
        "packs": line.packs(),
        "order_quantity": round(line.order_quantity(), 4),
        "rate_sgd": line.rate,
        "amount_sgd": None if line.amount() is None else round(line.amount(), 2),
        "note": line.note,
    }


def takeoff_dict(takeoff: Takeoff) -> dict:
    return {
        "lines": [_line_dict(line) for line in takeoff.lines],
        "totals_by_trade_and_unit": [
            {
                "trade": trade,
                "unit": unit,
                "net_quantity": round(net, 4),
                "order_quantity": round(order, 4),
            }
            for trade, unit, net, order in takeoff.totals_by_trade_and_unit()
        ],
        "priced_total_sgd": round(takeoff.priced_total(), 2),
        "unpriced_ids": [line.id for line in takeoff.unpriced()],
    }


def json_report(takeoff: Takeoff) -> str:
    return json.dumps(takeoff_dict(takeoff), indent=2) + "\n"


def boq_csv(takeoff: Takeoff) -> str:
    """A priced BOQ the next tool in the chain can read.

    Quantity is the net measured quantity, rounded to two decimals the way
    BOQs are usually presented. The order quantity stays in the takeoff
    report, because ordering and measuring are two different jobs.
    """
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(
        ["id", "description", "trade", "unit", "quantity", "rate_sgd", "amount_sgd"]
    )
    for line in takeoff.lines:
        writer.writerow(
            [
                line.id,
                line.description,
                line.trade,
                line.unit,
                f"{line.net_quantity():.2f}",
                "" if line.rate is None else f"{line.rate:.2f}",
                "" if line.amount() is None else f"{line.amount():.2f}",
            ]
        )
    return buffer.getvalue()


def _summary_lines(takeoff: Takeoff) -> list[str]:
    lines = [
        f"{len(takeoff.lines)} measured lines across "
        f"{len(takeoff.trades())} trades.",
        "",
        "Totals by trade and unit (net measured, then order quantity):",
    ]
    for trade, unit, net, order in takeoff.totals_by_trade_and_unit():
        lines.append(
            f"  {trade:<18} {unit:<4} net {fmt_qty(net):>14}   "
            f"order {fmt_qty(order):>14}"
        )
    lines.append("")
    if takeoff.unpriced():
        ids = ", ".join(line.id for line in takeoff.unpriced())
        lines.append(
            f"Priced total {fmt_money(takeoff.priced_total())} "
            f"(net quantity x rate). Not priced yet: {ids}."
        )
    else:
        lines.append(
            f"Priced total {fmt_money(takeoff.priced_total())} "
            "(net quantity x rate, every line priced)."
        )
    biggest = takeoff.biggest_lines()
    if biggest:
        lines.append("")
        lines.append("Biggest priced lines:")
        for line in biggest:
            lines.append(
                f"  {line.id:<8} {line.description[:52]:<52} "
                f"{fmt_money(line.amount()):>16}"
            )
    return lines


def text_report(takeoff: Takeoff) -> str:
    out = ["Quantity takeoff", "================", ""]
    for line in takeoff.lines:
        out.append(f"{line.id}  {line.description}  [{line.trade}]")
        out.append(f"  shape {line.shape}: {line.formula()}")
        dims = []
        for label, value in (
            ("count", line.count),
            ("length", line.length),
            ("width", line.width),
            ("height", line.height),
            ("diameter", line.diameter),
            ("top width", line.top_width),
            ("openings m2", line.openings or None),
            ("factor", line.factor if line.factor != 1 else None),
        ):
            if value is not None:
                dims.append(f"{label} {value:g}")
        out.append("  " + ", ".join(dims))
        priced = (
            f" at {fmt_money(line.rate)} = {fmt_money(line.amount())}"
            if line.rate is not None
            else " (no rate yet)"
        )
        out.append(
            f"  net {fmt_qty(line.net_quantity())} {line.unit}{priced}"
        )
        if line.wastage_pct or line.pack_size:
            packs = f" ({line.packs()} packs)" if line.packs() else ""
            out.append(
                f"  with {line.wastage_pct:g}% wastage: "
                f"{fmt_qty(line.quantity_with_wastage())} {line.unit}, "
                f"order {fmt_qty(line.order_quantity())} {line.unit}{packs}"
            )
        if line.note:
            out.append(f"  note: {line.note}")
        out.append("")
    out.extend(_summary_lines(takeoff))
    return "\n".join(out) + "\n"


def summary_report(takeoff: Takeoff) -> str:
    out = ["Quantity takeoff summary", "========================", ""]
    out.extend(_summary_lines(takeoff))
    return "\n".join(out) + "\n"


def markdown_report(takeoff: Takeoff) -> str:
    out = [
        "# Quantity takeoff",
        "",
        "| ID | Description | Trade | Shape | Net qty | Unit | Wastage | "
        "Order qty | Rate (SGD) | Amount (SGD) |",
        "|---|---|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for line in takeoff.lines:
        rate = "" if line.rate is None else f"{line.rate:,.2f}"
        amount = "" if line.amount() is None else f"{line.amount():,.2f}"
        out.append(
            f"| {line.id} | {line.description} | {line.trade} | {line.shape} | "
            f"{fmt_qty(line.net_quantity())} | {line.unit} | "
            f"{line.wastage_pct:g}% | {fmt_qty(line.order_quantity())} | "
            f"{rate} | {amount} |"
        )
    out += [
        "",
        "## Totals by trade and unit",
        "",
        "Quantities only add up inside the same unit, so the totals stay "
        "split by unit.",
        "",
        "| Trade | Unit | Net qty | Order qty |",
        "|---|---|---:|---:|",
    ]
    for trade, unit, net, order in takeoff.totals_by_trade_and_unit():
        out.append(f"| {trade} | {unit} | {fmt_qty(net)} | {fmt_qty(order)} |")
    out.append("")
    if takeoff.unpriced():
        ids = ", ".join(line.id for line in takeoff.unpriced())
        out.append(
            f"Priced total: **{fmt_money(takeoff.priced_total())}** "
            f"(net quantity x rate). Not priced yet: {ids}."
        )
    else:
        out.append(
            f"Priced total: **{fmt_money(takeoff.priced_total())}** "
            "(net quantity x rate, every line priced)."
        )
    biggest = takeoff.biggest_lines()
    if biggest:
        out += ["", "## Biggest priced lines", ""]
        for line in biggest:
            out.append(
                f"- {line.id} {line.description}: {fmt_money(line.amount())}"
            )
    out.append("")
    return "\n".join(out)
