import csv
import io
import json
from pathlib import Path

import pytest

from quantity_takeoff.cli import main
from quantity_takeoff.loader import load_takeoff
from quantity_takeoff.report import (
    boq_csv,
    json_report,
    markdown_report,
    summary_report,
    text_report,
)

SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_dimensions.csv"


@pytest.fixture(scope="module")
def takeoff():
    return load_takeoff(SAMPLE)


def test_sample_sheet_loads(takeoff):
    assert len(takeoff.lines) == 25
    assert len(takeoff.trades()) == 8


def test_sample_headline_numbers(takeoff):
    # Worked out by hand from the dimension sheet, so a formula change
    # that moves these has to be a deliberate one.
    by_id = {item.id: item for item in takeoff.lines}
    assert by_id["QT-01"].net_quantity() == pytest.approx(972.0)  # bulk dig
    assert by_id["QT-02"].net_quantity() == pytest.approx(87.48)  # trench
    assert by_id["QT-08"].net_quantity() == pytest.approx(583.2)  # slabs
    assert by_id["QT-14"].net_quantity() == pytest.approx(1056.8)  # ext walls
    assert by_id["QT-23"].order_quantity() == pytest.approx(700.0)  # membrane
    assert takeoff.priced_total() == pytest.approx(1760390.45, abs=0.01)
    assert takeoff.biggest_lines(1)[0].id == "QT-03"  # bored piles


def test_text_report_shows_formula_and_totals(takeoff):
    report = text_report(takeoff)
    assert "count x (length x height - openings)" in report
    assert "SGD 1,760,390.45" in report
    assert "Totals by trade and unit" in report


def test_summary_report_is_shorter_than_full(takeoff):
    assert len(summary_report(takeoff)) < len(text_report(takeoff))
    assert "25 measured lines across 8 trades" in summary_report(takeoff)


def test_markdown_report_has_tables(takeoff):
    report = markdown_report(takeoff)
    assert "| QT-03 | Bored piles 600 mm diameter |" in report
    assert "## Totals by trade and unit" in report
    assert "**SGD 1,760,390.45**" in report


def test_json_report_round_trips(takeoff):
    data = json.loads(json_report(takeoff))
    assert len(data["lines"]) == 25
    assert data["priced_total_sgd"] == pytest.approx(1760390.45)
    assert data["unpriced_ids"] == []
    piles = next(item for item in data["lines"] if item["id"] == "QT-03")
    assert piles["packs"] is not None
    assert piles["order_quantity"] > piles["net_quantity"]


def test_boq_csv_is_priced_on_net_quantity(takeoff):
    rows = list(csv.DictReader(io.StringIO(boq_csv(takeoff))))
    assert len(rows) == 25
    slab = next(row for row in rows if row["id"] == "QT-08")
    assert slab["quantity"] == "583.20"
    assert slab["amount_sgd"] == "113724.00"
    total = sum(float(row["amount_sgd"]) for row in rows)
    assert total == pytest.approx(takeoff.priced_total(), abs=1.0)


def test_unpriced_lines_are_called_out():
    from quantity_takeoff.loader import load_takeoff_text

    takeoff = load_takeoff_text(
        "id,description,trade,shape,count,unit,rate_sgd\n"
        "A,Doors,Joinery,count,10,no,650\n"
        "B,Windows,Joinery,count,4,no,\n"
    )
    assert "Not priced yet: B" in text_report(takeoff)
    rows = list(csv.DictReader(io.StringIO(boq_csv(takeoff))))
    assert rows[1]["amount_sgd"] == ""


def test_cli_takeoff_and_summary(capsys):
    assert main(["takeoff", str(SAMPLE)]) == 0
    assert "Quantity takeoff" in capsys.readouterr().out
    assert main(["summary", str(SAMPLE)]) == 0
    assert "Quantity takeoff summary" in capsys.readouterr().out


def test_cli_writes_report_and_boq_files(tmp_path, capsys):
    report = tmp_path / "takeoff.md"
    boq = tmp_path / "boq.csv"
    code = main([
        "takeoff", str(SAMPLE), "--format", "markdown",
        "--output", str(report), "--csv", str(boq),
    ])
    assert code == 0
    assert report.read_text(encoding="utf-8").startswith("# Quantity takeoff")
    assert boq.read_text(encoding="utf-8").startswith("id,description,trade")


def test_cli_calc_one_wall(capsys):
    code = main([
        "calc", "wall_area", "--length", "108", "--height", "13.6",
        "--openings", "412", "--unit", "m2", "--wastage", "5",
        "--rate", "98",
    ])
    assert code == 0
    out = capsys.readouterr().out
    assert "net quantity: 1,056.80 m2" in out
    assert "SGD 103,566.40" in out


def test_cli_bad_input_exits_2(capsys):
    assert main(["takeoff", "no-such-file.csv"]) == 2
    assert "error:" in capsys.readouterr().err
    assert main(["calc", "box", "--length", "2"]) == 2
