# simplefreight in the Toowoomba model

**The model copies of this trial, `runs/`, were deleted on 31 December 2026.** The model is `Models/toowoomba_07`; a script that reads a copy
needs a new one. Small results of its runs are in `work/run_results`.

28 December 2026. Two copies of the Toowoomba model, one with its gravity step for commercial vehicles and one with the
tours of simplefreight in its place. The model itself was only read.

**The values of the tours are made up** (`settings.yml`). `trial.py` scales the rates of each class so that its daily km
are those of the gravity step. So this shows whether simplefreight works in a model, not whether it is more accurate.

## What it showed

- **It works in the feedback loop.** From the road times of the saved run, the tours met the stopping rules in the 5th
  pass and the gravity step in the 3rd. The tours start further away, as those road times were made with gravity trips.
- **It takes little time:** 0.64 s a pass on 2 threads, against 0.35 s for the gravity step.
- **It fits the counts about as well**, no better. Over half of the heavy vehicles at the count sites are external
  trucks, the same in both runs, so the counts say little about either step.
- **Both have the wrong mix of trucks:** too few rigid ones and 45% to 50% too many articulated ones. The total of heavy
  vehicles, which the gravity step was scaled to, hides it. Counted rigid trucks include buses, which the model lacks,
  and the types of the external trucks are assumed to be as at the external sites.
- **The made-up start hours are too early:** more trucks from 3 to 9 am than with the gravity step, and hardly any after
  4 pm. With the tours, the volumes of all vehicles are further from the counts in 6 of the 8 periods.

| A weekday, inside the study area | Trips: gravity | Trips: tours | km per trip: gravity | km per trip: tours |
| --- | --- | --- | --- | --- |
| Light commercial | 52,900 | 81,400 | 6.4 | 4.1 |
| Rigid trucks | 14,000 | 20,900 | 6.1 | 4.1 |
| Articulated trucks | 4,900 | 9,100 | 8.4 | 4.5 |

A fifth to a third of the tours' trips stay within a zone (gravity: 1% to 3%), as deliveries make several stops in one.

| 34 sites that did not make the external trips | Counted | Gravity / count | Tours / count | RMSE: gravity | RMSE: tours |
| --- | --- | --- | --- | --- | --- |
| Light vehicles, cars included | 299,000 | 1.05 | 1.05 | 25% | 26% |
| Heavy vehicles | 37,900 | 1.00 | 0.97 | 39% | 38% |
| Rigid trucks and buses | 29,200 | 0.85 | 0.82 | 39% | 40% |
| Articulated trucks | 8,700 | 1.50 | 1.45 | 104% | 101% |

Some assignments of both runs stopped at the cap of 400 iterations, at a relative gap of up to 1.6e-5, not 1e-5.

## Rigid and articulated trucks scaled to the counts

Two more copies, `gravity_types` and `tours_types`, scale each type to the 34 sites. The external trucks have the types
counted at each station (57% rigid overall) and the rigid counts are less the scheduled buses. Both runs converged.

| Trucks a day at the 34 sites | Model / count | R² | RMSE |
| --- | --- | --- | --- |
| Articulated, gravity: before, after | 1.56, 0.98 | 0.46, 0.69 | 261, 153 |
| Articulated, tours: before, after | 1.50, 0.98 | 0.47, 0.69 | 254, 153 |
| Rigid, gravity: before, after | 0.84, 1.02 | 0.58, 0.58 | 338, 365 |
| Rigid, tours: before, after | 0.82, 1.02 | 0.57, 0.57 | 343, 362 |

The totals match because they were fitted. Articulated trucks are now on the right roads more often. Rigid trucks are
right in number and not in place, with either step.

## Is it the generation of the rigid trucks?

In part, probably. `generation.py` adjusts the rigid trucks of the gravity step to the counts, without reassignment, and
fits the trip rates again. Shortest paths on the congested times give the assigned volumes at the sites within 2%.
Every site is left out in turn, and the error is that at the sites left out:

| Changed | RMSE at the sites used | RMSE at the sites left out | 95% range of the change |
| --- | --- | --- | --- |
| One factor, as now | 357 | 374 | |
| Trip length | 334 | 355 | -23% to +13% |
| Trip rates of today's variables | 314 | 341 | -23% to +6% |
| Trip rates with detailed industry | 300 | 332 | -27% to +5% |
| Matrix adjusted to the counts, then rates with detailed industry | 348 | 369 | -3% to 0% |
| Allowing for the misses of light vehicles at the same sites | 308 | 329 | -28% to +13% |
| Detailed industry and the misses of light vehicles | 279 | 318 | -31% to +9% |

- **Better generation helps about 10%, and 34 sites can't prove it.** They ask for fewer trucks from households (a
  factor of 0.2, 0.03 to 1.6) and more from farms, mines and construction (2.9, 1.3 to 6.2). With detailed industry,
  nearly all of that goes to farms (7, 3 to 19), which may only stand for the edge of the city.
- **Light vehicles miss at many of the same sites,** such as Taylor Street and Carrington Road, which points to the
  network or the zones there. It explains about as much as generation.
- **The adjusted matrix is quick and meets the counts better** (RMSE from 357 to 236, in 0.1 s), but it changes the
  totals of the zones by only 6%: 34 counts say little about which of 350 zones the trucks come from. So rates estimated from
  it are nearly those of today.

None of these rates is in the runs above.

**Data on tour generation here:** no observed tours, survey of businesses or business register. There are jobs by
industry, known by SA2 and spread to the zones by land use, the area of industry and commerce, and households. The zone
totals are in the zone table of `runs/tours_types`, with descriptions, for the settings to name: `jobs_agriculture` to
`jobs_utilities_waste`, `land_industrial_km2`, `land_commercial_km2`, and `rigid_trips_adjusted`, of the adjusted matrix.

## Where the trucks miss

`truck_map.html` shows the trucks on every road and the miss at each count site, for both models and before the scaling
(`truck_map.py` writes it). [ROADS.md](ROADS.md) looks for the causes: rigid trucks are too few on the outer roads and too
many at the west edge of the city, and that is mostly the trips, not the roads.

## Carrington Road and its warehouses

The owner pointed out the warehousing along Carrington Road, where the model has 0.28 of the rigid trucks counted.
`warehousing.py` tries what could be wrong there, without reassignment:

- **The jobs are there.** The zones that touch the road have 23% of the industrial jobs of the study area, 32% of those in
  transport and warehousing and 35% of the industrial land.
- **More trips from them don't fix it.** Their trucks go to town by Taylor Street: twice the trips take it from 0.45 to
  0.73 of the count, but Carrington Road only to 0.35, and make Tor and James Streets worse.
- **Trucks from outside the city do, in part.** The model sends them to homes, shops and jobs alike, about 10% to the four
  warehouse zones. Sent to jobs in manufacturing, transport, warehousing and wholesale instead, Carrington Road goes to
  0.58 and Troys Road from 0.38 to 0.65.
- **That is firm for articulated trucks only.** At sites left out of the fit, their error falls from 157 to 130 a day (2%
  to 30% less). For rigid trucks it doesn't: 377 to 413, as James Street gets even more trucks than it has.
- **Where the jobs are in the west is a guess.** The census gives one total for Toowoomba - West (161 km2), and 80% of its
  industrial jobs are here in three zones by the road, 3% in the two zones west of them (281, 282), of farmland in 2021.
  Moving a quarter or a half of them there doesn't fit the counts better. Job counts by Destination Zone would settle it.

## Outside articulated trucks to goods jobs

Full runs, `gravity_goods` and `tours_goods`: the articulated trucks from outside the area go to jobs in manufacturing,
transport, warehousing and wholesale, and rigid ones stay as they were. Both converged, in 4 and 3 iterations.

| Trucks a day at the 34 sites | Model / count | R² | RMSE |
| --- | --- | --- | --- |
| Articulated, gravity: before, after | 0.98, 0.94 | 0.69, 0.80 | 153, 125 |
| Articulated, tours: before, after | 0.98, 0.94 | 0.69, 0.80 | 153, 125 |
| Rigid, gravity: before, after | 1.01, 1.01 | 0.60, 0.60 | 357, 357 |
| Rigid, tours: before, after | 1.01, 1.01 | 0.59, 0.59 | 355, 355 |

The factors of the trucks inside the area were not fitted again, so the total of the articulated ones drops a little.
(This table leaves the buses in the rigid counts and takes the volumes of the runs, so it differs a little from the one
above.)

## How the classes are assigned

`classes.py`, on the congested times of `gravity_types` unless said. **None of it explains the misses here:**

- **Tolls and value of time can't change a route.** The bypass is an entry of its own to the network (station 1003), so no
  trip chooses between it and the old road over the range. The 22.85 dollars for all trucks over 4.5 t is right for 2019.
  The model can't test a toll policy for that reason.
- **Access:** trucks may use every road that cars may, as the owner says is so below B-doubles. Two minutes more per km on
  residential, service and living streets don't matter: rigid 376 to 375 a day.
- **Hills:** trucks have the times of cars. Slower ones on slopes over 4% (made up) don't help: 377 and 162, against
  376 and 158.
- **Size in cars** (PCE), reassigned with the trips of `gravity_goods`: little. With trucks twice as large as now, the RMSE of
  rigid trucks goes from 366 to 346 and of cars and vans from 2,236 to 2,076, mostly as all volumes at the sites drop by 3% to
  4%, and that of articulated trucks from 125 to 131. With trucks as large as a car: 378, 2,312 and 120.

**A cost on small roads makes it worse** (`corridors.py`). Rigid trucks go from 376 to 420 with 0.1 minutes per km on the
smallest roads and 549 with 1: the trucks missing here are on the smaller roads. A cost on James Street alone helps when
small, 328 with 0.2 minutes per km (0.72 to 1.04 of the error), and moves too much of its traffic to Bridge Street above that.
It is one street and one site, so it may be chance.

## Rates and values from elsewhere

`transfer.py`, rigid trucks at sites left out of the fit; today 374 a day:

| Trips a job | RMSE | Change, 90% range |
| --- | --- | --- |
| Three times the manual's where there are at most 100 people and 100 jobs per km² | 334 | -17% to -4% |
| The manual's times the zone effects of the Swiss van model | 341 | -15% to -3% |
| Half the manual's where there are over 3,000 jobs per km² and fewer than two people a job (11 zones) | 380 | -2% to +5% |
| Both of these | 337 | -16% to -3% |
| Detroit's survey of 2017 | 412 | -4% to +22% |
| Estimated from Chicago's counts, on its model's tolls | 505 | +8% to +69% |
| The same with a quarter of the tolls there | 396 | -9% to +27% |

The last ones are the only rates that bring trucks to Carrington Road (0.28 to 0.65 of the count) and Troys Road (0.37 to
0.68), as they give most trips to transport and warehousing; other streets get worse.

**The first of them holds in a full run** (`density.py`, `runs/gravity_density`, from `gravity_goods`; converged in 3
iterations). Rigid trucks at the 34 sites: RMSE 366 to 328 a day (-15% to -4%), R² 0.58 to 0.61, the same total. Articulated
trucks stay as they were. The factor of 3 is a round number, chosen as the best of a few on the same counts.

`van_tours.py` drives the service vans with values estimated from Chicago's household survey, at the same km. Toowoomba's
own survey, which gave none of them, is the check:

| | Made up | Chicago's values | Toowoomba's survey (22 tours by van, 25 of trades) |
| --- | --- | --- | --- |
| Stops a tour, services and trades | 3.70, 3.05 | 1.87, 2.73 | 1.45, 1.40 |
| Median km a tour | 18.6, 21.1 | 11.5, 19.1 | 12.3, 10.3 |

Stops last very unequal times (in Chicago a median of 70 minutes and a mean of 170), which one `stop_minutes` can't show:
with the mean instead of the median, stops a tour are 1.55 and 1.83.

## All the changes together

`candidate.py`, `runs/gravity_rural`: trucks by type and external station, outside articulated trucks to goods jobs, more
rigid trips where few people live or work, and rural highways without the delay of streets with signals. A full run,
converged in 4 iterations, at the 34 sites:

| Vehicles a day | Model / count: today, all | R² | RMSE |
| --- | --- | --- | --- |
| Articulated | 1.56, 0.96 | 0.46, 0.81 | 261, 120 |
| Rigid | 0.84, 1.04 | 0.58, 0.63 | 338, 328 |
| Cars and vans | 1.05, 1.07 | 0.89, 0.90 | 2,206, 2,246 |

- **Articulated trucks are much better.** The totals were fitted to these counts, the places were not.
- **Rigid trucks hardly are.** The right total puts even more of them on James and Tor Streets (2.0 times the count).
- **The highway fault is gone:** link 11850 takes 1.2 minutes at midday, not 15.6. Of the sites on such roads, 32044 (cars
  1.42 to 0.98) and 32012 (1.09 to 1.00) gain, 32020 (0.73 to 1.11) turns from low to high, and 32634 (1.25 to 1.43) and
  32664 (0.80 to 0.71) lose.

These copies are of the model on SimpleTour 0.6. The one on 0.7, `toowoomba_07`, has the same truck files and road settings,
and the same 15.6 minutes on link 11850. The changes on
that model are in `../toowoomba_07`.

## Outputs

`runs/tours_types/demand_results` has `vehicle_tours`, `vehicle_trips` and `vehicle_summary` of the last pass, made again
from its skims after the run; the trips are exactly those that it assigned.

## Run it again

The environment has the model's versions of AequilibraE, NumPy, pandas and simpletour (its wheel), and simplefreight.

```
.venv\Scripts\python.exe trial.py prepare
.venv\Scripts\python.exe trial.py calibrate
.venv\Scripts\python.exe trial.py run gravity
.venv\Scripts\python.exe trial.py run tours
.venv\Scripts\python.exe compare.py
.venv\Scripts\python.exe truck_types.py prepare  # then assign, factors and fit: see the file
.venv\Scripts\python.exe trial.py run gravity_types
.venv\Scripts\python.exe trial.py run tours_types
.venv\Scripts\python.exe compare.py types
.venv\Scripts\python.exe generation.py paths  # then zones, adjust and test
.venv\Scripts\python.exe truck_map.py
.venv\Scripts\python.exe warehousing.py  # also makes the two copies `gravity_goods` and `tours_goods`
.venv\Scripts\python.exe trial.py run gravity_goods  # and tours_goods, then compare.py goods
.venv\Scripts\python.exe corridors.py test  # after `paths`; the same for classes.py
.venv\Scripts\python.exe transfer.py
.venv\Scripts\python.exe van_tours.py  # after trials\surveys
```
