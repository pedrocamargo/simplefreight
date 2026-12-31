# São Paulo trial: goods tours from a survey, checked against truck counts

**The model copies of this trial, `project/`, were deleted on 31 December 2026.** The model is `Models/Sao_Paulo`; a script that reads a copy
needs a new one.

simplefreight with rates, stops, distances and hours estimated from the freight survey of São Paulo's businesses, beside
the gravity step of the São Paulo model. The model itself is only read. **Goods only: the survey has no trades or
services**, so vans here are goods vans, and nothing checks them, as the counts don't separate vans from cars.

```
python zones.py              # jobs by industry into the zone table of a copy of the project database
python survey.py             # settings.yml and targets.csv; `survey.py test` tries the generation formulas
python run.py sequential     # calibrated.yml; stop by stop
python run.py planned        # planned.yml; delivery tours
python check.py load         # both and the gravity step on the paths of the saved run: about 20 minutes
python check.py compare
python run.py held           # as sequential, with the stops of the zones held to their sizes; checked with held.py
python check.py local        # only where local trucks dominate; with `load avoid=1`, `local avoid=1`, other routes
```

## Data

- **Survey:** CET's freight survey of 2015-16, 3,001 businesses of the city. Its download states no licence: check it
  before publishing any value from it, those of the .yml files included.
- **Zones:** RAIS 2023, 369,836 establishments with employees, placed by postcode: 99.6% of them fall in a zone. The
  totals are 22 columns of the zone table, with descriptions, and the settings only name them.
- **Counts:** those of the model's own validation, without buses.

## What the survey says, and how it is read

- **A shipment is a vehicle leaving**, not a delivery: in firms with one vehicle that carry their own goods, shipments a
  day equal trips a day in 71% of cases, whatever the stops.
- **Tours follow the square root of a site's jobs, by industry.** In firms left out of the fit, this explains 51% of the
  variation in truck tours, against 17% for the total of jobs and 43% for jobs by industry. For vans it explains only 8%.
- **The fleets' answers don't add up.** Their trips times their stops give 479,000 deliveries a day by small trucks in the
  region. What businesses say they receive gives about 178,000, 73% of them from within the region. A few large carriers
  make most of the difference, so receipts set the number of deliveries, and the fleets only where tours start.
- **Deliveries thin out with time from the depot**, by 0.048 a minute for trucks (90% range 0.036 to 0.060) and 0.082 for
  vans (0.075 to 0.090). Each truck size alone has too few firms to tell.

| Segment | Deliveries a day | Tours a day | Stops a tour | Km a trip | Firms behind stops and km |
| --- | --- | --- | --- | --- | --- |
| Goods vans | 282,000 | 53,000 | 5.3 | 8.7 | 714 |
| Small trucks (VUC, toco) | 150,000 | 17,000 | 8.6 | 12.3 | 85 |
| Medium trucks | 46,000 | 19,000 | 2.4 | 31.8 | 20 |
| Large trucks | 6,000 | 600 | 10.2 | 6.9 | 41 |

Assumed, not estimated: the minutes at a stop, the effect of the hours worked on going on, and that the rates of the city
hold in the other 38 municipalities. Deliveries from outside the region are external traffic, which the model has.

## Tours beside what firms state

Only the means of the sequential tours were calibrated. Their spread comes out close by itself: quartiles of km a tour for
small trucks are 47, 94 and 164, against 50, 100 and 150 stated. Delivery tours, not calibrated, are all alike (8, 9 and 9
stops against 2, 7 and 15) and too short for medium trucks (58 km against 109). Neither reaches the hours of the survey in
full: small trucks still have 12 points too little of their km at midday.

## Against the counts

Trucks only, the same external trucks in all three, and paths at the road times of the model's saved run. Error is the
RMSE. The scaled error is on roads left out while one factor for the internal trucks is fitted on the others.

| Counts | Trucks | Model / count | Error | Scaled error |
| --- | --- | --- | --- | --- |
| Highways, day, 172 sites | Gravity | 0.85 | 3,717 | 4,169 |
| | Sequential tours | 0.85 | 3,662 | 4,027 |
| | Delivery tours | 0.81 | 3,728 | 3,959 |
| City streets, 8 to 10 am, 165 sites | Gravity | 1.22 | 181 | 133 |
| | Sequential tours | 1.67 | 238 | 136 |
| | Delivery tours | 1.04 | 153 | 135 |
| City streets, 5 to 7 pm, 188 sites | Gravity | 0.94 | 130 | 132 |
| | Sequential tours | 1.35 | 153 | 132 |
| | Delivery tours | 1.31 | 151 | 132 |

- **On highways the tours are slightly better in place**: 3% to 7% less scaled error over the day. Two thirds of the
  trucks counted there are external, the same in all three, so the counts say little about any of them.
- **On city streets none puts local trucks on the right streets.** The best factor for internal trucks is 0 to 0.23, that
  is, nearly leaving them out. In the evening peak nothing predicts the counts (r 0.17 to 0.26).
- **The gravity step had the same survey**: its totals and trip lengths come from it. It wasn't scaled to these counts.
- **The first version had far too many trucks**, 2.6 to 4.2 times the counts on city streets, with the deliveries that
  fleets state. The change to receipts uses the survey alone, but was made after seeing those counts, so the levels here
  are not an independent test.
- No reassignment: the gravity trucks on these paths are 1.003 of the assigned ones (r 0.998).

### Only where local trucks dominate

The sites where external trucks are under a third of the modelled ones, which leaves few highways. The error is of square
roots, on roads left out, as a few large counts would decide it otherwise. *By class of road* puts the same trucks on
every road of a class: a model that places trucks should beat it.

| City streets, 8 to 10 am, about 155 sites | Rank correlation | Scaled error | Over gravity's, 90% range |
| --- | --- | --- | --- |
| Gravity | 0.50 | 4.90 | |
| Sequential tours | 0.27 | 5.60 | 1.10 to 1.18 |
| Delivery tours | 0.33 | 5.49 | 1.09 to 1.15 |
| By class of road | 0.59 | 4.71 | 0.88 to 1.02 |
| *Trucks avoid small roads:* gravity | 0.61 | 4.15 | |
| Sequential tours | 0.41 | 4.88 | 1.11 to 1.24 |
| Delivery tours | 0.49 | 4.75 | 1.09 to 1.19 |

- **The tours are 9% to 18% worse than gravity here**, and no better than it on the 29 highway sites. The small gain over all
  highways, above, came with external trucks that are the same in all three.
- **Holding each zone's stops to its size helps little** (`held.py`, the package's `zone_stops`): 1.07 to 1.18 times
  gravity's error in the morning instead of 1.10 to 1.22, and 1.02 to 1.06 in the evening instead of 1.03 to 1.08. In
  Chicago it closed the gap, but there the sizes were the gravity step's zone totals. Here they come from the survey, so
  what is left is in the sizes, not in how tours use them.
- **Routes matter as much as the demand model** (below). The order of the models stays.
- **A volume by class of road does as well as any of them** on these counts, which are of two hours of one day.

### Which routes do trucks take?

`check.py routes` compares route costs with the gravity trucks, on the same sites for all (city streets where local trucks
dominate on all of them, 142 in the evening). The range is of the error over that of the shortest paths, 90%.

| Trucks' cost of small roads | 8 to 10 am | 5 to 7 pm |
| --- | --- | --- |
| Shortest paths, with the city's truck bans | 4.92 | 4.53 |
| A share: minutes felt 1.12 to 1.41 times as long | 4.53 (0.88 to 0.96) | 4.22 (0.85 to 0.97) |
| 1.25 to 2 times | 4.17 (0.79 to 0.90) | 4.09 (0.77 to 0.96) |
| 1.56 to 4 times | 4.06 (0.76 to 0.87) | 4.20 (0.79 to 0.99) |
| Fixed: up to 1 minute per km | 4.76 (0.93 to 1.01) | 4.30 (0.88 to 0.98) |
| 2 minutes | 4.40 (0.85 to 0.94) | 4.20 (0.82 to 0.97) |
| 4 minutes | 4.27 (0.81 to 0.93) | 4.16 (0.78 to 0.98) |
| Half the tolls | 5.00 (1.01 to 1.03) | 4.54 (1.00 to 1.01) |

Trucks do avoid small streets here. A share does about as well as a fixed cost, with less extreme values. The strengths are
guesses, compared on the counts, and nothing was reassigned. On the highways no cost tells the models apart.

### Which zones make the truck trips?

`density.py` changes the trip ends of the gravity step by zone and keeps their total. Errors as above, on paths that avoid
small roads (`avoid=1`), and in brackets the 90% range over the model's own rates.

| Trips per job and household | City streets, 8 to 10 am, 151 sites | City streets, evening peak, 121 | Highways, 8 to 10 am, 37 |
| --- | --- | --- | --- |
| The model's | 4.18 | 4.43 | 8.19 |
| Times the zone effects of the Swiss van model | 3.78 (0.87 to 0.94) | 4.31 (0.94 to 0.99) | 8.34 (0.97 to 1.06) |
| Three times where there are at most 100 people and 100 jobs per km² (132 zones) | 4.17 (1.00) | no change | 8.22 (1.00 to 1.01) |
| **Half where there are over 3,000 jobs per km² and fewer than two people a job** (1,009 zones) | 3.79 (0.87 to 0.95) | 4.32 (0.94 to 0.99) | 8.31 (0.97 to 1.05) |
| Both of these | 3.79 (0.87 to 0.95) | 4.32 (0.94 to 0.99) | 8.35 (0.97 to 1.06) |

**A job in a dense area makes fewer truck trips.** On city streets in the morning the model has 1.30 times the trucks counted,
and 1.18 with it. Half is a guess, not fitted.
