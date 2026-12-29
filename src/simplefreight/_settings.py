"""The settings file, the zones and the zone rules."""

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

REQUIRED = {  # keys of a segment by kind of tour
    "sequential": ("class", "tour", "vehicle_days", "start_hours", "next_stop", "go_on", "stop_minutes"),
    "planned": ("class", "tour", "stops", "start_hours", "next_stop", "max_stops", "max_hours", "stop_minutes"),
}
OPTIONAL = {"sequential": ("driver_home", "max_hours"), "planned": ()}
RATE = {"sequential": "vehicle_days", "planned": "stops"}  # the key of the rates of each kind
MAX_HOURS = 24.0  # of a sequential tour, unless the settings say less


@dataclass(frozen=True)
class Period:
    """A period of the day, from the clock hour `start` to `end`"""

    name: str
    start: int
    end: int


@dataclass
class Settings:
    """The settings; `segments` holds the sections of the file, whose values `calibrate` changes in place"""

    path: Path
    file: dict
    seed: int
    threads: int
    replications: int
    intrazonal_ratio: float
    periods: tuple[Period, ...]
    classes: tuple[str, ...]
    segments: dict[str, dict]

    @property
    def period_of_hour(self) -> np.ndarray:
        """int8[24], the index of the period of each clock hour"""
        hours = np.empty(24, np.int8)
        for p, period in enumerate(self.periods):
            hours[_hours(period)] = p
        return hours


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

    def size(self, weights: dict[str, float]) -> np.ndarray:
        """float64 per zone, the sum of weight times column"""
        total = np.zeros(len(self))
        for name, weight in weights.items():
            total += weight * self.table[name].to_numpy()
        return total

    def stop_size(self, stop: dict) -> np.ndarray:
        """float64 per zone, the size of a section `next_stop`, times the column of its weight"""
        return self.size(stop["size"]) * (self.table[stop["weight"]].to_numpy() if "weight" in stop else 1.0)

    def check(self, weights: Collection[str], where: str) -> None:
        for name in weights:
            if name not in self.table:
                raise ValueError(f"{where}: {self.name} has no numeric column {name!r}")
            if not (np.isfinite(self.table[name]) & (self.table[name] >= 0)).all():
                raise ValueError(f"{self.name}: column {name!r} has negative or missing values")


@dataclass
class ZoneRules:
    """The rules by class, period and zone: whether a zone is closed to stops, and its daily charge"""

    closed: np.ndarray
    charge: np.ndarray

    @classmethod
    def read(cls, source: Path | pd.DataFrame | None, settings: Settings, zones: Zones) -> ZoneRules:
        shape = len(settings.classes), len(settings.periods), len(zones)
        rules = cls(np.zeros(shape, bool), np.zeros(shape))
        if source is None:
            return rules
        table = source if isinstance(source, pd.DataFrame) else read_table(source, "zone_rules")
        names = {"class": settings.classes, "period": tuple(period.name for period in settings.periods)}
        for column in ("zone_id", *names):
            if column not in table:
                raise ValueError(f"zone_rules: missing column {column!r}")
        zone = pd.Index(zones.ids).get_indexer(table["zone_id"])
        if (zone < 0).any():
            raise ValueError(f"zone_rules: unknown zone_id {table['zone_id'].to_numpy()[zone < 0][0]}")
        chosen = []
        for column, known in names.items():
            values = table[column].to_numpy(object)
            if unknown := set(values) - {*known, "all"}:
                raise ValueError(f"zone_rules: unknown {column} {unknown.pop()!r}; expected all, {', '.join(known)}")
            chosen.append([slice(None) if value == "all" else known.index(value) for value in values])
        none = pd.Series(0.0, table.index)
        closed = table.get("closed", none).fillna(0).to_numpy(bool)
        charge = table.get("daily_charge", none).fillna(0).to_numpy(np.float64)
        for c, p, z, shut, price in zip(*chosen, zone, closed, charge, strict=True):
            rules.closed[c, p, z] |= shut
            rules.charge[c, p, z] = np.maximum(rules.charge[c, p, z], price)
        return rules


def segment_key(name: str) -> int:
    """The number of a segment in the keyed draws, from its name: other segments don't change it"""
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


def read_settings(path: Path) -> tuple[Settings, Zones, ZoneRules]:
    """The settings of a file, and the zones and zone rules that it names"""
    with path.open(encoding="utf-8") as stream:
        file = yaml.safe_load(stream)
    required = ("zones", "periods", "classes", "segments")
    optional = ("seed", "threads", "replications", "intrazonal_ratio", "zone_rules")
    _keys(file, "settings", required, optional)
    periods = _periods(file["periods"])
    classes = tuple(file["classes"])
    zones = Zones(path.parent, file["zones"])
    # Copies, as YAML anchors may share parts between segments and calibration changes each on its own
    file["segments"] = {name: copy.deepcopy(part) for name, part in _keys(file["segments"], "segments").items()}
    for name, section in file["segments"].items():
        if name in classes:
            raise ValueError(f"segments: {name!r} is also the name of a class")
        _check_segment(section, f"segments.{name}", classes, zones)
    settings = Settings(
        path,
        file,
        seed=_number(file.get("seed", 1), "seed", kind=int),
        threads=_number(file.get("threads", 0), "threads", kind=int),
        replications=_number(file.get("replications", 1), "replications", 1, int),
        intrazonal_ratio=_number(file.get("intrazonal_ratio", 0.5), "intrazonal_ratio"),
        periods=periods,
        classes=classes,
        segments=file["segments"],
    )
    source = path.parent / file["zone_rules"] if file.get("zone_rules") else None
    return settings, zones, ZoneRules.read(source, settings, zones)


def _hours(period: Period) -> list[int]:
    return [hour % 24 for hour in range(period.start, period.end + 24 * (period.end <= period.start))]


def _periods(section: dict) -> tuple[Period, ...]:
    periods = tuple(Period(str(name), *hours) for name, hours in _keys(section, "periods").items())
    if sorted(hour for period in periods for hour in _hours(period)) != list(range(24)):
        raise ValueError("periods: expected the start and end hours of periods that cover each hour of the day once")
    return periods


def _check_segment(section: dict, where: str, classes: tuple[str, ...], zones: Zones) -> None:
    # Numbers become floats and the defaults are filled in
    kind = section.get("tour") if isinstance(section, dict) else None
    if kind not in REQUIRED:
        raise ValueError(f"{where}.tour: expected {' or '.join(REQUIRED)}, got {kind!r}")
    _keys(section, where, REQUIRED[kind], OPTIONAL[kind])
    if section["class"] not in classes:
        raise ValueError(f"{where}.class: expected one of {', '.join(classes)}, got {section['class']!r}")
    _weights(section, RATE[kind], where, zones)
    hours = section["start_hours"]
    if not isinstance(hours, dict) or not hours or not set(hours) <= set(range(24)):
        raise ValueError(f"{where}.start_hours: expected shares by clock hour, 0 to 23")
    section["start_hours"] = {hour: _number(share, f"{where}.start_hours.{hour}") for hour, share in hours.items()}
    if not sum(section["start_hours"].values()) > 0:
        raise ValueError(f"{where}.start_hours: expected a share above 0")

    stop = _keys(section["next_stop"], f"{where}.next_stop", ("size", "time"), ("weight", "time_to_end", "charge"))
    _weights(stop, "size", f"{where}.next_stop", zones)
    if "weight" in stop:
        zones.check([stop["weight"]], f"{where}.next_stop.weight")
    for key in stop.keys() - {"size", "weight"}:
        stop[key] = _number(stop[key], f"{where}.next_stop.{key}", -math.inf)
    section["stop_minutes"] = _number(section["stop_minutes"], f"{where}.stop_minutes")
    if section["stop_minutes"] == 0:
        raise ValueError(f"{where}.stop_minutes: expected a number above 0")
    section["max_hours"] = _number(section.get("max_hours", MAX_HOURS), f"{where}.max_hours")
    if kind == "planned":
        if "time_to_end" in stop or "charge" in stop:
            raise ValueError(f"{where}.next_stop: planned tours take size, weight and time only")
        section["max_stops"] = _number(section["max_stops"], f"{where}.max_stops", 1, int)
        return
    if section["max_hours"] > MAX_HOURS:
        raise ValueError(f"{where}.max_hours: expected at most {MAX_HOURS:g}")
    go_on = _keys(section["go_on"], f"{where}.go_on", ("constant",), ("hours",))
    for key in go_on:
        go_on[key] = _number(go_on[key], f"{where}.go_on.{key}", -math.inf)
    if "driver_home" in section:
        home = _keys(section["driver_home"], f"{where}.driver_home", ("start", "end", "size", "time"))
        _weights(home, "size", f"{where}.driver_home", zones)
        home["time"] = _number(home["time"], f"{where}.driver_home.time", -math.inf)
        for key in ("start", "end"):
            home[key] = _number(home[key], f"{where}.driver_home.{key}")


def _keys(section: Any, where: str, required: Collection[str] = (), optional: Collection[str] | None = None) -> dict:
    if not isinstance(section, dict) or not section:
        raise ValueError(f"{where}: expected a mapping, got {section!r}")
    if missing := [key for key in required if key not in section]:
        raise ValueError(f"{where}: missing key {missing[0]!r}")
    known = (*required, *(optional or ()))
    if known and (unknown := [key for key in section if key not in known]):
        raise ValueError(f"{where}: unknown key {unknown[0]!r}; expected one of {', '.join(known)}")
    return section


def _weights(section: dict, key: str, where: str, zones: Zones) -> None:
    where = f"{where}.{key}"
    section[key] = {name: _number(value, f"{where}.{name}") for name, value in _keys(section[key], where).items()}
    zones.check(section[key], where)


def _number(value: Any, where: str, lowest: float = 0, kind: type = float) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < lowest:
        least = "" if lowest == -math.inf else f" of at least {lowest:g}"
        raise ValueError(f"{where}: expected a number{least}, got {value!r}")
    if kind(value) != value:
        raise ValueError(f"{where}: expected a whole number, got {value!r}")
    return kind(value)
