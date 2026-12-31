"""The model that users create."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from simplefreight import _calibration, _fleets
from simplefreight._settings import gig_classes, read_settings, works_for
from simplefreight._simulation import CUSTOMERS, REASONS, Day, carriers, simulate
from simplefreight._skims import Skims

if TYPE_CHECKING:
    from aequilibrae.matrix import AequilibraeMatrix

logger = logging.getLogger(__name__)


class FreightModel:
    """Simulates the commercial vehicles of a city on a weekday, from its firms and households

    Each firm has vehicles, which go out to customers or take its deliveries to them, and each household and firm gets
    parcels, from the depots of the carriers. The customers of every stop are members of the lists too.

    Parameters
    ----------
    settings : str or Path
        The settings file, in YAML. The files that it names are relative to its folder.

    Attributes
    ----------
    settings : Settings
        The settings as read; `settings.classes`, `settings.segments`, `settings.bans` and `settings.charges` hold the
        sections of the file, whose values can be changed between runs.
    periods : tuple of Period
        Their `name`, and the clock hours of their `start` and `end`.
    zone_ids : np.ndarray
        int64[Z], sorted.
    skims : Skims
        Takes the times and distances: `set_road` for each period and, for goods, parcels, gig workers, drivers'
        homes and classes with a `speed`, `set_free_flow`.
    """

    def __init__(self, settings: str | Path) -> None:
        self.settings, self._inputs = read_settings(Path(settings))
        self.periods = self.settings.periods
        self.zone_ids = self._inputs.zones.ids
        self.skims = Skims(self.settings, self._inputs.zones)
        self._day: Day | None = None

    def run(self) -> None:
        """Simulate the day, which replaces that of the last run

        Before it, an error tells if a firm or depot has vehicles that the bans keep out of its own zone all day. After
        it, warnings of the logger `simplefreight` tell if firms had too few vehicles for the deliveries, or orders too
        few gig workers: by how much these grew, where `max_growth` lets them, and how many deliveries still find none.
        """
        self._inputs.set_rules(self.settings)
        self._day = simulate(self.settings, self._inputs, self.skims)
        self._warn_of_few_vehicles(self._day)

    def _warn_of_few_vehicles(self, day: Day) -> None:
        weight, of_firms = 1 / self.settings.replications, day.firm >= 0
        for c, name in enumerate(self.settings.classes):
            for who, what in (
                (of_firms, "firms have too few %s for their deliveries: the fleet is"),
                (~of_firms, "there are too few gig workers of class %s for their orders: they are"),
            ):
                mine = who & (day.vehicle_class == c)
                n, added = mine.sum(), (mine & day.added).sum()
                if added:
                    more = " now %.2f times as large, with %.0f more"
                    logger.warning(what + more, name, n / max(n - added, 1), added * weight)
        short = (day.undone_reason == REASONS.index("vehicles")) & (day.undone_base < 0)
        for s, (name, section) in enumerate(self.settings.segments.items()):
            if n := (short & (day.undone_segment == s)).sum():
                on_demand, of = section["chain"] == "on_demand", name
                if on_demand:  # the workers of the last of the segments that work for the orders grow for them
                    of = [
                        gig
                        for gig, other in self.settings.segments.items()
                        if other["chain"] == "gig" and name in works_for(other)
                    ][-1]
                logger.warning(
                    "%.0f %s find no %s; a larger max_growth of %s lets %s grow",
                    n * weight,
                    name,
                    "gig worker in time" if on_demand else "vehicle with time left",
                    " or ".join(self.settings.classes_of(of)),
                    "their number" if on_demand else "the fleets",
                )
        self._warn_of_workers(day)

    def _warn_of_workers(self, day: Day) -> None:
        weight, out = 1 / self.settings.replications, np.bincount(day.vehicle, minlength=len(day.base)) > 0
        segments, workers = self.settings.segments, day.household >= 0
        for c, name in enumerate(self.settings.classes):
            wanted, chains = 0.0, set()
            for section in segments.values():
                if section["chain"] == "gig" and name in (classes := gig_classes(section)):
                    total = sum(of["share"] for of in classes.values())
                    wanted += section["workers"]["number"] * classes[name]["share"] / total
                    chains |= {segments[of]["chain"] for of in works_for(section)}
            mine = workers & (day.vehicle_class == c)
            n, work = mine.sum(), (mine & out).sum()
            if n * weight < wanted - 1:
                near = {"parcels": "the depots", "on_demand": "where orders are picked up"}
                logger.warning(
                    "%.0f of the %.0f gig workers of class %s are too far from %s, or banned there or at home",
                    wanted - n * weight,
                    wanted,
                    name,
                    " and ".join(text for chain, text in near.items() if chain in chains),
                )
            if work < n:
                brought = {"parcels": "parcels", "on_demand": "orders"}
                logger.warning(
                    "%.0f of the %.0f gig workers of class %s get no %s",
                    (n - work) * weight,
                    n * weight,
                    name,
                    " or ".join(text for chain, text in brought.items() if chain in chains),
                )

    def _last(self) -> Day:
        if self._day is None:
            raise RuntimeError("no results yet: call run()")
        return self._day

    @property
    def vehicles(self) -> pd.DataFrame:
        """The vehicles of the last run, those that stay where they are included

        Those of firms have the `firm_id`, and those of parcel depots, -1 there and the `carrier`, the segment and the
        column of the zones that names its depots. Those of gig workers have the `carrier` of the depot where they start
        or load, missing if neither, and the `household_id` and `person_id` of the worker, -1 for the others and without
        a list of persons. `base_zone_id` is the zone of the firm, depot or home, and `number` tells the vehicles of a
        class of a firm or depot apart. A firm has the same vehicles in every run, unless what the settings say of them
        changes. `electric` ones may stop in the zones for them, and drive up to their range. The `added` ones of firms,
        and gig workers, are there only because the others were too few, see `max_growth` in the settings.
        `tours`, `stops`, `km` and `hours` are those of the day, and `weight` the number of vehicles that the row stands
        for, 1 without replications.
        """
        day, ids = self._last(), self.zone_ids
        n = len(day.base)

        def total(values: np.ndarray) -> np.ndarray:
            return np.bincount(day.vehicle, values, n)

        names = [f"{segment}: {column}" for segment, column in carriers(self.settings)]
        return pd.DataFrame(
            {
                "vehicle_id": np.arange(n),
                "assignment_class": pd.Categorical.from_codes(day.vehicle_class, list(self.settings.classes)),
                "firm_id": self._firm_ids(day.firm),
                "household_id": _ids(self._inputs.households, day.household),
                "person_id": _ids(self._inputs.persons, day.person),
                "carrier": pd.Categorical.from_codes(day.carrier, names) if names else None,
                "base_zone_id": ids[day.base],
                "number": day.number,
                "electric": day.electric,
                "added": day.added,
                "tours": np.bincount(day.vehicle, minlength=n).astype(np.int32),
                "stops": total(day.stops).astype(np.int32),
                "km": total(day.km),
                "hours": total(day.end - day.start) / 60,
                "weight": 1 / self.settings.replications,
            }
        )

    @property
    def tours(self) -> pd.DataFrame:
        """The tours of the last run, with the column names of simpletour where they mean the same

        `vehicle_id` is the row of `vehicles`, and `firm_id`, `base_zone_id` and `electric` are as there. The tour goes
        from `origin_id` to `end_zone_id`; `out_period` and `out_hour`, from 0 to 23, are those of the departure of its
        first trip, and `ret_period` and `ret_hour` of its last. `start_time` and `end_time` are clock hours, above 24
        after midnight. `daily_charge` is what the vehicle pays, in the tour that brings it to a charged zone.
        `stops` doesn't count those to pick an order up. `weight` is the number of tours that the row stands for, 1
        without replications.
        """
        day, ids = self._last(), self.zone_ids
        first, last = np.flatnonzero(np.diff(day.tour, prepend=-1)), np.flatnonzero(np.diff(day.tour, append=-1))
        return pd.DataFrame(
            {
                "tour_id": np.arange(len(day.segment)),
                "segment": self._segment_names(day.segment),
                "assignment_class": self._class_names(day.vehicle_class[day.vehicle]),
                "vehicle_id": day.vehicle,
                "firm_id": self._firm_ids(day.firm[day.vehicle]),
                "base_zone_id": ids[day.base[day.vehicle]],
                "electric": day.electric[day.vehicle],
                "origin_id": ids[day.start_zone],
                "end_zone_id": ids[day.end_zone],
                "out_period": self._period_names(day.period[first]),
                "ret_period": self._period_names(day.period[last]),
                "out_hour": _hour(day.departure[first]),
                "ret_hour": _hour(day.departure[last]),
                "start_time": day.start / 60,
                "end_time": day.end / 60,
                "stops": day.stops,
                "km": day.km,
                "daily_charge": day.charge,
                "weight": 1 / self.settings.replications,
            }
        )

    @property
    def trips(self) -> pd.DataFrame:
        """The trips of the last run, by tour and in order, with the column names of simpletour

        `trip_id` counts from 1 within the tour. `segment` is that of the tour, and `demand` that whose parcel, order,
        delivery or service the trip is for, the same for services and goods. `customer` says if the trip goes to a
        `firm` or a `household`, whose firm_id or household_id is `customer_id`. Trips to nobody have no `demand` and
        -1: the last of a tour, and those of a gig worker to where they go first and to load parcels. A `pickup` goes to
        who sends an order, and `waited` are the minutes from when an order asks for a worker until the trip brings it,
        missing for all the others. `period` and `hour`, from 0 to 23, are those of the departure, and `departure_time`
        its clock hour, above 24 after midnight.
        """
        day, ids = self._last(), self.zone_ids
        first = np.flatnonzero(np.diff(day.tour, prepend=-1))
        return pd.DataFrame(
            {
                "trip_id": np.arange(len(day.tour)) - first[day.tour] + 1,
                "tour_id": day.tour,
                "segment": self._segment_names(day.segment[day.tour]),
                "demand": self._segment_names(day.demand),
                "assignment_class": self._class_names(day.vehicle_class[day.vehicle[day.tour]]),
                "origin_id": ids[day.origin],
                "destination_id": ids[day.destination],
                "customer": pd.Categorical.from_codes(day.kind, CUSTOMERS),
                "customer_id": self._customer_ids(day.kind, day.customer),
                "pickup": day.pickup,
                "waited": day.waited,
                "period": self._period_names(day.period),
                "hour": _hour(day.departure),
                "departure_time": day.departure / 60,
                "minutes": day.trip_minutes,
                "km": day.trip_km,
                "weight": 1 / self.settings.replications,
            }
        )

    @property
    def undone(self) -> pd.DataFrame:
        """The deliveries, parcels and orders that nobody brings in the last run, with the `reason`

        - `banned`: every supplier, van or gig worker that could bring it is banned in the zone.
        - `range`: one is not, but it is electric and the zone is beyond its range.
        - `vehicles`: no supplier near enough has a vehicle with time left for it, or no gig worker can bring it in
          time.
        - `far`: no supplier, or not the depot, is near enough to get there and back in the hours of a tour, or nobody
          who sends orders to bring it in time.

        `segment` of an order is that of orders. `zone_id`, `customer` and `customer_id` are who waits for it, and
        `base_zone_id` the zone of the depot, -1 for deliveries and orders.
        """
        day, ids = self._last(), self.zone_ids
        return pd.DataFrame(
            {
                "segment": self._segment_names(day.undone_segment),
                "reason": pd.Categorical.from_codes(day.undone_reason, REASONS),
                "base_zone_id": np.where(day.undone_base < 0, -1, ids[day.undone_base]),
                "zone_id": ids[day.undone_zone],
                "customer": pd.Categorical.from_codes(day.undone_kind, CUSTOMERS),
                "customer_id": self._customer_ids(day.undone_kind, day.undone_customer),
                "weight": 1 / self.settings.replications,
            }
        )

    def charging(self) -> pd.DataFrame:
        """The energy that electric vehicles take in the last run, by class, zone and clock hour

        A row per `assignment_class`, `zone_id` and `hour`, from 0 to 23, with some: `kwh`. A vehicle replaces what it
        used in the day, its km by the `kwh_per_km` of its class, in the zone where its last tour ends and from then on,
        at the `charger_kw` of its class.
        """
        day, n = self._last(), len(self.zone_ids)
        parts = []
        for c, (name, section) in enumerate(self.settings.classes.items()):
            if "kwh_per_km" not in section:
                continue
            tour = np.flatnonzero(day.electric[day.vehicle] & (day.vehicle_class[day.vehicle] == c))
            tour = tour[np.lexsort((day.end[tour], day.vehicle[tour]))]
            last = tour[np.diff(day.vehicle[tour], append=-1) != 0]
            km = np.bincount(day.vehicle, day.km, len(day.base))[day.vehicle[last]]
            kwh = _fleets.charging(
                km, day.end_zone[last], day.end[last], section["kwh_per_km"], section["charger_kw"], n
            )
            zone, hour = np.nonzero(kwh)
            part = {"zone_id": self.zone_ids[zone], "hour": hour, "kwh": kwh[zone, hour] / self.settings.replications}
            parts.append(pd.DataFrame(part).assign(assignment_class=name))
        if not parts:
            raise ValueError("no class has kwh_per_km and charger_kw")
        table = pd.concat(parts, ignore_index=True)
        names = pd.Categorical(table.pop("assignment_class"), list(self.settings.classes))
        table.insert(0, "assignment_class", names)
        return table

    def _firm_ids(self, firm: np.ndarray) -> np.ndarray:
        return np.where(firm < 0, -1, self._inputs.firms.ids[firm])

    def _customer_ids(self, kind: np.ndarray, customer: np.ndarray) -> np.ndarray:
        found = np.full(len(kind), -1, np.int64)
        for k, rows in enumerate((self._inputs.firms, self._inputs.households)):
            if rows is not None:
                found[kind == k] = rows.ids[customer[kind == k]]
        return found

    def _period_names(self, period: np.ndarray) -> pd.Categorical:
        return pd.Categorical.from_codes(period, [period.name for period in self.periods])

    def _segment_names(self, segment: np.ndarray) -> pd.Categorical:
        return pd.Categorical.from_codes(segment, list(self.settings.segments))

    def _class_names(self, vehicle_class: np.ndarray) -> pd.Categorical:
        return pd.Categorical.from_codes(vehicle_class, list(self.settings.classes))

    def _groups(self, by: str) -> tuple[np.ndarray, list[str]]:
        """The segment or class of each tour, as a position, and their names"""
        if by not in ("segment", "class"):
            raise ValueError(f"unknown grouping {by!r}; expected segment or class")
        day = self._last()
        if by == "segment":
            return day.segment, list(self.settings.segments)
        return day.vehicle_class[day.vehicle], list(self.settings.classes)

    def summary(self) -> pd.DataFrame:
        """Tours, trips, distances and charges of the last run by segment and period, as the summary of simpletour

        One row per `segment`, `assignment_class` and `period`: `tours`, those that start in the period;
        `trips`, those that start in it; `vehicle_km`, their distance; and `charges_paid`, the daily charges of the
        tours that start in it. A segment of orders has no vehicles, and no rows: its trips are those of gig workers.
        """
        day, weight = self._last(), 1 / self.settings.replications
        classes, n = list(self.settings.classes), len(self.periods)
        rows = [
            (s, classes.index(name))
            for s, segment in enumerate(self.settings.segments)
            for name in self.settings.classes_of(segment)
        ]
        row = np.zeros((len(self.settings.segments), len(classes)), np.int64)
        segment, of_class = np.array(rows).T
        row[segment, of_class] = np.arange(len(rows))
        first = np.flatnonzero(np.diff(day.tour, prepend=-1))
        of_day = row[day.segment, day.vehicle_class[day.vehicle]] * n
        of_tour, of_trip = of_day + day.period[first], of_day[day.tour] + day.period

        def total(group: np.ndarray, values: np.ndarray | None = None) -> np.ndarray:
            return weight * np.bincount(group, values, len(rows) * n)

        return pd.DataFrame(
            {
                "segment": self._segment_names(np.repeat(segment, n)),
                "assignment_class": self._class_names(np.repeat(of_class, n)),
                "period": self._period_names(np.tile(np.arange(n), len(rows))),
                "tours": total(of_tour),
                "trips": total(of_trip),
                "vehicle_km": total(of_trip, day.trip_km),
                "charges_paid": total(of_tour, day.charge),
            }
        )

    def totals(self, by: str = "segment") -> pd.DataFrame:
        """Totals and averages of the last run by `segment` or by `class`

        `vehicle_days` are the vehicles that go out, of which some make more than one of the `tours`. `trip_km` is the
        mean length of a trip, those from the start and to the end of the day included. By segment, without those of
        orders, `undone` are the deliveries or parcels that nobody brings; by class, `vehicles` are all those of firms,
        depots and workers, of which `added` are those that there are because the others were too few.
        """
        day, weight = self._last(), 1 / self.settings.replications
        group, names = self._groups(by)

        def total(values: np.ndarray, groups: np.ndarray = group) -> np.ndarray:
            return weight * np.bincount(groups, values, len(names))

        out = np.unique(group * np.int64(len(day.base)) + day.vehicle) // len(day.base) if len(group) else group
        tours, km = total(np.ones(len(group))), total(day.km)
        stops, trips = total(day.stops), total(np.ones(len(day.tour)), group[day.tour])
        with np.errstate(invalid="ignore"):
            table = pd.DataFrame(
                {
                    "vehicle_days": total(np.ones(len(out)), out),
                    "tours": tours,
                    "stops": stops,
                    "stops_per_tour": stops / tours,
                    "km": km,
                    "trip_km": km / trips,
                    "hours": total(day.end - day.start) / 60,
                    "daily_charges": total(day.charge),
                },
                index=pd.Index(names, name=by),
            )
        if by == "class":
            table.insert(0, "vehicles", total(np.ones(len(day.base)), day.vehicle_class))
            table.insert(1, "added", total(day.added, day.vehicle_class))
        else:
            table["undone"] = total(np.ones(len(day.undone_segment)), day.undone_segment)
            table = table.loc[[name for name in names if self.settings.classes_of(name)]]
        return table

    def trip_matrices(self, period: str, by: str = "class") -> AequilibraeMatrix:
        """The trips that start in a period: a float64 core per vehicle `class` or `segment`, over `zone_ids`"""
        from aequilibrae.matrix import AequilibraeMatrix

        periods = [p.name for p in self.periods]
        if period not in periods:
            raise ValueError(f"unknown period {period!r}; expected one of {', '.join(periods)}")
        day, n = self._last(), len(self.zone_ids)
        now = np.flatnonzero(day.period == periods.index(period))
        group, names = self._groups(by)
        of_trip = group[day.tour[now]]
        cell = day.origin[now].astype(np.int64) * n + day.destination[now]
        cores = {}
        for i, name in enumerate(names):
            if by == "class" or self.settings.classes_of(name):  # not orders, which gig workers bring
                trips = np.bincount(cell[of_trip == i], minlength=n * n)
                cores[name] = trips.reshape(n, n) / self.settings.replications
        matrix = AequilibraeMatrix(index=self.zone_ids)
        matrix.update(cores)
        return matrix

    def calibrate(
        self,
        targets: str | Path | pd.DataFrame | None = None,
        max_iterations: int = 20,
        tolerance: float = 0.01,
        zone_stops: bool = False,
    ) -> pd.DataFrame:
        """Run the model and change its settings until it meets targets

        Parameters
        ----------
        targets : str, Path or DataFrame, optional
            A row per target: `measure`, `group`, a segment or a vehicle class, and `target`. The measures are six of
            `totals`, `km_share` and `stops_share`:

            - `vehicles`, of a class, scales those that firms have, without the `added` ones.
            - `vehicle_days` scales the share of the vehicles that `goes_out` for services, the `parcels`, or for goods
              the `tours_a_day` of the class. For gig workers, it scales the `number` of `workers`. Where more than all
              the vehicles would have to go out for services, firms get more of them.
            - `stops`, of goods, parcels and orders, scales what customers get, those of a segment of orders being the
              orders that are brought.
            - `km` scales the same shares and parcels, and for goods what customers receive. For services whose
              `vehicle_days` are a target too, or goods whose `stops` are, it scales the coefficients of time.
            - `trip_km` scales the coefficients of time of the `customers`, `suppliers`, gig `workers` or `pickups`, for
              which it is the mean from the pick-up to the door. Parcels by van have none.
            - `stops_per_tour` shifts the constant of `go_on`, of services only.
            - `km_share`, with a column `period`, changes the start hours, of those that have a share: the part of the
              day's km that is of the trips that start in each period. Tours last hours, so that some profiles are out
              of reach. Of the start hours about as near to the targets, it takes those that stray most smoothly from
              the ones in the settings. Gig workers who bring orders drive when there are some, so this isn't for
              them, and a segment of orders has only `stops` and `trip_km`.
            - `stops_share`, with a column `stops`, the fewest stops of each band from 1 on, changes the shares of
              `max_stops`, of goods whose firms have rounds of their own: the part of the tours with the stops of the
              band. Rounds too long for a day are out of reach.

            `vehicles`, `vehicle_days` of services and `stops` may be of one `industry`, or `stops` of the `households`,
            and then move its rate alone. `vehicles` and `stops` may also be of a band of size: a column of the firms,
            such as `jobs`, with the smallest of the band. These move its power, that of the industry or of all.
        max_iterations : int
            If targets are still missed after these, the iteration that is nearest to all of them together is kept, and
            a warning names those that it misses.
        tolerance : float
            The largest relative error allowed or, of `km_share`, difference from the nearest share within reach; of
            `stops_share`, difference from the target; of `zone_stops`, the share of a segment's stops that another
            iteration would move.
        zone_stops : bool
            Also give each zone the part of the stops of services that its `customers` have of the weight of all,
            through a weight per zone. Without it, the zones that many others are near to get more stops than their
            part, and those of the outskirts fewer. Zones with less than some dozens of stops in a run hardly change.

        Returns
        -------
        pd.DataFrame
            The targets with the `initial` and `final` values, and those of every iteration in `attrs["history"]`,
            as lists that `pd.DataFrame` takes. The changed settings stay in the model; `write_settings` writes them.
            With `zone_stops`, the settings name the weights as columns of the zones, `stop_weight_<segment>`: they are
            in `attrs["zones"]`, by zone_id, and belong in the zones that the written settings read.
        """
        return _calibration.calibrate(self, targets, max_iterations, tolerance, zone_stops)

    def fit_to_counts(
        self, counts: str | Path | pd.DataFrame, spread: float = 0.5, applied: pd.Series | None = None
    ) -> pd.DataFrame:
        """Scale the rates of the segments to traffic counts, given their volumes at the count sites

        The volumes are those of an assignment of `trip_matrices(period, by="segment")` of the last run. Counts tell how
        much traffic there is, but not if it comes from more vehicles, more stops or longer trips: only the rates
        change: the share of the vehicles that `goes_out`, what customers of goods receive, the `parcels` and the
        `number` of gig `workers`, with the orders that they bring.

        Parameters
        ----------
        counts : str, Path or DataFrame
            A row per count: `count`; `other`, the vehicles in it that this model doesn't simulate, such as buses and
            external trucks, if any; and a column per segment, named after it, with its volume, 0 or empty where the
            count doesn't include it. Segments without a column keep their rates.
        spread : float
            How far the rates may be from right before seeing the counts: about the standard deviation of the factors.
        applied : Series, optional
            When fitting again after a run with the rates of an earlier fit: the product of the `factor` of the fits so
            far. `spread` then stays about the first rates. Without it, segments of which the counts say little drift.

        Returns
        -------
        pd.DataFrame
            By segment: the `factor` of its rates, its standard `error`, and `from_counts`, how much of what is known of
            it comes from the counts rather than from `spread`: near 0, they say nothing about the segment. The counts
            with the volumes `before` and `after` are in `attrs["counts"]`, as lists that `pd.DataFrame` takes.
        """
        return _calibration.fit_to_counts(self.settings, counts, spread, applied)

    def write_settings(self, path: str | Path) -> None:
        """Write the settings with their current values; the files that they name stay relative to the file's folder"""
        rules = {"bans": self.settings.bans, "charges": self.settings.charges}
        file = self.settings.file | {name: section for name, section in rules.items() if section}
        text = yaml.safe_dump(file, sort_keys=False, default_flow_style=None, width=120)
        Path(path).write_text(text, encoding="utf-8")

    def write_outputs(self, folder: str | Path, *, iteration: int | None = None, summary: bool = False) -> None:
        """Write the tables of `tours`, `trips` and `vehicles` as vehicle_tours.parquet, vehicle_trips.parquet and
        vehicles.parquet, and that of `undone`, where it has some, as vehicle_undone.parquet

        They can go in the folder of the outputs of simpletour, whose tours and trips are those of the residents. The
        seed of the settings is in their metadata.

        Parameters
        ----------
        folder : str or Path
            Created if missing.
        iteration : int, optional
            That of a feedback loop, added to every file name as `_iter_<nn>`, such as vehicle_tours_iter_01.parquet.
        summary : bool
            Also write vehicle_summary.parquet, the table of `summary`.
        """
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        suffix = "" if iteration is None else f"_iter_{iteration:02d}"
        metadata = {b"seed": str(self.settings.seed).encode()}

        def write(name: str, frame: pd.DataFrame) -> None:
            table = pa.Table.from_pandas(frame, preserve_index=False)
            table = table.replace_schema_metadata(table.schema.metadata | metadata)
            pq.write_table(table, folder / f"{name}{suffix}.parquet")

        write("vehicle_tours", self.tours)
        write("vehicle_trips", self.trips)
        write("vehicles", self.vehicles)
        if len(undone := self.undone):
            write("vehicle_undone", undone)
        else:
            (folder / f"vehicle_undone{suffix}.parquet").unlink(missing_ok=True)
        if summary:
            write("vehicle_summary", self.summary())


def _ids(rows, at: np.ndarray) -> np.ndarray:
    """The ids of some rows of the households or persons, -1 for those that are -1"""
    return at if rows is None else np.where(at < 0, -1, rows.ids[at])


def _hour(minutes: np.ndarray) -> np.ndarray:
    return (minutes // 60 % 24).astype(np.int8)
