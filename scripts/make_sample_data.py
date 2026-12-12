"""Build the sample dimension sheet.

The project is made up: a 4-storey residential block, 48 units, on a
36 m by 18 m footprint. The sheet is an extract of the measurement, not
the whole building, so the lines show each shape working without
pretending to be a complete BOQ. Dimensions and rates are sample figures
for showing the tool, not prices to build from.

Run from the repo root: python scripts/make_sample_data.py
"""

import csv
from pathlib import Path

COLUMNS = [
    "id", "description", "trade", "shape", "count", "length_m", "width_m",
    "height_m", "diameter_m", "top_width_m", "openings_m2", "factor",
    "unit", "wastage_pct", "pack_size", "rate_sgd", "note",
]

# id, description, trade, shape, count, length, width, height, diameter,
# top_width, openings, factor, unit, wastage, pack, rate, note
ROWS = [
    ("QT-01", "Bulk excavation to formation level, cart away loose",
     "Earthworks", "box", 1, 36, 18, 1.2, "", "", "", 1.25, "m3", 0, "",
     28, "Factor 1.25 is bulking: measured in the ground, carted loose"),
    ("QT-02", "Trench excavation for external drainage, battered sides",
     "Earthworks", "trench", 1, 108, 0.6, 0.9, "", 1.2, "", 1, "m3", 0, "",
     34, "Length is the site perimeter; width is the trench bottom"),
    ("QT-03", "Bored piles 600 mm diameter", "Substructure", "cylinder",
     96, 18, "", "", 0.6, "", "", 1, "m3", 3, 0.5, 420,
     "Length is the pile depth"),
    ("QT-04", "Pile caps, grade 35 concrete", "Substructure", "box",
     24, 2.4, 2.4, 1.0, "", "", "", 1, "m3", 3, 0.5, 185, ""),
    ("QT-05", "Ground beams, grade 35 concrete", "Substructure", "box",
     40, 8.4, 0.3, 0.6, "", "", "", 1, "m3", 3, 0.5, 185, ""),
    ("QT-06", "Ground floor slab 200 mm thick", "Substructure", "box",
     1, 36, 18, 0.2, "", "", "", 1, "m3", 3, 0.5, 185, ""),
    ("QT-07", "Columns 450 x 450, all floors", "Superstructure", "box",
     96, 0.45, 0.45, 3.2, "", "", "", 1, "m3", 3, 0.5, 210,
     "24 columns a floor, 4 floors; height is floor to floor"),
    ("QT-08", "Suspended slabs 225 mm thick, including roof",
     "Superstructure", "box", 4, 36, 18, 0.225, "", "", "", 1, "m3", 3,
     0.5, 195, ""),
    ("QT-09", "Suspended beams, all floors", "Superstructure", "box",
     160, 8.4, 0.3, 0.6, "", "", "", 1, "m3", 3, 0.5, 210, ""),
    ("QT-10", "Lift and stair core walls 200 mm thick",
     "Superstructure", "wall_volume", 1, 64, 0.2, 13.6, "", "", 18, 1,
     "m3", 3, 0.5, 215, "Length is the total core wall length; openings "
     "are the doorways"),
    ("QT-11", "Reinforcement to suspended slabs", "Superstructure", "box",
     4, 36, 18, 0.225, "", "", "", 105, "kg", 2, 1000, 1.85,
     "Same dimensions as QT-08; factor is 105 kg of rebar per m3 of "
     "concrete, laps included"),
    ("QT-12", "Reinforcement to columns", "Superstructure", "box",
     96, 0.45, 0.45, 3.2, "", "", "", 160, "kg", 2, 1000, 1.85,
     "Same dimensions as QT-07; columns carry more steel, 160 kg per m3"),
    ("QT-13", "Formwork to slab soffits", "Superstructure", "area",
     4, 36, 18, "", "", "", 0, 1, "m2", 5, "", 42,
     "Column footprints not deducted; the waste allowance covers it"),
    ("QT-14", "External block walls, less windows and doors",
     "Walls", "wall_area", 1, 108, "", 13.6, "", "", 412, 1, "m2", 5, "",
     98, "Length is the building perimeter"),
    ("QT-15", "Internal partition walls, less door openings",
     "Walls", "wall_area", 1, 720, "", 3.0, "", "", 182, 1, "m2", 5, "",
     72, "Length is the total partition length over all 48 units"),
    ("QT-16", "Floor tiles to units", "Finishes", "area",
     48, 7.5, 4.2, "", "", "", 0, 1, "m2", 10, 1.44, 88,
     "One tiled area per unit; tiles come in 1.44 m2 boxes"),
    ("QT-17", "Wall tiles to bathrooms, less door opening",
     "Finishes", "wall_area", 96, 6.4, "", 2.4, "", "", 1.2, 1, "m2", 10,
     1.44, 92, "Two bathrooms a unit; length is the tiled wall run"),
    ("QT-18", "Paint to unit walls, less openings", "Finishes", "wall_area",
     48, 38, "", 2.8, "", "", 12, 1, "m2", 5, "", 14,
     "Length is the paintable wall run per unit"),
    ("QT-19", "Skirting to units", "Finishes", "linear",
     48, 34, "", "", "", "", "", 1, "m", 5, 2.4, 18,
     "Skirting comes in 2.4 m lengths"),
    ("QT-20", "Ceiling to units", "Finishes", "area",
     48, 9.6, 6.4, "", "", "", 0, 1, "m2", 5, "", 38, ""),
    ("QT-21", "Timber doors, supplied and fixed", "Joinery", "count",
     144, "", "", "", "", "", "", 1, "no", 0, "", 650,
     "Three doors a unit"),
    ("QT-22", "Aluminium windows, supplied and fixed", "Joinery", "count",
     192, "", "", "", "", "", "", 1, "no", 0, "", 780,
     "Four windows a unit"),
    ("QT-23", "Roof waterproofing membrane", "Roofing", "area",
     1, 36, 18, "", "", "", 0, 1, "m2", 5, 20, 65,
     "Membrane comes in 20 m2 rolls"),
    ("QT-24", "External drainage pipe 225 mm", "External works", "linear",
     1, 108, "", "", "", "", "", 1, "m", 3, 6, 95,
     "Pipe comes in 6 m lengths; same run as the QT-02 trench"),
    ("QT-25", "Precast kerb to car park", "External works", "linear",
     1, 86, "", "", "", "", "", 1, "m", 2, "", 55, ""),
]


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "data" / "sample_dimensions.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        writer.writerows(ROWS)
    print(f"Wrote {out} ({len(ROWS)} lines)")


if __name__ == "__main__":
    main()
