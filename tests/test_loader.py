import pytest

from quantity_takeoff.loader import load_takeoff_text, parse_count, parse_number
from quantity_takeoff.model import TakeoffError

HEADER = (
    "id,description,trade,shape,count,length_m,width_m,height_m,diameter_m,"
    "top_width_m,openings_m2,factor,unit,wastage_pct,pack_size,rate_sgd,note\n"
)


def sheet(*rows):
    return HEADER + "\n".join(rows) + "\n"


def test_loads_a_simple_sheet():
    takeoff = load_takeoff_text(sheet(
        "QT-01,Ground slab,Substructure,box,1,36,18,0.2,,,,1,m3,3,0.5,185,"
    ))
    assert len(takeoff.lines) == 1
    assert takeoff.lines[0].net_quantity() == pytest.approx(129.6)


def test_blank_cells_and_blank_rows_are_fine():
    takeoff = load_takeoff_text(sheet(
        "QT-01,Doors,Joinery,count,144,,,,,,,1,no,0,,650,",
        "",
        "QT-02,Kerb,External works,linear,1,86,,,,,,1,m,2,,55,",
    ))
    assert [item.id for item in takeoff.lines] == ["QT-01", "QT-02"]


def test_missing_required_column_is_named():
    with pytest.raises(TakeoffError, match="missing column.*trade"):
        load_takeoff_text("id,description,shape,unit\nA,Thing,box,m3\n")


def test_empty_sheet_is_refused():
    with pytest.raises(TakeoffError, match="empty"):
        load_takeoff_text("")


def test_bad_number_names_the_line_and_column():
    with pytest.raises(TakeoffError, match="QT-01 length_m"):
        load_takeoff_text(sheet(
            "QT-01,Slab,Substructure,box,1,long,18,0.2,,,,1,m3,3,0.5,185,"
        ))


def test_bad_line_reports_its_row_number():
    with pytest.raises(TakeoffError, match="row 3"):
        load_takeoff_text(sheet(
            "QT-01,Doors,Joinery,count,144,,,,,,,1,no,0,,650,",
            "QT-02,Slab,Substructure,box,1,36,18,,,,,1,m3,3,0.5,185,",
        ))


def test_count_must_be_whole():
    with pytest.raises(TakeoffError, match="not a whole number"):
        load_takeoff_text(sheet(
            "QT-01,Doors,Joinery,count,1.5,,,,,,,1,no,0,,650,"
        ))


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("1,234.50", 1234.50),
        ("$1,234.50", 1234.50),
        ("SGD 185", 185.0),
        ("sgd185", 185.0),
        ("(250)", -250.0),
        (" 0.225 ", 0.225),
    ],
)
def test_parse_number_handles_spreadsheet_formats(raw, expected):
    assert parse_number(raw, "test") == pytest.approx(expected)


def test_parse_number_rejects_words():
    with pytest.raises(TakeoffError, match="not a number"):
        parse_number("soon", "test")


def test_parse_count():
    assert parse_count("96", "test") == 96
    with pytest.raises(TakeoffError):
        parse_count("9.6", "test")


def test_headers_are_case_and_space_insensitive():
    text = (
        " ID , Description , Trade , Shape , Unit , Count \n"
        "A,Doors,Joinery,count,no,12\n"
    )
    takeoff = load_takeoff_text(text)
    assert takeoff.lines[0].net_quantity() == 12.0
