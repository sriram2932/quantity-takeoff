"""Data model for a quantity takeoff.

A takeoff line is one measured item: an element, a shape, the dimensions
taken off the drawing, and the quantity that falls out of them. The shape
decides which dimensions are needed and how the quantity is worked out.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

# Shape name -> (dimensions it needs, plain words for the formula).
# Dimensions are column names without the _m suffix.
SHAPES: dict[str, tuple[tuple[str, ...], str]] = {
    "box": (("length", "width", "height"), "count x length x width x height"),
    "cylinder": (("length", "diameter"), "count x pi x (diameter / 2)^2 x length"),
    "area": (("length", "width"), "count x (length x width - openings)"),
    "wall_area": (("length", "height"), "count x (length x height - openings)"),
    "wall_volume": (
        ("length", "height", "width"),
        "count x (length x height - openings) x width (the wall thickness)",
    ),
    "trench": (
        ("length", "width", "top_width", "height"),
        "count x length x height (depth) x (width + top width) / 2",
    ),
    "linear": (("length",), "count x length"),
    "count": ((), "count"),
}

DIMENSION_FIELDS = ("length", "width", "height", "diameter", "top_width")


class TakeoffError(ValueError):
    """Raised when a takeoff line or file does not add up."""


@dataclass
class TakeoffLine:
    """One measured item from a dimension sheet."""

    id: str
    description: str
    trade: str
    shape: str
    unit: str
    count: int = 1
    length: float | None = None
    width: float | None = None
    height: float | None = None
    diameter: float | None = None
    top_width: float | None = None
    openings: float = 0.0  # m2 of doors, windows and the like to deduct
    factor: float = 1.0  # e.g. rebar kg per m3, or a bulking factor
    wastage_pct: float = 0.0
    pack_size: float | None = None  # order in multiples of this, e.g. a tile box
    rate: float | None = None  # SGD per unit, optional
    note: str = ""

    def __post_init__(self) -> None:
        self.id = self.id.strip()
        self.description = self.description.strip()
        self.trade = self.trade.strip()
        self.shape = self.shape.strip().lower()
        self.unit = self.unit.strip()
        if not self.id:
            raise TakeoffError("a takeoff line needs an id")
        if not self.description:
            raise TakeoffError(f"{self.id}: description is empty")
        if not self.trade:
            raise TakeoffError(f"{self.id}: trade is empty")
        if self.shape not in SHAPES:
            known = ", ".join(sorted(SHAPES))
            raise TakeoffError(f"{self.id}: unknown shape {self.shape!r} (known: {known})")
        if not self.unit:
            raise TakeoffError(f"{self.id}: unit is empty")
        if not isinstance(self.count, int) or self.count < 1:
            raise TakeoffError(f"{self.id}: count must be a whole number of 1 or more")
        needed, _ = SHAPES[self.shape]
        for name in needed:
            value = getattr(self, name)
            if value is None:
                raise TakeoffError(f"{self.id}: shape {self.shape} needs {name}_m")
            if value <= 0:
                raise TakeoffError(f"{self.id}: {name}_m must be more than zero")
        for name in DIMENSION_FIELDS:
            value = getattr(self, name)
            if value is not None and value <= 0:
                raise TakeoffError(f"{self.id}: {name}_m must be more than zero")
        if self.openings < 0:
            raise TakeoffError(f"{self.id}: openings_m2 cannot be negative")
        if self.openings and self.shape not in ("area", "wall_area", "wall_volume"):
            raise TakeoffError(
                f"{self.id}: openings only deduct from area, wall_area and wall_volume"
            )
        if self.factor <= 0:
            raise TakeoffError(f"{self.id}: factor must be more than zero")
        if not 0 <= self.wastage_pct <= 50:
            raise TakeoffError(f"{self.id}: wastage_pct must be between 0 and 50")
        if self.pack_size is not None and self.pack_size <= 0:
            raise TakeoffError(f"{self.id}: pack_size must be more than zero")
        if self.rate is not None and self.rate < 0:
            raise TakeoffError(f"{self.id}: rate_sgd cannot be negative")
        # Work the quantity out once here so a bad line fails at load time,
        # not halfway through a report.
        self.net_quantity()

    def gross_area(self) -> float | None:
        """Face area before openings, for the shapes that deduct them."""
        if self.shape == "area":
            return self.length * self.width
        if self.shape in ("wall_area", "wall_volume"):
            return self.length * self.height
        return None

    def net_quantity(self) -> float:
        """Quantity measured off the drawing, before wastage.

        The factor is applied here, so a rebar line measured as a concrete
        volume with a factor of 110 kg per m3 comes out in kg, and an
        excavation line with a bulking factor of 1.25 comes out loose.
        """
        if self.shape == "box":
            one = self.length * self.width * self.height
        elif self.shape == "cylinder":
            one = math.pi * (self.diameter / 2) ** 2 * self.length
        elif self.shape in ("area", "wall_area", "wall_volume"):
            gross = self.gross_area()
            if self.openings >= gross:
                raise TakeoffError(
                    f"{self.id}: openings ({self.openings:g} m2) are not smaller "
                    f"than the face area ({gross:g} m2)"
                )
            one = gross - self.openings
            if self.shape == "wall_volume":
                one *= self.width
        elif self.shape == "trench":
            one = self.length * self.height * (self.width + self.top_width) / 2
        elif self.shape == "linear":
            one = self.length
        else:  # count
            one = 1.0
        return self.count * one * self.factor

    def quantity_with_wastage(self) -> float:
        return self.net_quantity() * (1 + self.wastage_pct / 100)

    def order_quantity(self) -> float:
        """What to actually order: wastage added, then rounded up to packs."""
        needed = self.quantity_with_wastage()
        if self.pack_size:
            packs = math.ceil(needed / self.pack_size - 1e-9)
            return packs * self.pack_size
        return needed

    def packs(self) -> int | None:
        if not self.pack_size:
            return None
        return math.ceil(self.quantity_with_wastage() / self.pack_size - 1e-9)

    def amount(self) -> float | None:
        """Priced amount on the net quantity, the way a BOQ is priced."""
        if self.rate is None:
            return None
        return self.net_quantity() * self.rate

    def formula(self) -> str:
        return SHAPES[self.shape][1]


@dataclass
class Takeoff:
    """A whole dimension sheet, checked as a set."""

    lines: list[TakeoffLine] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.lines:
            raise TakeoffError("the dimension sheet has no lines")
        seen: set[str] = set()
        for line in self.lines:
            if line.id in seen:
                raise TakeoffError(f"duplicate id {line.id!r} in the dimension sheet")
            seen.add(line.id)

    def trades(self) -> list[str]:
        return sorted({line.trade for line in self.lines})

    def totals_by_trade_and_unit(self) -> list[tuple[str, str, float, float]]:
        """(trade, unit, net quantity, order quantity), sorted.

        Quantities only add up inside the same unit. Adding m3 of concrete
        to m2 of tiling would give a number that means nothing, so the
        totals stay split by unit on purpose.
        """
        totals: dict[tuple[str, str], list[float]] = {}
        for line in self.lines:
            key = (line.trade, line.unit)
            bucket = totals.setdefault(key, [0.0, 0.0])
            bucket[0] += line.net_quantity()
            bucket[1] += line.order_quantity()
        return [
            (trade, unit, net, order)
            for (trade, unit), (net, order) in sorted(totals.items())
        ]

    def priced_total(self) -> float:
        return sum(line.amount() or 0.0 for line in self.lines)

    def unpriced(self) -> list[TakeoffLine]:
        return [line for line in self.lines if line.rate is None]

    def biggest_lines(self, limit: int = 5) -> list[TakeoffLine]:
        priced = [line for line in self.lines if line.amount() is not None]
        return sorted(priced, key=lambda line: line.amount(), reverse=True)[:limit]
