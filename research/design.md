# simplefreight: software design

28 December 2026. Steps 1 to 4 of the [order of work](#order-of-work) are built and tested. The city models don't use it
yet. The [README](../README.md) says how to use it.

## Scope

A Python package that simulates a weekday of commercial vehicles in a city, one vehicle-day at a time. It takes zones
and skims, and gives tours, trips and matrices by vehicle class and period.

- **It ships no default parameters.** Users bring their own or calibrate them. Examples use made-up values and say so.
- **It is only the demand model**, like simpletour. Assignment, the feedback loop and the adjustment of matrices to
  counts stay in the AequilibraE project's run module. It can scale its own rates to counts, given the volumes.
- **Outside:** commodity flows, external and through trucks, kerb space, routing for operators, and residents' private
  use of vans, which stays in simpletour.

## The one idea: segments

A **segment** is a group of vehicle-days that behave alike, such as "trades vans" or "supermarket trucks". Users define
as many as their data supports. A city with little data can have one segment per vehicle class, and a city with a survey
can have thirty. The code is the same, so low-data cities need no separate method.

Each segment has a vehicle class and one of two kinds of tour:

| Kind | For | How it works |
| --- | --- | --- |
| Sequential | Trades, services, sales | The next stop is chosen from where the vehicle is, one at a time |
| Planned | Goods and parcel delivery | The day's stops are chosen first, then grouped into tours from the depot |

## Steps

1. **Vehicle-days.** Rate times jobs, households or any other zone column. The fraction is rounded with a keyed draw.
   Vehicle number 7 of a zone and segment is the same vehicle in every scenario, and growth only adds numbers.
2. **Start.** An hour from the segment's profile. A share of vehicles start or end the day at the driver's home, which
   covers utes and vans kept overnight and tours that don't return to base. One draw decides both ends, so a vehicle
   kept at home tends to start and end there.
3. **Sequential tours.** At each stop: go on or finish (a logit on hours worked), then the next zone among all zones,
   weighing its size, the leg to it and the leg from it to the day's end point.
4. **Planned tours.** Stops drawn among all zones from the depot, then joined by QFM's savings method within a limit on
   stops and hours.
5. **Clock.** Every leg uses the travel time of the period it starts in, and every stop takes time.
6. **Output.** Tours, trips, and a matrix per class and period as an `AequilibraeMatrix`.

Establishments are left out of the first version. Numbered vehicle-days give the same stability with less data and
memory. Rates by business size would bring establishments back.

## Policies

One table of **zone rules** by class and period, either closed or with a daily charge. It covers truck bans, delivery
windows, low-emission zones and cordon charges. A charge is paid once per vehicle-day, so later stops in the zone are
free. A gravity model can't represent that.

- The charged zones of a class are one charging area. Vehicles that start or end the day inside take it as paid.
- Planned tours respect closures but don't respond to charges.
- Rules apply to stops. Trucks that only drive through are the assignment's business.

## Interface

```python
from simplefreight import FreightModel

model = FreightModel("freight/settings.yml")
model.skims.set_free_flow(free_flow)  # for drivers' homes and planned tours
for period in model.periods:
    model.skims.set_road(period.name, road)  # AequilibraeMatrix: time and distance, by class where they differ
model.run()
model.trip_matrices("am")  # a core per vehicle class
model.tours, model.trips, model.summary(), model.totals()
model.calibrate("targets.csv")  # vehicle-days, km, stops per tour, mean leg and profile of the day, by segment or class
model.fit_to_counts("counts.csv")  # the rates, from the volumes of each segment at the count sites
model.write_outputs("demand_results", iteration=1, summary=True)  # vehicle_tours, vehicle_trips, vehicle_summary
```

```yaml
# Made-up values, to show the layout only
seed: 1
zones: {database: ../project_database.sqlite, table: zones}
zone_rules: zone_rules.csv
periods: {night: [19, 7], am: [7, 9], midday: [9, 16], pm: [16, 19]}
classes: [lcv, rigid, articulated]
segments:
  trades:
    class: lcv
    tour: sequential
    vehicle_days: {jobs_construction: 0.4}
    start_hours: {6: 0.3, 7: 0.5, 8: 0.2}
    driver_home: {start: 0.5, end: 0.5, size: {households: 1}, time: -0.05}
    next_stop: {size: {households: 1, jobs_total: 0.3}, time: -0.06, time_to_end: -0.02, charge: -0.1}
    go_on: {constant: 1.5, hours: -0.3}
    stop_minutes: 50
  deliveries:
    class: rigid
    tour: planned
    stops: {jobs_wholesale: 1.2}
    start_hours: {5: 0.4, 6: 0.6}
    next_stop: {size: {jobs_retail: 1}, time: -0.03}
    max_stops: 12
    max_hours: 9
    stop_minutes: 25
```

It fits the city models as they are. In `run/vehicles.py`, `CommercialVehicles.trips(period, road_time)` returns a
matrix per class, and `trip_matrices` can take its place.

## Speed and memory

Vehicles only move forward in time, so one pass over the periods is enough, with one period's skims prepared at a time.

- **Target:** a city of 4,000 zones and 500,000 vehicle-days in under 10 s and 3 GB.
- **Measured** with [benchmarks/speed.py](../benchmarks/speed.py) on a made-up city of that size (2.7 million stops): 2.6 s
  on 24 threads and 4.4 s on 12, plus 1.8 s for the matrices of all periods. Peak memory was 1.6 GB, most of it skims.

## Low noise

- Every draw is a function of the seed, the vehicle and the alternative, as in simpletour.
- An optional `replications` setting simulates each vehicle several times with a smaller weight, to cut noise further.
- **Planned tours are less stable**, as the stops of a depot depend on each other. They are formed on free-flow times,
  which stay the same between iterations.

Measured on a made-up city of 1,000 zones, against the same base run:

| Change | Sequential tours changed | Their km | Planned tours changed | Their km |
| --- | --- | --- | --- | --- |
| Congested times, ±1% at random | 1.8% | -0.01% | 0% | 0% |
| 1% more demand | 0%, only new ones | +0.97% | 23% | +0.66% |
| 10 zones closed | 4.0% | +0.01% | 24% | +0.19% |
| Another seed | 100% | +0.39% | 100% | +0.53% |

So closing a zone changes only the sequential vehicles that used it, but also other planned tours of the same depots.

## What is reused

| From | What | Changes |
| --- | --- | --- |
| simpletour | Keyed draws, stop kernel, settings checks, build and CI set-up | Copied, not imported: simpletour's internals can change freely |
| QFM | Savings tour builder, of Camargo and Moss, *A normative approach to truck-tours formation for large-scale freight models* (Australasian Transport Research Forum, 2025) | Bug fixed, whole stops instead of fractions, fewer pairs tested |

**The bug in QFM's builder.** A new route starts with its saving as its length (`savings.pyx`, line 403:
`rt.cost = connection.key`), so tours can exceed the maximum distance.

- In the paper's saved results, 52,880 of 1,296,072 tours (4.1%) are longer than the 500 km limit, up to 940 km.
- In a Python transcription of the code, 33% of tours broke the limit. None did once routes started with their length.
- This builder kept every limit in 64,617 tours on 300 random networks, 2,383 of them within 2% of the longest allowed.

**Fewer pairs.** QFM tests every pair of stops of a depot, which took 65 GB in the paper's largest test. This builder
tests the 50 nearest neighbours of each stop. With 1,500 stops a depot, that gave the km of testing all pairs to within
0.01%, eight times faster.

**A sorted list in place of a heap.** The paper says that the savings are sorted once and reused in every round. QFM's
code, in all its branches, pushes them back onto a heap in each round instead. In a small test of that loop alone, the
sorted list was 5 to 10 times faster. This builder sorts once and needs one pass, as stops are whole. Nothing goes back
to a queue: a join turned down by a limit is never possible later. The sort itself is a radix sort, about 5 times faster
than the usual one, and the 50 neighbours are found in one pass over the stops.

## Order of work

| Step | Content | Done when | State |
| --- | --- | --- | --- |
| 1 | Settings, vehicle-days, sequential tours, matrices | Same results on any number of threads; meets the target | Done |
| 2 | Zone rules | Only vehicles that used a changed zone change | Done for sequential tours |
| 3 | Planned tours | No tour over its limits; every stop served once | Done, on free-flow times |
| 4 | Calibration | Reaches its targets on made-up data | Done; the profile of the day, traffic counts and zone totals added after step 5 |
| 5 | Use in the Toowoomba model, beside today's gravity step | Runs in the feedback loop to the same gap | Done in a copy, on made-up values: [trials/toowoomba](../trials/toowoomba/README.md) |
| 6 | Documentation and an example | Made-up values clearly marked | Done: `docs/` and `models/mount_isa` |

## Assumed unless the owner says otherwise

- Same licence as simpletour: AGPL, with a commercial option.
- Python 3.11 or later, with AequilibraE 2.0 as the only transport dependency.
- Generation can't be estimated from truck counts alone: in Toowoomba, 34 sites moved the trip rates little and not
  firmly (trials/toowoomba). It takes a survey of businesses or vehicles; counts then check it.
- Estimation from a survey is not in the package. It was done once by script, with São Paulo's survey of businesses, for
  goods only (trials/sao_paulo): the tours match the stops and km that firms state, but truck counts hardly tell them
  from the gravity step. Household surveys say how the tours of service vans go, not how many there are
  ([note 15](15-transferable-parameters.md)).
- **Stops need a zone total to hold them** (trials/chicago, trials/sao_paulo). Nothing keeps the stops of a zone near what
  its jobs suggest, so tours gather in the centre and fit truck counts 4% to 8% worse than a gravity model.
  `calibrate(zone_stops=True)` holds them with a weight per zone, as shadow prices do in simpletour: 1% to 2% worse is
  left in Chicago. They are no better than gravity, so counts can't show that tours are right. In São Paulo it helps
  little, as the sizes themselves come from a survey.
- **Routes come before trips.** What trucks avoid differs by city: tolls weigh too much in the Chicago model, small streets
  too little in São Paulo's, and neither matters in Toowoomba (see the trials). The package takes times and costs from the
  assignment, so a wrong route cost there also bends whatever is fitted to counts here.
- **Trips per job depend on density**, in all three cities tried: more where few people and jobs are, fewer where jobs are
  dense ([note 15](15-transferable-parameters.md)). A user can do it now with a column of the zone table, jobs
  times a factor, that a segment names.
- **Time at a stop is one number per segment.** In the household surveys it is very skewed (median 60 to 70 minutes, mean
  170 to 200). The package has no distribution for it.

## What this means for results

Without parameters from a survey, the package can run and be calibrated to totals, but its response to policy is only as
good as the values the user supplies. The city models keep today's gravity step for real work until then.
