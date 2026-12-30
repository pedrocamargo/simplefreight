"""The settings file, and the zones and lists that it names."""

from __future__ import annotations

import copy
import math
import sqlite3
import zlib
from collections.abc import Collection
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

FLEET = ("vehicles", "jobs_power", "powers", "even", "electric")
CLASS = (*FLEET, "max_growth", "tours_a_day", "max_hours", "range", "kwh_per_km", "charger_kw", "speed")
EVERY = ("chain", "start_hours", "stop_minutes")
ORDERS = ("orders", "order_hours", "pickups", "pickup_minutes", "max_minutes")
OF_PARCELS = ("max_stops", "stop_minutes", "carriers", "depots")  # keys of gig workers who bring parcels
REQUIRED = {  # keys of a segment by chain
    "services": (*EVERY, "class", "goes_out", "customers", "go_on"),
    "goods": (*EVERY, "vehicles", "receives", "suppliers", "max_stops", "max_hours"),
    "parcels": (*EVERY, "class", "parcels", "carriers", "max_stops", "max_hours"),
    "gig": ("chain", "start_hours", "class", "works_for", "workers", "max_hours"),
    "on_demand": ("chain", "stop_minutes", *ORDERS),
}
OPTIONAL = {
    "services": ("driver_home", "max_hours"),
    "goods": ("stop_hours",),
    "parcels": ("electric",),
    "gig": (*OF_PARCELS, "zones", "electric"),
    "on_demand": (),
}
SOURCES = ("firms", "jobs_power", "powers", "households")  # keys of `customers`, `pickups` and those of RECEIVES
RECEIVES = {"goods": "receives", "parcels": "parcels", "on_demand": "orders"}  # what customers get, by chain
NOT_OF_FIRMS = ("parcels", "gig", "on_demand")  # the chains that no vehicles of firms make
MAX_HOURS = 24.0  # of the day of a vehicle and of a tour of services, unless the settings say less
MAX_CLASSES = 4  # of a segment of goods
FUELS = ("combustion", "electric")
LISTED = 20  # vehicles banned in their own zone that a message names


@dataclass(frozen=True)
class Period:
    """A period of the day, from the clock hour `start` to `end`"""

    name: str
    start: int
    end: int


@dataclass
class Settings:
    """The settings; `classes`, `segments`, `bans` and `charges` hold the sections of the file, whose values can be
    changed between runs"""

    path: Path
    file: dict
    seed: int
    threads: int
    replications: int
    intrazonal_ratio: float
    periods: tuple[Period, ...]
    classes: dict[str, dict]
    segments: dict[str, dict]
    bans: dict[str, dict]
    charges: dict[str, dict]

    @property
    def period_of_hour(self) -> np.ndarray:
        """int8[24], the index of the period of each clock hour"""
        hours = np.empty(24, np.int8)
        for p, period in enumerate(self.periods):
            hours[_hours(period)] = p
        return hours

    def classes_of(self, segment: str) -> list[str]:
        """The vehicle classes of a segment, the one that it prefers first; none for orders, which gig workers bring"""
        section = self.segments[segment]
        names = section.get("vehicles" if section["chain"] == "goods" else "class", [])
        return [names] if isinstance(names, str) else list(names)


class Zones:
    """The zones, sorted by id, and their columns"""

    def __init__(self, folder: Path, source: str | dict) -> None:
        if isinstance(source, dict):  # as the land use of simpletour, usually the zones of an AequilibraE project
            _keys(source, "zones", ("database", "table"), ())
            path = folder / source["database"]
            table = _read_database(path, source["table"])
        else:
            path = folder / source
            table = read_table(path, "zones")
        if "zone_id" not in table or table["zone_id"].duplicated().any():
            raise ValueError(f"{path.name}: expected a column zone_id without repeated values")
        self.table = table.set_index("zone_id").sort_index().select_dtypes("number").astype(np.float64)
        self.name = path.name
        self.ids = self.table.index.to_numpy(np.int64)

    def __len__(self) -> int:
        return len(self.ids)

    def positions(self, ids: pd.Series, where: str) -> np.ndarray:
        """int32, the position of each zone id"""
        at = pd.Index(self.ids).get_indexer(ids)
        if (at < 0).any():
            raise ValueError(f"{where}: unknown zone_id {ids.to_numpy()[at < 0][0]}")
        return at.astype(np.int32)

    def depots(self, name: str, stops: np.ndarray) -> np.ndarray:
        """int32 per zone, the position of the zone whose id is in a column, which those with `stops` must have"""
        depot = self.table.index.get_indexer(self.table[name]).astype(np.int32)
        if (lost := (depot < 0) & (stops > 0)).any():
            raise ValueError(f"{self.name}: column {name!r} has no zone_id for zone {self.ids[lost][0]}, with stops")
        return depot

    def check(self, name: str, where: str) -> None:
        if name not in self.table:
            raise ValueError(f"{where}: {self.name} has no numeric column {name!r}")

    def among(self, area: Any, where: str) -> np.ndarray:
        """The positions of an area of the settings, which is a list of zone ids or a column with 1 for its zones"""
        if isinstance(area, str):
            self.check(area, where)
            inside = self.table[area]
            if not inside.isin([0, 1]).all():
                raise ValueError(f"{where}: expected 0 or 1 in every row of the column {area!r}")
            return np.flatnonzero(inside)
        if not isinstance(area, (list, tuple, np.ndarray)):
            raise ValueError(f"{where}: expected a list of zone ids or the name of a column, got {area!r}")
        return self.positions(pd.Series(area), where)


class _List:
    """A list whose rows are in zones: sorted by zone and id, with where each zone starts"""

    def __init__(self, table: pd.DataFrame, name: str, key: str, zone: str, zones: Zones) -> None:
        for column in (key, zone):
            if column not in table:
                raise ValueError(f"{name}: missing column {column!r}")
        if table[key].duplicated().any():
            raise ValueError(f"{name}: repeated {key} {table[key][table[key].duplicated()].iloc[0]}")
        at = zones.positions(table[zone], name)
        order = np.lexsort((table[key].to_numpy(), at))
        self.name, self.zone, self.table = name, at[order], table.iloc[order].reset_index(drop=True)
        self.ids = self.table.pop(key).to_numpy(np.int64)
        self.first = np.searchsorted(self.zone, np.arange(len(zones) + 1)).astype(np.int64)

    def __len__(self) -> int:
        return len(self.ids)

    def column(self, name: str, where: str) -> np.ndarray:
        """float64, a numeric column"""
        if name not in self.table or not pd.api.types.is_numeric_dtype(self.table[name]):
            raise ValueError(f"{where}: {self.name} has no numeric column {name!r}")
        return self.table[name].to_numpy(np.float64)


class Firms(_List):
    """The firms, workplaces with an industry and jobs"""

    def __init__(self, table: pd.DataFrame, zones: Zones) -> None:
        super().__init__(table, "firms", "firm_id", "zone_id", zones)
        for column in ("industry", "jobs"):
            if column not in table:
                raise ValueError(f"firms: missing column {column!r}")
        self.jobs = self.column("jobs", "firms")
        if not (self.jobs >= 0).all():
            raise ValueError("firms: negative or missing jobs")
        industry = self.table.pop("industry").astype(str).astype("category")
        self.industries, self.industry = list(industry.cat.categories), industry.cat.codes.to_numpy()

    def levels(self, rates: dict[str, float], where: str) -> np.ndarray:
        """float64 per industry, 0 for those that `rates` leaves out"""
        if unknown := [name for name in rates if name not in self.industries]:
            known = ", ".join(self.industries)
            raise ValueError(f"{where}: no firm is of industry {unknown[0]!r}; expected one of {known}")
        return np.array([rates.get(name, 0.0) for name in self.industries])

    def weights(self, section: dict, key: str, where: str) -> np.ndarray:
        """float64 per firm, the rate of its industry, in `key` of a section, times its jobs and the other columns that
        the section names to their powers"""
        weight = self.levels(section[key], f"{where}.{key}")[self.industry]
        for column, power in powers(section).items():
            named = f"{where}.{'jobs_power' if column == 'jobs' else f'powers.{column}'}"
            size = self.column(column, named)
            if not (size >= 0).all():
                raise ValueError(f"{named}: negative or missing values of some firm")
            weight = weight * size ** (self.levels(power, named)[self.industry] if isinstance(power, dict) else power)
        return weight

    def known(self, name: str) -> np.ndarray | None:
        """float64 per firm, its vehicles of a class, not a number where not known; None without the column"""
        return self.column(name, "firms") if name in self.table else None


class Households(_List):
    """The households, as simpletour and PopulationSim write them"""

    def __init__(self, table: pd.DataFrame, zones: Zones) -> None:
        super().__init__(table, "households", "household_id", "home_zone_id", zones)

    def weights(self, weights: dict[str, float], where: str) -> np.ndarray:
        """float64 per household, the sum of weight times column; `constant` is 1 for all"""
        total = np.zeros(len(self))
        for name, weight in weights.items():
            total += weight if name == "constant" else weight * self.column(name, where)
        if not (total >= 0).all():
            raise ValueError(f"{where}: negative or missing values of some household")
        return total


class Persons:
    """The persons of the households, as simpletour and PopulationSim write them"""

    def __init__(self, table: pd.DataFrame, households: Households) -> None:
        if "household_id" not in table or not {"person_id", "PNUM"} & set(table):
            raise ValueError("persons: expected the columns household_id and person_id, or PNUM in its place")
        of = table["household_id"]
        ids = table["person_id"] if "person_id" in table else 100 * of + table["PNUM"]
        if ids.duplicated().any():
            raise ValueError(f"persons: repeated person_id {ids[ids.duplicated()].iloc[0]}")
        self.household = pd.Index(households.ids).get_indexer(of)  # their rows
        if (self.household < 0).any():
            raise ValueError(f"persons: household_id {of[self.household < 0].iloc[0]} is none of the households")
        self.ids, self.table = ids.to_numpy(np.int64), table


@dataclass
class Candidates:
    """Those who can be workers of a segment: persons, or households without a list of persons"""

    households: Households
    household: np.ndarray  # the row of that of each
    person: np.ndarray  # their rows, -1 without a list
    ids: np.ndarray


@dataclass
class Rules:
    """The bans and charges by class, fuel, in the order of FUELS, period and zone"""

    banned: np.ndarray  # bool
    charge: np.ndarray  # float64, a day
    areas: dict[str, tuple[np.ndarray, ...]]  # the classes, fuels, periods and zones of each ban, as positions

    @classmethod
    def read(cls, settings: Settings, zones: Zones) -> Rules:
        shape = len(settings.classes), len(FUELS), len(settings.periods), len(zones)
        rules = cls(np.zeros(shape, bool), np.zeros(shape), {})
        for name, ban in settings.bans.items():
            where = f"bans.{name}"
            _keys(ban, where, ("zones", "vehicles"), ("fuel", "periods"))
            if ban.get("fuel") == "electric":
                raise ValueError(f"{where}.fuel: expected combustion, or no fuel for a ban of all the vehicles")
            rules.areas[name] = _area(ban, where, settings, zones)
            rules.banned[np.ix_(*rules.areas[name])] = True
        for name, charge in settings.charges.items():
            where = f"charges.{name}"
            _keys(charge, where, ("zones", "vehicles", "price"), ("fuel", "periods"))
            at = np.ix_(*_area(charge, where, settings, zones))
            rules.charge[at] = np.maximum(rules.charge[at], _number(charge["price"], f"{where}.price"))
        return rules

    @property
    def all_day(self) -> np.ndarray:
        """bool (classes, fuels, zones), where vehicles are banned at every hour"""
        return self.banned.all(axis=2)

    def names(self, c: int, zone: int) -> str:
        """The bans of a class in a zone, for a message"""
        found = [f"{name!r}" for name, (classes, _, _, zones) in self.areas.items() if c in classes and zone in zones]
        return f"ban{'s' * (len(found) > 1)} {', '.join(found)}"


def _area(section: dict, where: str, settings: Settings, zones: Zones) -> tuple[np.ndarray, ...]:
    """The positions of the classes, fuels, periods and zones of a ban or charge"""
    named = {"vehicles": list(settings.classes), "fuel": FUELS, "periods": [of.name for of in settings.periods]}
    found = []
    for key, known in named.items():
        chosen = [section[key]] if key == "fuel" and key in section else section.get(key, known)
        if not isinstance(chosen, (list, tuple)) or not chosen or not set(chosen) <= set(known):
            raise ValueError(f"{where}.{key}: expected some of {', '.join(known)}, got {section[key]!r}")
        found.append(np.array([known.index(name) for name in chosen]))
    return *found, zones.among(section["zones"], f"{where}.zones")


@dataclass
class Inputs:
    """What the settings name, the zones and the lists, and what their bans and charges say of each zone"""

    zones: Zones
    firms: Firms
    households: Households | None
    persons: Persons | None
    rules: Rules

    def of_households(self, weights: dict[str, float], where: str) -> np.ndarray:
        """float64 per household, see `Households.weights`"""
        if self.households is None:
            raise ValueError(f"{where}: the settings name no households")
        return self.households.weights(weights, where)

    def sources(self, section: dict, where: str) -> list[tuple[_List, np.ndarray]]:
        """The lists that a section such as `customers` names, with its weight for each member"""
        found: list[tuple[_List, np.ndarray]] = []
        if "firms" in section:
            found.append((self.firms, self.firms.weights(section, "firms", where)))
        if "households" in section:
            weights = self.of_households(section["households"], f"{where}.households")
            assert self.households is not None
            found.append((self.households, weights))
        return found

    def candidates(self, name: str, section: dict) -> dict[str, Candidates]:
        """Those who can be workers of each class of a gig segment: who meet its `where`, and that of the class"""
        households, persons = self.households, self.persons
        if households is None:
            raise ValueError(f"segments.{name}.workers: the settings name no households")
        household = np.arange(len(households)) if persons is None else persons.household

        def meet(conditions: dict, where: str) -> np.ndarray:
            found = np.ones(len(household), bool)
            for column, wanted in conditions.items():
                if persons is not None and column in persons.table:
                    values = persons.table[column]
                elif column in households.table:
                    values = households.table[column].iloc[household]
                else:
                    raise ValueError(f"{where}: neither households nor persons have a column {column!r}")
                found &= _meets(values, wanted, f"{where}.{column}")
            return found

        everyone = meet(section["workers"].get("where", {}), f"segments.{name}.workers.where")
        classes, out = gig_classes(section), {}
        total = sum(of["share"] for of in classes.values())
        for vehicle, of in classes.items():
            found = everyone & meet(of.get("where", {}), f"segments.{name}.class.{vehicle}.where")
            rows, has = np.flatnonzero(found), np.zeros(len(households), bool)
            has[household[rows]] = True
            number = section["workers"]["number"] * of["share"] / total
            if (n := has.sum()) < number:
                part = "workers" if len(classes) == 1 else f"class.{vehicle}"
                raise ValueError(
                    f"segments.{name}.{part}: {number:g} workers, one a household, but only {n} households have one"
                )
            if persons is None:
                out[vehicle] = Candidates(households, rows, np.full(len(rows), -1), households.ids[rows])
            else:
                out[vehicle] = Candidates(households, household[rows], rows, persons.ids[rows])
        return out

    def customers(self, name: str, section: dict) -> np.ndarray:
        """float64 per zone, the weight of its customers for a segment, without that of `calibrate`"""
        size = np.zeros(len(self.zones))
        for rows, weight in self.sources(section["customers"], f"segments.{name}.customers"):
            size += np.bincount(rows.zone, weight, len(size))
        return size

    def zone_weight(self, section: dict) -> np.ndarray | float:
        """The column of the zones that `calibrate` weighs their customers with, if any"""
        name = section["customers"].get("weight")
        return 1.0 if name is None else self.zones.table[name].to_numpy()

    def check(self, settings: Settings) -> None:
        """That the lists and zones have what the settings name"""
        for name, section in settings.classes.items():
            where = f"classes.{name}"
            if "vehicles" in section:
                self.firms.weights(section, "vehicles", where)
            known = self.firms.known(name)
            if known is not None and (np.nan_to_num(known) % 1 != 0).any():
                raise ValueError(f"firms: column {name!r} has the vehicles of each firm, in whole numbers")
            if isinstance(section["electric"], str) and "vehicles" in section:
                _shares(self.firms.column(section["electric"], f"{where}.electric"), f"{where}.electric")
        out: dict[str, np.ndarray] = {}
        for name, section in settings.segments.items():
            where = f"segments.{name}"
            if section["chain"] == "on_demand":
                self.sources(section["orders"], f"{where}.orders")
                self.sources(section["pickups"], f"{where}.pickups")
                continue
            if section["chain"] in NOT_OF_FIRMS:
                for column in section.get("carriers", ()):
                    self.zones.check(column, f"{where}.carriers")
                if section["chain"] == "gig":
                    self.candidates(name, section)
                    for vehicle in gig_classes(section):
                        electric = section.get("electric", settings.classes[vehicle]["electric"])
                        if isinstance(electric, str) and self.households is not None:
                            _shares(self.households.column(electric, f"{where}.electric"), f"{where}.electric")
                    if "zones" in section:
                        self.zones.among(section["zones"], f"{where}.zones")
                    if "depots" in section:
                        ids = self.zones.ids[self.zones.among(section["depots"], f"{where}.depots")]
                        if len(others := np.setdiff1d(ids, self.zones.table[section["carriers"]])):
                            raise ValueError(f"{where}.depots: zone {others[0]} has no depot of its carriers")
                    continue
                self.sources(section["parcels"], f"{where}.parcels")
                electric = section.get("electric", settings.classes[section["class"]]["electric"])
                if isinstance(electric, str):
                    self.zones.check(electric, f"{where}.electric")
                    _shares(self.zones.table[electric].to_numpy(), f"{where}.electric")
                continue
            if section["chain"] == "goods":
                self.sources(section["receives"], f"{where}.receives")
                self.firms.weights(section["suppliers"], "firms", f"{where}.suppliers")
                continue
            levels = self.firms.levels(section["goes_out"], f"{where}.goes_out")
            out[section["class"]] = out.get(section["class"], 0.0) + levels
            if (out[section["class"]] > 1 + 1e-9).any():
                industry = self.firms.industries[int(np.argmax(out[section["class"]]))]
                raise ValueError(f"{where}.goes_out: more than all the {section['class']} of {industry} go out")
            self.customers(name, section)
            if "weight" in section["customers"]:
                self.zones.check(section["customers"]["weight"], f"{where}.customers.weight")
            if "driver_home" in section and self.households is None:
                raise ValueError(f"{where}.driver_home: the settings name no households")

    def set_rules(self, settings: Settings) -> None:
        """Take the bans and charges of the settings, with an error if a firm or depot has vehicles that are banned all
        day in its own zone

        Those whose number or fuel the model draws never are.
        """
        self.rules = Rules.read(settings, self.zones)
        firms, zones, found = self.firms, self.zones, []
        for name, section in settings.segments.items():
            of_class = list(settings.classes).index(section["class"]) if section["chain"] == "services" else None
            if of_class is not None and "charge" not in section["customers"] and self.rules.charge[of_class].any():
                raise ValueError(f"segments.{name}.customers: missing key 'charge', as its class has daily charges")

        def add(who: str, c: int, zone: int, banned: bool, share: float, number: str = "") -> None:
            of = "" if banned else f" with an electric share of {share:g}"
            names = self.rules.names(c, zone)
            found.append(f"{who}, zone {zones.ids[zone]}: {number}{list(settings.classes)[c]}{of}, {names}")

        for c, (name, section) in enumerate(settings.classes.items()):
            if "vehicles" not in section or not self.rules.banned[c].any():
                continue
            where = f"classes.{name}"
            combustion, both = self.rules.all_day[c][:, firms.zone]
            weight = firms.weights(section, "vehicles", where)
            known = firms.known(name)
            has = (
                np.where(weight > 0, np.nan, 0.0)
                if known is None
                else np.where(weight > 0, known, np.nan_to_num(known))
            )
            of_column = isinstance(section["electric"], str)
            share = firms.column(section["electric"], f"{where}.electric") if of_column else np.ones(len(firms))
            for f in np.flatnonzero((has > 0) & both | (has != 0) & combustion & ~both & (share < 1)):
                number = "" if np.isnan(has[f]) else f"{has[f]:.0f} "
                add(f"firm {firms.ids[f]}", c, int(firms.zone[f]), both[f], share[f], number)
        for name, section in settings.segments.items():
            if section["chain"] != "parcels":
                continue
            c = list(settings.classes).index(section["class"])
            combustion, both = self.rules.all_day[c]
            electric = section.get("electric", settings.classes[section["class"]]["electric"])
            of_column = isinstance(electric, str)
            if of_column:
                zones.check(electric, f"segments.{name}.electric")
            share = zones.table[electric].to_numpy() if of_column else np.ones(len(zones))
            for column in section["carriers"]:
                depot = np.isin(zones.ids, zones.table[column])
                for z in np.flatnonzero(depot & (both | combustion & (share < 1))).tolist():
                    add(f"depot of {column}", c, z, both[z], share[z])
        if found:
            more = [f"and {len(found) - LISTED} more"] if len(found) > LISTED else []
            what = "vehicles that are banned in the zone of their firm or depot:"
            raise ValueError("\n  ".join([what, *found[:LISTED], *more]))


def segment_key(name: str) -> int:
    """The number of a segment or class in the keyed draws, from its name: other segments don't change it"""
    return zlib.crc32(name.encode())


def read_table(path: Path, key: str) -> pd.DataFrame:
    readers = {".parquet": pd.read_parquet, ".csv": pd.read_csv}
    if path.suffix.lower() not in readers or not path.is_file():
        raise ValueError(f"{key}: expected an existing .csv or .parquet file, got {path}")
    return readers[path.suffix.lower()](path)


def _read_database(path: Path, table: str) -> pd.DataFrame:
    if not path.is_file():
        raise ValueError(f"zones: no file {path}")
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as connection:
        found = "SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name = ?"
        if connection.execute(found, (table,)).fetchone() is None:
            raise ValueError(f"zones: no table {table!r} in {path}")
        return pd.read_sql_query(f'SELECT * FROM "{table}"', connection)


def read_settings(path: Path) -> tuple[Settings, Inputs]:
    """The settings of a file, and what they name"""
    with path.open(encoding="utf-8") as stream:
        file = yaml.safe_load(stream)
    required = ("zones", "firms", "periods", "classes", "segments")
    optional = ("households", "persons", "seed", "threads", "replications", "intrazonal_ratio", "bans", "charges")
    _keys(file, "settings", required, optional)
    periods = _periods(file["periods"])
    # Copies, as YAML anchors may share parts between sections and calibration changes each on its own
    for part in ("classes", "segments"):
        file[part] = {name: copy.deepcopy(section) for name, section in _keys(file[part], part).items()}
    for name in file["classes"]:
        file["classes"][name] = _check_class(file["classes"][name] or {}, f"classes.{name}")
    for name, section in file["segments"].items():
        if name in file["classes"]:
            raise ValueError(f"segments: {name!r} is also the name of a class")
        _check_segment(section, f"segments.{name}", file["classes"])
    worked = set()
    for name, section in file["segments"].items():
        if section["chain"] == "gig":
            _check_employer(section, f"segments.{name}", file["segments"])
            worked |= set(works_for(section))
    for name, section in file["segments"].items():
        if section["chain"] == "on_demand" and name not in worked:
            raise ValueError(f"segments.{name}: no gig segment works for it, so nobody would bring its orders")
    bans, charges = file.get("bans") or {}, file.get("charges") or {}
    settings = Settings(
        path,
        file,
        seed=_number(file.get("seed", 1), "seed", kind=int),
        threads=_number(file.get("threads", 0), "threads", kind=int),
        replications=_number(file.get("replications", 1), "replications", 1, int),
        intrazonal_ratio=_number(file.get("intrazonal_ratio", 0.5), "intrazonal_ratio"),
        periods=periods,
        classes=file["classes"],
        segments=file["segments"],
        bans=bans,
        charges=charges,
    )
    folder, zones = path.parent, Zones(path.parent, file["zones"])
    firms = Firms(read_table(folder / file["firms"], "firms"), zones)
    households = persons = None
    if file.get("households"):
        households = Households(read_table(folder / file["households"], "households"), zones)
    if file.get("persons"):
        if households is None:
            raise ValueError("settings: persons need the households that they live in")
        persons = Persons(read_table(folder / file["persons"], "persons"), households)
    inputs = Inputs(zones, firms, households, persons, Rules.read(settings, zones))
    inputs.check(settings)
    inputs.set_rules(settings)
    return settings, inputs


def _hours(period: Period) -> list[int]:
    return [hour % 24 for hour in range(period.start, period.end + 24 * (period.end <= period.start))]


def _periods(section: dict) -> tuple[Period, ...]:
    periods = tuple(Period(str(name), *hours) for name, hours in _keys(section, "periods").items())
    if sorted(hour for period in periods for hour in _hours(period)) != list(range(24)):
        raise ValueError("periods: expected the start and end hours of periods that cover each hour of the day once")
    return periods


def _check_class(section: dict, where: str) -> dict:
    # Numbers become floats and the defaults are filled in
    if section:
        _keys(section, where, (), CLASS)
    if "vehicles" in section:
        _rates(section, "vehicles", where)
        _power(section, "vehicles", where)
        section["even"] = _number(section.get("even", 1.0), f"{where}.even")
        if section["even"] == 0:
            raise ValueError(f"{where}.even: expected a number above 0")
    section["electric"] = _electric(section.get("electric", 0.0), f"{where}.electric")
    if ("kwh_per_km" in section) != ("charger_kw" in section):
        raise ValueError(f"{where}: kwh_per_km and charger_kw go together")
    for key in ("max_hours", "range", "kwh_per_km", "charger_kw", "speed"):
        if key in section:
            section[key] = _number(section[key], f"{where}.{key}")
            if section[key] == 0:
                raise ValueError(f"{where}.{key}: expected a number above 0")
    for key in ("tours_a_day", "max_growth"):
        section[key] = _number(section.get(key, 1.0), f"{where}.{key}", 1)
    return section


def _check_segment(section: dict, where: str, classes: dict[str, dict]) -> None:
    # Numbers become floats and the defaults are filled in
    chain = section.get("chain") if isinstance(section, dict) else None
    if chain not in REQUIRED:
        raise ValueError(f"{where}.chain: expected {', '.join(REQUIRED)}, got {chain!r}")
    _keys(section, where, REQUIRED[chain], OPTIONAL[chain])
    if chain != "on_demand":
        key = "vehicles" if chain == "goods" else "class"
        given = section[key]
        names = given if chain == "goods" else list(given) if chain == "gig" and isinstance(given, dict) else [given]
        known = isinstance(names, list) and all(isinstance(name, str) and name in classes for name in names)
        if not known or not names or len(set(names)) < len(names):
            raise ValueError(f"{where}.{key}: expected {', '.join(classes)}, got {given!r}")
        if len(names) > MAX_CLASSES and chain == "goods":
            raise ValueError(f"{where}.{key}: expected at most {MAX_CLASSES} classes")
        for name in names:
            if chain not in NOT_OF_FIRMS and "vehicles" not in classes[name]:
                raise ValueError(f"classes.{name}: missing key 'vehicles', those of the firms, for {where}")
    for key in ("start_hours", "order_hours"):
        if key in section:
            section[key] = _shares_of(section[key], f"{where}.{key}", set(range(24)), "clock hour")
    for key in ("stop_minutes", "max_minutes"):
        if key in section:
            section[key] = _number(section[key], f"{where}.{key}")
            if section[key] == 0:
                raise ValueError(f"{where}.{key}: expected a number above 0")
    if chain == "gig" and isinstance(section["max_hours"], dict):  # the shares of the workers by their hours
        section["max_hours"] = _shares_of(section["max_hours"], f"{where}.max_hours", None, "hours")
        for hours in section["max_hours"]:
            if _number(hours, f"{where}.max_hours") > MAX_HOURS or hours == 0:
                raise ValueError(f"{where}.max_hours: expected hours above 0 and up to {MAX_HOURS:g}, got {hours!r}")
    elif "max_hours" in (*REQUIRED[chain], *OPTIONAL[chain]):
        section["max_hours"] = _number(section.get("max_hours", MAX_HOURS), f"{where}.max_hours")
        if chain in ("services", "gig") and section["max_hours"] > MAX_HOURS:
            raise ValueError(f"{where}.max_hours: expected at most {MAX_HOURS:g}")
    if chain == "goods" and isinstance(section["max_stops"], dict) and set(section["max_stops"]) & set(names):
        if set(section["max_stops"]) != set(names):
            raise ValueError(f"{where}.max_stops: expected one for each of {', '.join(names)}")
        for name, most in section["max_stops"].items():
            section["max_stops"][name] = _most(most, f"{where}.max_stops.{name}", chain)
    elif "max_stops" in section:
        section["max_stops"] = _most(section["max_stops"], f"{where}.max_stops", chain)
    if "stop_hours" in section:
        section["stop_hours"] = _number(section["stop_hours"], f"{where}.stop_hours")
        if section["stop_hours"] == 0:
            raise ValueError(f"{where}.stop_hours: expected a number above 0")

    if chain == "goods":
        receives = _keys(section["receives"], f"{where}.receives", (), SOURCES)
        _check_sources(receives, f"{where}.receives")
        suppliers = _keys(section["suppliers"], f"{where}.suppliers", ("firms", "vehicles_power", "time"), ("powers",))
        _rates(suppliers, "firms", f"{where}.suppliers")
        _powers(suppliers, f"{where}.suppliers")
        suppliers["vehicles_power"] = _number(suppliers["vehicles_power"], f"{where}.suppliers.vehicles_power")
        suppliers["time"] = _number(suppliers["time"], f"{where}.suppliers.time", -math.inf)
    elif chain == "gig":
        workers = _keys(section["workers"], f"{where}.workers", ("number", "time"), ("where",))
        workers["number"] = _number(workers["number"], f"{where}.workers.number")
        workers["time"] = _number(workers["time"], f"{where}.workers.time", -math.inf)
        if "where" in workers:
            _keys(workers["where"], f"{where}.workers.where")
        if isinstance(section["class"], dict):
            for name, of in section["class"].items():
                _keys(of, f"{where}.class.{name}", ("share",), ("where",))
                if "where" in of:
                    _keys(of["where"], f"{where}.class.{name}.where")
            shares = {name: of["share"] for name, of in section["class"].items()}
            for name, share in _shares_of(shares, f"{where}.class", None, "class").items():
                section["class"][name]["share"] = share
        if "electric" in section:
            if len(gig_classes(section)) > 1:
                raise ValueError(f"{where}.electric: with several classes, each has the electric share of its class")
            section["electric"] = _electric(section["electric"], f"{where}.electric")
    elif chain == "on_demand":
        _check_orders(section, where)
    elif chain == "parcels":
        parcels = _keys(section["parcels"], f"{where}.parcels", (), SOURCES)
        _check_sources(parcels, f"{where}.parcels")
        section["carriers"] = _shares_of(section["carriers"], f"{where}.carriers", None, "column of the zones")
        if "electric" in section:
            section["electric"] = _electric(section["electric"], f"{where}.electric")
    else:
        _check_customers(section["customers"], f"{where}.customers")
        _rates(section, "goes_out", where)
        go_on = _keys(section["go_on"], f"{where}.go_on", ("constant",), ("hours",))
        for key in go_on:
            go_on[key] = _number(go_on[key], f"{where}.go_on.{key}", -math.inf)
        if "driver_home" in section:
            home = _keys(section["driver_home"], f"{where}.driver_home", ("start", "end", "time"))
            home["time"] = _number(home["time"], f"{where}.driver_home.time", -math.inf)
            for key in ("start", "end"):
                home[key] = _number(home[key], f"{where}.driver_home.{key}")


def _check_orders(section: dict, where: str) -> None:
    orders = _keys(section["orders"], f"{where}.orders", (), SOURCES)
    pickups = _keys(section["pickups"], f"{where}.pickups", ("time",), SOURCES)
    _check_sources(orders, f"{where}.orders")
    _check_sources(pickups, f"{where}.pickups")
    pickups["time"] = _number(pickups["time"], f"{where}.pickups.time", -math.inf)
    section["pickup_minutes"] = _number(section["pickup_minutes"], f"{where}.pickup_minutes")
    if section["pickup_minutes"] >= section["max_minutes"]:
        raise ValueError(f"{where}.pickup_minutes: expected less than max_minutes")


def gig_classes(section: dict) -> dict[str, dict]:
    """The classes of the workers of a gig segment, each with its `share` of them and, if any, conditions `where`"""
    of = section["class"]
    return of if isinstance(of, dict) else {of: {"share": 1.0}}


def works_for(section: dict) -> list[str]:
    """The segments that the workers of a gig segment work for"""
    of = section["works_for"]
    return of if isinstance(of, list) else [of]


def _check_employer(section: dict, where: str, segments: dict[str, dict]) -> None:
    # A segment of parcels at most, with its carriers, all of them unless it names some, and any of orders
    names = works_for(section)
    known = [name for name, of in segments.items() if of["chain"] in ("parcels", "on_demand")]
    if not names or not all(name in known for name in names) or len(set(names)) < len(names):
        expected = ", ".join(known) or "a segment of parcels or orders, and there is none"
        raise ValueError(f"{where}.works_for: expected {expected}, got {section['works_for']!r}")
    parcels = [name for name in names if segments[name]["chain"] == "parcels"]
    if len(parcels) > 1:
        raise ValueError(f"{where}.works_for: expected at most one segment of parcels, got {', '.join(parcels)}")
    if not parcels:
        if found := [key for key in OF_PARCELS if key in section]:
            raise ValueError(f"{where}.{found[0]}: only for gig workers who bring parcels")
        return
    if missing := [key for key in ("max_stops", "stop_minutes") if key not in section]:
        raise ValueError(f"{where}: missing key {missing[0]!r}")
    carriers = segments[parcels[0]]["carriers"]
    chosen = section.setdefault("carriers", list(carriers))
    if not isinstance(chosen, list) or not chosen or not set(chosen) <= set(carriers):
        raise ValueError(f"{where}.carriers: expected some of {', '.join(carriers)}, got {chosen!r}")


def _meets(values: pd.Series, wanted: Any, where: str) -> np.ndarray:
    """bool, which values are the one wanted, one of a list, or from `min` to `max`"""
    if not isinstance(wanted, dict):
        return values.isin(wanted if isinstance(wanted, list) else [wanted]).to_numpy()
    _keys(wanted, where, (), ("min", "max"))
    if not pd.api.types.is_numeric_dtype(values):
        raise ValueError(f"{where}: min and max are for a numeric column")
    found = np.ones(len(values), bool)
    for key, within in (("min", np.greater_equal), ("max", np.less_equal)):
        if key in wanted:
            found &= within(values.to_numpy(), _number(wanted[key], f"{where}.{key}", -math.inf))
    return found


def _most(most: Any, where: str, chain: str) -> int | dict[int, float]:
    if chain != "goods" or not isinstance(most, dict):
        return _number(most, where, 1, int)
    return {_number(n, where, 1, int): share for n, share in _shares_of(most, where, None, "stops a tour").items()}


def most_stops(section: dict, vehicle_class: str) -> int | dict[int, float]:
    """The most stops of a tour of a class, or the shares of the firms by theirs"""
    most = section["max_stops"]
    return most[vehicle_class] if isinstance(most, dict) and vehicle_class in most else most


def _check_customers(section: dict, where: str) -> None:
    terms = ("time", "time_to_end", "charge")
    _keys(section, where, ("time",), (*SOURCES, *terms[1:], "weight"))
    _check_sources(section, where)
    for key in terms:
        if key in section:
            section[key] = _number(section[key], f"{where}.{key}", -math.inf)


def _check_sources(section: dict, where: str) -> None:
    if "firms" not in section and "households" not in section:
        raise ValueError(f"{where}: expected firms, households or both")
    for key in ("firms", "households"):
        if key in section:
            _rates(section, key, where)
    if "firms" in section:
        _power(section, "firms", where)


def _power(section: dict, key: str, where: str) -> None:
    # Those of the size of a firm, which multiplies its rate in `key`
    if "jobs_power" not in section:
        raise ValueError(f"{where}: missing key 'jobs_power', the power of the jobs of a firm")
    power = section["jobs_power"] = _by_industry(section["jobs_power"], f"{where}.jobs_power")
    if isinstance(power, dict) and (missing := [name for name in section[key] if name not in power]):
        raise ValueError(f"{where}.jobs_power: missing industry {missing[0]!r}")
    if "jobs" in section.get("powers", ()):
        raise ValueError(f"{where}.powers: the power of the jobs is jobs_power")
    _powers(section, where)


def _powers(section: dict, where: str) -> None:
    if "powers" in section:
        named = _keys(section["powers"], f"{where}.powers")
        section["powers"] = {str(name): _by_industry(power, f"{where}.powers.{name}") for name, power in named.items()}


def _by_industry(power: Any, where: str) -> float | dict[str, float]:
    if isinstance(power, dict):
        return {str(name): _number(value, f"{where}.{name}") for name, value in _keys(power, where).items()}
    return _number(power, where)


def powers(section: dict) -> dict[str, float | dict[str, float]]:
    """The powers of the columns of the firms that multiply the rates of a section, for all or by industry"""
    jobs = {"jobs": section["jobs_power"]} if "jobs_power" in section else {}
    return jobs | section.get("powers", {})


def _rates(section: dict, key: str, where: str) -> None:
    where = f"{where}.{key}"
    section[key] = {str(name): _number(rate, f"{where}.{name}") for name, rate in _keys(section[key], where).items()}


def _shares_of(shares: Any, where: str, known: Collection | None, what: str) -> dict:
    if not isinstance(shares, dict) or not shares or (known is not None and not set(shares) <= set(known)):
        raise ValueError(f"{where}: expected shares by {what}")
    shares = {name: _number(share, f"{where}.{name}") for name, share in shares.items()}
    if not sum(shares.values()) > 0:
        raise ValueError(f"{where}: expected a share above 0")
    return shares


def _electric(value: Any, where: str) -> float | str:
    if isinstance(value, str):
        return value
    share = _number(value, where)
    if share > 1:
        raise ValueError(f"{where}: expected a share, from 0 to 1, or the name of a column with it")
    return share


def _shares(values: np.ndarray, where: str) -> None:
    if not ((values >= 0) & (values <= 1)).all():
        raise ValueError(f"{where}: expected shares from 0 to 1 in every row of the column")


def _keys(section: Any, where: str, required: Collection[str] = (), optional: Collection[str] | None = None) -> dict:
    if not isinstance(section, dict) or not section:
        raise ValueError(f"{where}: expected a mapping, got {section!r}")
    if missing := [key for key in required if key not in section]:
        raise ValueError(f"{where}: missing key {missing[0]!r}")
    known = (*required, *(optional or ()))
    if known and (unknown := [key for key in section if key not in known]):
        raise ValueError(f"{where}: unknown key {unknown[0]!r}; expected one of {', '.join(known)}")
    return section


def _number(value: Any, where: str, lowest: float = 0, kind: type = float) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < lowest:
        least = "" if lowest == -math.inf else f" of at least {lowest:g}"
        raise ValueError(f"{where}: expected a number{least}, got {value!r}")
    if kind(value) != value:
        raise ValueError(f"{where}: expected a whole number, got {value!r}")
    return kind(value)
