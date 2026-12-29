# simplefreight

Simulates a weekday of the commercial vehicles of a city, one vehicle at a time: trades and service vans, delivery vans
and trucks. It takes zones and road skims, and gives tours, trips and trip matrices by vehicle class and period. It is
the commercial counterpart of [simpletour](https://github.com/pedrocamargo/simpletour), and like it only makes the
demand: assignment and the feedback loop stay in an AequilibraE project.

It does not model commodities, external or through trucks, or residents' private use of vans.

**It has no default parameters.** The values below are made up, to show the layout.

## Use

```python
from simplefreight import FreightModel

model = FreightModel("freight/settings.yml")
model.skims.set_free_flow(free_flow)  # an AequilibraeMatrix with the cores time (min) and distance (km)
for period in model.periods:
    model.skims.set_road(period.name, road[period.name])  # for all classes, or those of `classes`
model.run()

model.tours, model.trips
model.summary()  # tours, trips, vehicle_km and charges_paid by segment and period
model.totals()  # and averages, by segment; totals("class") by vehicle class
model.trip_matrices("am")  # an AequilibraeMatrix with a core per vehicle class
model.write_outputs("demand_results", iteration=1, summary=True)
```

## Settings

Vehicles that behave alike make a **segment**. Use as many as the data supports: one per vehicle class will do.

```yaml
seed: 1
zones: {database: ../project_database.sqlite, table: zones}  # or a .csv or .parquet file
zone_rules: zone_rules.csv  # optional
replications: 1  # simulates each vehicle several times, with a smaller weight, to cut noise
periods: {night: [19, 7], am: [7, 9], midday: [9, 16], pm: [16, 19]}
classes: [lcv, rigid]
segments:
  trades:
    class: lcv
    tour: sequential
    vehicle_days: {jobs_construction: 0.4}  # by zone
    start_hours: {6: 0.3, 7: 0.5, 8: 0.2}
    driver_home: {start: 0.5, end: 0.5, size: {households: 1}, time: -0.05}  # optional
    next_stop: {size: {households: 1, jobs_total: 0.3}, time: -0.06, time_to_end: -0.02, charge: -0.1}
    go_on: {constant: 1.5, hours: -0.3}
    stop_minutes: 50
  deliveries:
    class: rigid
    tour: planned
    stops: {jobs_wholesale: 1.2}  # by depot zone
    start_hours: {5: 0.4, 6: 0.6}
    next_stop: {size: {jobs_retail: 1}, time: -0.03}
    max_stops: 12
    max_hours: 9
    stop_minutes: 25
```

The names of `vehicle_days`, `stops` and `size` are numeric columns of the zones, beside `zone_id`. As in simpletour,
zone totals belong in the zone table of the AequilibraE project, with their descriptions, and the settings only name them.

- **Sequential** tours, for trades and services, choose a stop at a time: a logit of the size of each zone, the time to
  it and the time from it to where the day ends. After each stop, another logit decides whether to go on.
- **Planned** tours, for goods and parcels, choose all the stops of a depot first and then join them into tours with
  the savings method, within `max_stops` and `max_hours`. They are planned on free-flow times.

## Outputs

They are laid out as those of simpletour: ids, names and clock hours, never positions; categories as dictionary columns;
the seed in the metadata; and the same names for the columns that mean the same. They can share its folder.

| File | Content | Columns as in simpletour | Its own |
| --- | --- | --- | --- |
| `vehicle_tours_iter_<nn>.parquet` | A vehicle-day | `tour_id`, `origin_id`, `out_period`, `ret_period`, `out_hour`, `ret_hour` | `segment`, `assignment_class`, `base_zone_id`, `number`, `end_zone_id`, `start_time`, `end_time`, `stops`, `km`, `daily_charge`, `weight` |
| `vehicle_trips_iter_<nn>.parquet` | A trip | `trip_id`, `tour_id`, `origin_id`, `destination_id`, `period`, `hour`, `assignment_class` | `segment`, `departure_time`, `minutes`, `km`, `weight` |
| `vehicle_summary_iter_<nn>.parquet` | A segment and period | `period`, `tours`, `trips`, `vehicle_km` | `segment`, `assignment_class`, `charges_paid` |

- `weight` is what a row counts for: sum it instead of counting rows, as `replications` gives each vehicle several.
- The files have names of their own, as a tour here has many stops and no person, purpose or mode of travel: what reads
  the `tours` of simpletour expects those.

## Zone rules

A table with a row per zone and rule: `zone_id`, `class` and `period`, by name or `all`, and `closed` (1 where vehicles
may not stop) or `daily_charge`. `model.set_zone_rules(table)` changes the rules between runs.

- The charged zones of a class are one charging area, which a vehicle pays for once a day. Vehicles that start or end
  the day inside pay anyway, so the charge doesn't change what they do.
- Planned tours avoid closed zones and are split where they must be. They pay charges but don't react to them.
- Rules apply to stops, not to driving through. That belongs in the assignment.

## Calibration

```python
report = model.calibrate("targets.csv")  # the columns measure, group (a segment or a class), target and period
model.write_settings("freight/calibrated.yml")
```

| Measure | Changes |
| --- | --- |
| `vehicle_days` | The rates |
| `stops_per_tour` | The constant of `go_on`; for sequential tours only |
| `trip_km` | The coefficients of time |
| `km` | The rates or, where a target gives the `vehicle_days` of its segments, the coefficients of time |
| `km_share`, with a `period` | The start hours. It takes a row for each period: the part of the day's km that is of trips starting in it |

Zones that many others are near get more stops than the size in `next_stop` says, and those of the outskirts fewer. Where
the size stands for a total, such as the deliveries that the zone's jobs take, let the calibration hold them to it:

```python
report = model.calibrate("targets.csv", zone_stops=True)
report.attrs["zones"]  # a weight per zone and segment: add these columns, stop_weight_<segment>, to the zones
```

The written settings name them as the `weight` of `next_stop`. A scenario keeps those of its base, so that its stops
can move.

Traffic counts take an assignment of the trips by segment, which also gives the volumes of each at the count sites:

```python
model.trip_matrices("am", by="segment")  # to assign, period by period
# A row per count: count, other (what this model doesn't simulate, such as buses) and a column per segment
report = model.fit_to_counts("counts.csv")
```

It scales the rates of each segment, and says how firm each factor is and how much of it comes from the counts. Where
they say little, the rates stay as they were. Then run and assign again, as the rates have changed.

Counts give the amount of traffic. They can't tell more tours from more stops or longer trips, which take a survey.
Calibration doesn't make the response to policy right, which depends on the values that you give it.

## What to expect of small differences

Every random draw belongs to a vehicle, so runs can be compared vehicle by vehicle.

- **Sequential:** a closed zone changes only the vehicles that had stopped there, and growth only adds vehicles.
- **Planned:** one stop more or less can rearrange the other tours of the depot, though their total km barely moves.
  Compare totals and matrices, not single tours.

## Development

`scripts\setup_dev.bat` creates the environment, and `scripts\dev.bat python -m pytest` runs the tests in it.
`benchmarks/speed.py` measures time and memory.

## Licence

The [AGPL](LICENSE), or a [commercial licence](LICENSE-COMMERCIAL.md).
