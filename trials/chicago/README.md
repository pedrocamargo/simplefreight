# Chicago trial: do tours put trucks on better roads than a gravity model?

**The model copies of this trial, `project/`, were deleted on 31 December 2026.** The model is `Models/Chicago`; a script that reads a copy
needs a new one.

A test of the structure alone, on fixed paths. simplefreight's tours get the zone totals, trips, km and hours of the
gravity step of the Chicago model, for its three truck sizes. All that is left to differ is which zones the trips join.
Both are loaded on the least-cost paths at the road times of the model's saved run and compared with 3,232 counts that
have trucks by size (IDOT and FHWA, 2021 on). The model's folder is only read.

```
python static.py tours sequential    # then balanced and planned
python static.py load                # about a minute a period; takes periods, to run several at a time
python static.py load balanced
python static.py compare
```

**Made up:** 5 stops a tour and the minutes at a stop. The external trucks are the model's, the same in all.

## Result

Counts where the external trucks are under a third of those modelled. The error is of square roots, on roads left out
while one factor for the local trucks is fitted on the others. The range is of its ratio to gravity's (90%, by road).

| Trucks | Counts | Gravity | Sequential tours | The same, balanced | Delivery tours | By class of road |
| --- | --- | --- | --- | --- | --- | --- |
| Small | 1,787 | 8.93 | 9.60 (1.06 to 1.08) | 9.08 (1.01 to 1.02) | 9.80 (1.07 to 1.13) | 8.15 (0.86 to 0.97) |
| Medium | 1,642 | 6.90 | 7.25 (1.04 to 1.06) | 7.02 (1.01 to 1.02) | 7.16 (1.02 to 1.06) | 6.16 (0.85 to 0.93) |
| Large | 1,097 | 19.87 | 19.92 (1.00 to 1.00) | 19.87 (1.00 to 1.00) | 19.84 (1.00 to 1.00) | 16.06 (0.78 to 0.82) |

- **As built, the tours are worse than gravity.** Nothing holds the stops of a zone to a total, so they gather where many
  zones are near: trip ends of small trucks are 1.51 times gravity's in the centre and 0.69 in the outer areas.
- **With the stops held to the zone totals (`balanced`), they are nearly as good as gravity, and no better.** The package
  does it in the calibration (`zone_stops`), in 40 seconds: the trip ends in the wrong zone go from 19% to between 3% and
  6%. An earlier version from outside got them to 2% to 3% and the error to gravity's own, but its weights followed the
  chance of one simulated day.
- **So counts can't show that tours are right.** With the same zone totals and trip lengths, tours and separate trips give
  nearly the same traffic. What tours add has to be judged on stops, vehicles, hours and the response to policy.
- **None of them places trucks as well as an average by class of road and area type.** The error that is left is in the
  zone totals and the routes, which all of them share. Much of it is the routes: see below.
- **Large trucks say nothing here:** the best factor for the local ones is about 0 in all, and external trucks alone are 75%
  of the volume counted over all the counts.

Delivery tours of large trucks have more and shorter trips than asked for (23 km, not 42): five stops chosen from a depot
and joined can't be that far apart. The gravity trucks on these paths are 0.997 of the model's assigned ones (r 0.999).
The scales of the gravity step were set on counts of the same sources, which can only favour it in level, not in place.

## Which routes do trucks take?

`routes.py` puts the same trips of a day on the midday paths of several truck costs. Errors as above, gravity trucks. In
brackets, the 90% range of the error over that of the shortest path in time and toll, which is what the model does.

| Cost, where local trucks dominate | Small, 1,805 counts | Medium, 1,668 | Large, 1,100 |
| --- | --- | --- | --- |
| As the model has it | 9.05 | 6.87 | 16.67 |
| **Half the toll** (twice the value of time) | 7.78 (0.80 to 0.91) | 5.70 (0.77 to 0.90) | 13.23 (0.72 to 0.86) |
| **A quarter of it** | 7.66 (0.77 to 0.91) | 5.44 (0.71 to 0.89) | 12.46 (0.65 to 0.84) |
| No toll | 7.93 (0.80 to 0.95) | 5.54 (0.71 to 0.92) | 13.05 (0.68 to 0.91) |
| Twice the toll | 11.74 | 9.24 | 17.45 |
| Fixed cost, up to 1 minute per km of small road | 8.91 (0.92 to 1.04) | 6.45 (0.87 to 1.03) | 14.12 (0.80 to 0.91) |
| A quarter of the toll and that fixed cost | 9.01 (0.91 to 1.08) | 6.23 (0.80 to 1.03) | 13.45 (0.70 to 0.93) |
| Minutes on small roads felt up to twice as long | 9.03 | 6.56 | 14.37 (0.81 to 0.93) |

- **Tolls weigh too much on trucks in the Chicago model.** Large trucks are 0.71 of the count on its 238 motorway counts
  and 2.06 on 1,762 primary roads. With half the toll that is 0.93 and 1.51, and without any 1.16 and 0.99.
- **A quarter of the toll is the best for every county, chosen on the others.** That is a value of time of 150 to 250
  dollars an hour, more than a truck costs, so it stands for more than time: refunds by customers, reliability, long
  trips that take a toll road whole, or habit.
- **It holds when all vehicles are assigned again** (`assign`, midday, gap 0.001; `reassigned`, all 3,232 counts):

  | Toll of trucks | Error, small, medium, large | Large trucks on toll roads (11 counts), free motorways (227), primary roads |
  | --- | --- | --- |
  | As the model has it | 10.67, 8.67, 26.59 | 0.21, 0.64, 1.79 |
  | Half | 9.84, 7.71, 23.71 | 0.73, 0.78, 1.46 |
  | A quarter | 9.51 (0.84 to 0.93), 7.02 (0.74 to 0.85), 22.31 (0.77 to 0.87) | 1.11, 0.90, 1.23 |

  The last column is the model over the count there, over the same on all roads. On toll roads small trucks go from 0.54 to
  1.04 and medium ones from 0.48 to 0.90. Cars move little: 2% of their km, and the same hours in all.
- **A fixed cost on small roads adds nothing once the tolls are right.** Alone it helps large trucks by 15%, also with
  every period on its own times (0.76 to 0.86), as it pushes them to the toll roads.
- The state's designated truck routes, as a cost of leaving them, don't help small and medium trucks.

## Which zones make the truck trips?

`rates.py` changes the trips by zone and keeps the rest. Error where local trucks dominate, on the paths with a quarter of
the toll, and in brackets the 90% range over the manual's. On the model's own paths the signs are the same, but for
large trucks with Detroit's rates (no change).

| Trips per job and household | Small, 1,947 counts | Medium, 1,793 | Large, 1,318 |
| --- | --- | --- | --- |
| Quick Response Freight Manual (1996), as now | 7.80 | 5.42 | 13.12 |
| **The manual's times the zone effects of the Swiss van model** | 7.53 (0.96 to 0.98) | 5.25 (0.96 to 0.98) | 12.89 (0.98 to 0.99) |
| Three times the manual's where there are at most 100 people and 100 jobs per km² | 7.64 (0.98 to 0.99) | 5.30 (0.97 to 0.98) | 12.87 (0.98 to 0.99) |
| Half the manual's where there are over 3,000 jobs per km² and fewer than two people a job | 7.69 (0.98 to 0.99) | 5.37 (0.98 to 1.00) | 13.11 (1.00 to 1.00) |
| **Both of these** | 7.55 (0.96 to 0.98) | 5.25 (0.96 to 0.98) | 12.86 (0.98 to 0.99) |
| Detroit's survey of businesses, 2017 | 8.42 (1.06 to 1.09) | 5.73 (1.04 to 1.07) | 12.72 (0.95 to 0.98) |
| Only the industries that handle goods | 8.38 (1.05 to 1.10) | 5.65 (1.02 to 1.07) | 12.89 (0.97 to 0.99) |

- **The manual has too few truck trips where few people live or work, and too many where jobs are dense.** The gain is
  small, and none over all 3,232 counts (0% to 1% worse). But the same rule helps in Toowoomba and in São Paulo.
- **Rates estimated from the counts** (`estimate`) improve counties left out by 4% to 12%. For large trucks they give nearly
  all trips to transport and warehousing (0.22 a job, 0.12 to 0.28) and to quarries, and none to shops, offices or homes.
  The rate of quarries (18 a job) is too high to be their own: the rates also stand for places that the zones don't tell apart.
- **Routes come first.** On the model's own tolls the same estimate gave warehouses nothing, as the trucks that serve them
  were on the wrong roads. The right routes also make the rates transfer better: in Toowoomba the error with them is 396 a
  day, not 505, though still no better than the manual's 374.
