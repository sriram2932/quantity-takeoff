# quantity-takeoff

I built this because measuring quantities off a drawing is where a BOQ
starts, and it is also where small arithmetic slips turn into wrong
orders. A slab measured 5 percent light is a concrete truck short on
pour day. Tiles ordered without wastage or box sizes mean a second
delivery and a different batch shade.

So this tool takes the dimension sheet I would write anyway, one row per
measured item with the dimensions in metres, and does the arithmetic
the same way every time. Each line names a shape, and the shape decides
the formula: a box for slabs, beams and pile caps, a cylinder for bored
piles, a wall area less openings for blockwork and paint, a battered
trench for drainage excavation, and so on. It then adds wastage, rounds
the order quantity up to pack sizes like tile boxes or membrane rolls,
and prices the net quantity into a BOQ CSV if I give it rates.

## What it does

- Measures 25 sample lines across 8 trades from one CSV dimension sheet.
- Eight shapes: `box`, `cylinder`, `area`, `wall_area`, `wall_volume`,
  `trench`, `linear` and `count`, each with its formula printed in the
  report so the measurement can be checked line by line.
- Deducts openings (windows, doors) from area and wall lines, and
  refuses a line where the openings are bigger than the wall.
- A `factor` column for the two conversions I kept doing by hand:
  reinforcement in kg per m3 of concrete, and bulking on excavation
  that is measured in the ground but carted away loose.
- Wastage per line, then order quantities rounded up to pack sizes:
  0.5 m3 concrete increments, 1.44 m2 tile boxes, 20 m2 membrane rolls,
  6 m pipe lengths, 1 tonne rebar bundles.
- Totals by trade and unit. Quantities only add up inside the same
  unit, so m3 of concrete never gets added to m2 of tiling.
- Optional rates. The priced amount uses the net measured quantity,
  the way a BOQ is priced. The order quantity is for ordering, and the
  report keeps the two apart.
- Text, Markdown and JSON reports, plus a priced BOQ CSV export that
  feeds the other tools in this portfolio.
- A `calc` command for one item on the spot, no sheet needed.

## The sample project

The sample data is a made up 4-storey residential block, 48 units, on a
36 m by 18 m footprint. The dimension sheet in
`data/sample_dimensions.csv` is an extract of the measurement, not the
whole building, so it shows every shape working without pretending to
be a complete BOQ. The dimensions and rates are sample figures for
showing the tool, not prices to build from.

Real results from running it on that sheet:

- 25 measured lines across 8 trades, priced total SGD 1,760,390.45.
- Bulk excavation comes to 972.00 m3 loose once the 1.25 bulking factor
  is applied, and the battered drainage trench adds 87.48 m3.
- 96 bored piles at 600 mm diameter and 18 m deep measure 488.58 m3
  and are the biggest priced line at SGD 205,203.81.
- Suspended slabs measure 583.20 m3 of concrete and, on the same
  dimensions with a factor of 105 kg per m3, 61,236 kg of
  reinforcement. Columns carry 160 kg per m3, so 62.21 m3 of column
  concrete is 9,953.28 kg of steel. Together the order quantity rounds
  up to 74 tonnes.
- External block walls are 108 m of perimeter by 13.6 m high, less
  412 m2 of windows and doors, giving 1,056.80 m2 net and 1,109.64 m2
  to order with 5 percent wastage.
- Floor tiles net 1,512.00 m2 across the 48 units. With 10 percent
  wastage that is 1,663.20 m2, which is exactly 1,155 boxes of
  1.44 m2, so the pack rounding adds nothing on that line. The roof
  membrane is the opposite case: 648.00 m2 net, 680.40 m2 with
  wastage, and 35 rolls of 20 m2 means ordering 700.00 m2.

## How to run it

```bash
pip install -r requirements-dev.txt
python -m quantity_takeoff takeoff data/sample_dimensions.csv
python -m quantity_takeoff summary data/sample_dimensions.csv
python -m quantity_takeoff calc wall_area --length 108 --height 13.6 --openings 412 --unit m2 --wastage 5 --rate 98
```

Write the reports to files instead:

```bash
python -m quantity_takeoff takeoff data/sample_dimensions.csv --format markdown --output examples/takeoff_report.md --csv examples/priced_boq.csv
python -m quantity_takeoff takeoff data/sample_dimensions.csv --format json --output examples/takeoff.json
```

Bad input exits with code 2 and says which line and column is wrong.

## The dimension sheet

One row per measured item. Required columns are `id`, `description`,
`trade`, `shape` and `unit`. The rest are filled in as the shape needs
them and left blank where they do not apply. Dimensions are in metres.

```csv
id,description,trade,shape,count,length_m,width_m,height_m,diameter_m,top_width_m,openings_m2,factor,unit,wastage_pct,pack_size,rate_sgd,note
QT-08,"Suspended slabs 225 mm thick, including roof",Superstructure,box,4,36,18,0.225,,,,1,m3,3,0.5,195,
QT-11,Reinforcement to suspended slabs,Superstructure,box,4,36,18,0.225,,,,105,kg,2,1000,1.85,Factor is kg per m3
QT-14,"External block walls, less windows and doors",Walls,wall_area,1,108,,13.6,,,412,1,m2,5,,98,Length is the perimeter
```

The shapes and what they need:

| Shape | Dimensions | Formula |
|---|---|---|
| `box` | length, width, height | count x length x width x height |
| `cylinder` | length, diameter | count x pi x (diameter / 2)^2 x length |
| `area` | length, width | count x (length x width - openings) |
| `wall_area` | length, height | count x (length x height - openings) |
| `wall_volume` | length, height, width | count x (length x height - openings) x width |
| `trench` | length, width, top width, height | count x length x height x (width + top width) / 2 |
| `linear` | length | count x length |
| `count` | none | count |

For `wall_volume` the width is the wall thickness. For `trench` the
width is the trench bottom, the top width is where the battered sides
meet the ground, and the height is the depth. Openings are per item,
so 96 bathroom walls each deduct their own door.

Numbers may carry commas, a dollar sign or an SGD prefix, because that
is how they arrive from spreadsheets. `scripts/make_sample_data.py`
rebuilds the sample sheet; it is only for the sample data, it is not
part of the tool.

## Tests

```bash
python -m pytest -q
```

65 tests passing. They cover every shape formula, openings deductions,
the factor conversions, wastage and pack rounding, the loader and its
error messages, all four report formats, the CLI, and the sample
headline numbers worked out by hand.

## Honest scope

This measures what I tell it. It does not read drawings, and it cannot
know that I forgot a beam or measured the wrong grid line. The
reinforcement factors and wastage percentages are rules of thumb I put
in the sheet, not a bar bending schedule or a cutting list. Rates are
sample figures. What it does guarantee is that the arithmetic from
dimensions to quantities to order amounts is done the same way every
time, and that every line shows its formula so another person can
check the measurement.

## Why I built it

Quantity surveying is my trade, and measurement is the part of it that
everything else prices from. This sits with my other cost tools:
boq-compare checks priced BOQs against each other, project-cashflow
spreads a BOQ over a programme, and this one produces the quantities
that go into the BOQ in the first place.

MIT licence. Written by Sriram Balasubramanian.
