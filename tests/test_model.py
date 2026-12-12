import math

import pytest

from quantity_takeoff.model import Takeoff, TakeoffError, TakeoffLine


def line(**overrides):
    base = dict(
        id="T1",
        description="Test item",
        trade="Concrete",
        shape="box",
        unit="m3",
        count=1,
        length=2.0,
        width=3.0,
        height=0.5,
    )
    base.update(overrides)
    return TakeoffLine(**base)


def test_box_volume():
    assert line().net_quantity() == pytest.approx(3.0)


def test_box_count_multiplies():
    assert line(count=24).net_quantity() == pytest.approx(72.0)


def test_cylinder_volume():
    pile = line(shape="cylinder", length=18, width=None, height=None,
                diameter=0.6, count=96)
    assert pile.net_quantity() == pytest.approx(math.pi * 0.3**2 * 18 * 96)


def test_area_deducts_openings():
    floor = line(shape="area", length=10, width=4, height=None, openings=6)
    assert floor.net_quantity() == pytest.approx(34.0)


def test_wall_area_deducts_openings_per_wall():
    wall = line(shape="wall_area", length=6.4, width=None, height=2.4,
                openings=1.2, count=96, unit="m2")
    assert wall.net_quantity() == pytest.approx(96 * (6.4 * 2.4 - 1.2))


def test_wall_volume_uses_thickness():
    core = line(shape="wall_volume", length=64, width=0.2, height=13.6,
                openings=18)
    assert core.net_quantity() == pytest.approx((64 * 13.6 - 18) * 0.2)


def test_trench_is_a_trapezoid():
    trench = line(shape="trench", length=108, width=0.6, top_width=1.2,
                  height=0.9)
    assert trench.net_quantity() == pytest.approx(108 * 0.9 * 0.9)


def test_linear_and_count():
    pipe = line(shape="linear", length=108, width=None, height=None, unit="m")
    assert pipe.net_quantity() == pytest.approx(108.0)
    doors = line(shape="count", length=None, width=None, height=None,
                 count=144, unit="no")
    assert doors.net_quantity() == 144.0


def test_factor_turns_concrete_into_rebar():
    rebar = line(count=4, length=36, width=18, height=0.225, factor=105,
                 unit="kg")
    assert rebar.net_quantity() == pytest.approx(4 * 36 * 18 * 0.225 * 105)


def test_factor_bulking_for_excavation():
    dig = line(length=36, width=18, height=1.2, factor=1.25)
    assert dig.net_quantity() == pytest.approx(972.0)


def test_wastage_and_order_quantity():
    tiles = line(shape="area", length=7.5, width=4.2, height=None, count=48,
                 unit="m2", wastage_pct=10, pack_size=1.44)
    assert tiles.net_quantity() == pytest.approx(1512.0)
    assert tiles.quantity_with_wastage() == pytest.approx(1663.2)
    # 1663.2 / 1.44 = 1155 boxes exactly, so no rounding up past that.
    assert tiles.packs() == 1155
    assert tiles.order_quantity() == pytest.approx(1663.2)


def test_order_quantity_rounds_up_to_packs():
    membrane = line(shape="area", length=36, width=18, height=None, unit="m2",
                    wastage_pct=5, pack_size=20)
    assert membrane.quantity_with_wastage() == pytest.approx(680.4)
    assert membrane.packs() == 35
    assert membrane.order_quantity() == pytest.approx(700.0)


def test_no_pack_size_means_order_is_wastage_quantity():
    item = line(wastage_pct=5)
    assert item.packs() is None
    assert item.order_quantity() == pytest.approx(item.quantity_with_wastage())


def test_amount_prices_the_net_quantity_not_the_order_quantity():
    item = line(wastage_pct=10, pack_size=1, rate=100)
    assert item.amount() == pytest.approx(300.0)


def test_amount_is_none_without_a_rate():
    assert line().amount() is None


def test_openings_must_be_smaller_than_the_face():
    with pytest.raises(TakeoffError, match="openings"):
        line(shape="wall_area", length=4, width=None, height=3, openings=12,
             unit="m2")


def test_openings_rejected_on_box():
    with pytest.raises(TakeoffError, match="openings only deduct"):
        line(openings=2)


def test_missing_dimension_for_shape():
    with pytest.raises(TakeoffError, match="needs height_m"):
        line(height=None)


def test_unknown_shape_lists_known_shapes():
    with pytest.raises(TakeoffError, match="unknown shape"):
        line(shape="sphere")


@pytest.mark.parametrize(
    "overrides",
    [
        {"count": 0},
        {"count": -2},
        {"length": 0},
        {"width": -1},
        {"factor": 0},
        {"wastage_pct": -1},
        {"wastage_pct": 51},
        {"pack_size": 0},
        {"rate": -5},
        {"id": "  "},
        {"description": ""},
        {"trade": ""},
        {"unit": ""},
    ],
)
def test_bad_lines_are_refused(overrides):
    with pytest.raises(TakeoffError):
        line(**overrides)


def test_shape_and_text_are_normalised():
    item = line(shape=" BOX ", trade=" Concrete ")
    assert item.shape == "box"
    assert item.trade == "Concrete"


def test_takeoff_totals_split_by_unit():
    takeoff = Takeoff([
        line(id="A", trade="Finishes", shape="area", length=10, width=4,
             height=None, unit="m2"),
        line(id="B", trade="Finishes", shape="linear", length=30, width=None,
             height=None, unit="m"),
        line(id="C", trade="Finishes", shape="area", length=5, width=4,
             height=None, unit="m2"),
    ])
    totals = {(trade, unit): net for trade, unit, net, _ in
              takeoff.totals_by_trade_and_unit()}
    assert totals[("Finishes", "m2")] == pytest.approx(60.0)
    assert totals[("Finishes", "m")] == pytest.approx(30.0)


def test_takeoff_rejects_duplicate_ids_and_empty_sheet():
    with pytest.raises(TakeoffError, match="duplicate id"):
        Takeoff([line(id="A"), line(id="A")])
    with pytest.raises(TakeoffError, match="no lines"):
        Takeoff([])


def test_priced_total_and_unpriced():
    takeoff = Takeoff([
        line(id="A", rate=100),
        line(id="B"),
        line(id="C", rate=50),
    ])
    assert takeoff.priced_total() == pytest.approx(450.0)
    assert [item.id for item in takeoff.unpriced()] == ["B"]


def test_biggest_lines_worst_first_and_priced_only():
    takeoff = Takeoff([
        line(id="A", rate=10),
        line(id="B", rate=100),
        line(id="C"),
    ])
    assert [item.id for item in takeoff.biggest_lines()] == ["B", "A"]
