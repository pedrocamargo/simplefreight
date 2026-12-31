# Trial: the commercial vehicles of a whole model, Hobart

**The model copies of this trial, `work/model_copy` and `work/first_runs`, were deleted on 31 December 2026.** The model is `Models/hobart_07`; a script that reads a copy
needs a new one. Small results of its runs are in `work/run_results`.

Vans, rigid and articulated trucks by the package in place of the trip rates and gravity model of the Quick Response Freight
Manual, inside the Hobart model of simpletour, which assigns them with all other traffic in each iteration. Its base year is
2021, with a scenario for 2025. No bans, no charges and no gig deliveries, as Hobart has none.

```
python compare.py YEAR NAME=FOLDER ...    # vehicle km and fit to the counts of several runs
python targets.py RUN TARGETS             # the residents' calibration targets on a run's own times
python by_segment.py RUN                  # which segments of trucks the counts ask more or less of
python truck_variants.py RUN VARIANT      # other settings, calibrated to the same targets, on fixed routes
python outlines.py                        # floor area by zone from building outlines
python floor_area.py VARIANT ...          # what it changes at the counts, then: compare
python install.py files                   # then results: from work/model_copy, where all was tested, to the model
```

They use the copy of the model in `work/model_copy` and its Python environment, and aren't part of the package.

## What the counts said about the segments

The first runs met every target of vehicles, km, stops and hours, and still had a somewhat larger error at the counts than
the gravity model. `by_segment.py` showed where from: the trucks of `rigid_works` (tippers, concrete, waste) were in the wrong
places. They chose customers with weights in proportion to jobs, so hospitals, offices and shopping centres got too many of
them, and the Brooker Highway with them.

Each variant is calibrated to the same targets, and takes the fastest paths on the congested times of the first run.
RMSE at the count sites that the model doesn't use, 106 with trucks and 126 in all:

| Customers of services and works | Visits of trades to homes | Trucks | All vehicles |
| --- | ---: | ---: | ---: |
| by jobs (`jobs_power: 1`) | 20% | 41.7% | 22.9% |
| **by jobs to the power 0.5, as deliveries** | 55% | **35.2%** | **20.9%** |
| the same, but firms keep their share of the visits | 22% | 37.9% | 21.6% |
| by jobs, but homes get as many visits as with the power 0.5 | 52% | 36.5% | 21.5% |

Both things help: visits that grow less than jobs, and more visits to homes. Other changes for works trucks alone:

| Works trucks | Trucks |
| --- | ---: |
| power 0.5 | 35.2% |
| shorter trips (`time: -0.15`) | 40.9% |
| both | 34.3% |
| a quarter of the km of rigid trucks instead of half | 36.2% |
| a quarter, and power 0.5 | 33.8% |

The power is the only one that the model took: it is what deliveries had already, and the others add little to it.
The counts of 2021 were used for this choice, so they are no longer a blind test of it.

## The model as installed, 30 December 2026

Full runs of both years, with the power 0.5 for the customers of services and works. RMSE at the sites that the model
doesn't use, and the ratio of the errors with its 90% range over the sites:

| | Before | Now | Ratio |
| --- | ---: | ---: | --- |
| 2021, trucks | 41.1% | 36.7% | 0.89 (0.84 to 0.94) |
| 2021, all vehicles | 22.1% | 22.1% | 1.00 (0.98 to 1.02) |
| 2025, trucks | 35.1% | 35.1% | 1.00 (0.96 to 1.05) |
| 2025, all vehicles | 21.9% | 22.3% | 1.01 (0.99 to 1.04) |

The gain for all vehicles that the fixed routes promised (20.9%) didn't hold once cars could change route.

- **Targets of the commercial vehicles:** vehicles and km within 0.5%, on the run's own times.
- **Targets of the residents:** 279 of 281 within 1%, the worst at 1.7%. They were not calibrated again.
- **Sizes of the firms:** those around Lyon, by industry, as no Australian table was at hand. The jobs of each zone are
  Hobart's.

## Floor area from Overture's places and buildings

Tested on 30 December 2026 with release 2026-12-16.0, and not used: 13,941 places that can be firms, each given the building
it is in, or the nearest within 30 m, shared equally with the other places there.

- **Single firms: no.** 73% of the places in a building share it, and other fair rules change the area of 54% of the places by
  more than a quarter. The Royal Hobart Hospital gets 892 m², and the zinc works 1% to 2% of its site.
- **Zones by industry: no better than a count of places.** Spreading the jobs of each industry over the 35 areas (SA2) by
  this floor area puts 23% of them in the wrong one, and by the number of places 21%. Jobs by zone are modelled, so
  nothing finer could be tested.
- **Missing:** half of the area of industrial buildings has no place at all.
- **The outlines themselves are good:** within 15% of Tasmania's own (theLIST, CC BY 3.0 AU) around seven large sites. They can
  give the area of commercial and industrial buildings by zone, without a link to firms.
- **Licence:** the buildings are under the ODbL, so a published table of areas made from them likely has to be too.

## Floor area by zone from Tasmania's building outlines

The mark, set before any run: floor area earns its place if the error at the truck counts of 2021 falls, with the whole 90%
range of the ratio below 1, on the same routes and with the same targets, and if that of 2025 doesn't rise. Three uses are
tested against it: the size of the firms that get deliveries and visits, the same and the fleets of firms, and the place of
the jobs of an area among its zones. Everything else tried is only a hint.

**It fails the mark, so the model keeps its jobs.** `floor_area.py` uses 8,496 outlines of theLIST (State of Tasmania, CC BY
3.0 AU), by type of building. `outlines.py` puts their totals by zone in the zones layer of the trial copy, and nowhere else.
Every industry keeps its deliveries and visits, and only their places change. RMSE of trucks, and its ratio to that of the
present settings with the 90% range over the sites:

| | 2021, 106 sites | Ratio | 2025, 105 sites | Ratio |
| --- | ---: | --- | ---: | --- |
| Present settings, on fixed routes | 36.2% | | 34.2% | |
| the same with two other seeds | 36.6%, 36.2% | 1.01, 1.00 | 34.2%, 34.1% | 1.00, 1.00 |
| **Area for deliveries and visits** | 35.9% | 0.99 (0.98 to 1.00) | 34.2% | 1.00 (0.99 to 1.01) |
| **the same, and for fleets** | 38.8% | 1.07 (1.02 to 1.12) | 34.4% | 1.00 (0.94 to 1.09) |
| **Jobs placed among the zones of an area by it** | 39.1% | 1.08 (1.05 to 1.11) | 35.0% | 1.02 (1.00 to 1.06) |

The first is no better than another seed. With floors from Overture's heights, a power of 1, or industrial buildings only, it
fails too.

- **The area does say something else than the jobs.** They agree by area (correlation of 0.77 for industry and 0.82 for shops
  and offices), but 32% of the industrial jobs move to another zone when placed by buildings. The Census jobs
  that the model has are by area, so nothing says which is right.
- **The counts can't say it either.** The Brooker Highway has a fifth more trucks than counted in 2021, so whatever takes
  trucks off it looks better. Jobs spread over the city like households, half of them in the wrong area, give the lowest
  error of all in 2021 (28.5%), and a higher one in 2025 (37.2%).
- **The gain of the installed model isn't of that kind.** Without the Brooker, the error of trucks in 2021 also fell, from
  41.1% to 36.6%.

**Where the jobs of a city aren't known by area,** the outlines are a poor stand-in: they put 33% of the jobs in the wrong one
of the 35 areas, 27% with floors, against 21% for a count of Overture's places, which also tell the industry, and 50% for
households. The error of trucks in 2021 is then 46.6%.
