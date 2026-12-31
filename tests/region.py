"""A made-up region: zones scattered over a square, straight roads, firms, households and a segment of each chain."""

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from aequilibrae.matrix import AequilibraeMatrix

SPEEDS = {"night": 50, "am": 28, "midday": 38, "pm": 25}  # km/h; the free-flow speed is that of the night
CLASSES: dict[str, dict[str, Any]] = {
    "lcv": {
        "vehicles": {"construction": 0.6, "wholesale": 0.4, "office": 0.05},
        "jobs_power": 0.5,
        "even": 0.5,
        "electric": 0.3,
        "max_hours": 10,
    },
    "rigid": {"vehicles": {"wholesale": 0.5, "retail": 0.05}, "jobs_power": 0.6, "electric": 0.2, "max_hours": 10},
}
SEGMENTS: dict[str, dict[str, Any]] = {
    "trades": {
        "chain": "services",
        "class": "lcv",
        "goes_out": {"construction": 0.7, "office": 0.5},
        "start_hours": {6: 0.3, 7: 0.5, 8: 0.2},
        "driver_home": {"start": 0.5, "end": 0.4, "time": -0.05},
        "customers": {
            "households": {"constant": 1},
            "firms": {"office": 1, "retail": 1},
            "jobs_power": 1,
            "time": -0.06,
            "time_to_end": -0.02,
            "charge": -0.1,
        },
        "go_on": {"constant": 1.8, "hours": -0.2},
        "stop_minutes": 50,
    },
    "deliveries": {
        "chain": "goods",
        "vehicles": ["rigid"],
        "receives": {"firms": {"retail": 1.2, "construction": 0.4}, "jobs_power": 0.5},
        "suppliers": {"firms": {"wholesale": 1, "retail": 0.4}, "vehicles_power": 1, "time": -0.03},
        "start_hours": {5: 0.4, 6: 0.6, 10: 0.2},
        "max_stops": 12,
        "max_hours": 8,
        "stop_minutes": 25,
    },
}
PARCELS: dict[str, Any] = {
    "chain": "parcels",
    "class": "lcv",
    "parcels": {"households": {"persons": 0.05}, "firms": {"office": 0.1, "retail": 0.2}, "jobs_power": 0.5},
    "carriers": {"post": 0.6, "express": 0.4},
    "electric": 0.3,
    "start_hours": {7: 1},
    "max_stops": 80,
    "max_hours": 8,
    "stop_minutes": 3,
}
GIG: dict[str, Any] = {
    "chain": "gig",
    "class": "car",
    "works_for": "parcels",
    "workers": {"number": 30, "time": -0.1},
    "start_hours": {9: 0.6, 16: 0.4},
    "max_stops": 25,
    "max_hours": 4,
    "stop_minutes": 4,
}
ON_DEMAND: dict[str, Any] = {
    "chain": "on_demand",
    "orders": {"households": {"persons": 0.03}, "firms": {"office": 0.05}, "jobs_power": 0.5},
    "order_hours": {11: 1, 12: 3, 13: 1, 18: 1, 19: 3, 20: 3, 21: 1},
    "pickups": {"firms": {"retail": 1.0}, "jobs_power": 0.5, "time": -0.1},
    "pickup_minutes": 5,
    "max_minutes": 45,
    "stop_minutes": 3,
}
RIDERS: dict[str, Any] = {  # the gig workers who bring the orders
    "chain": "gig",
    "class": "moto",
    "works_for": "meals",
    "workers": {"number": 200, "time": -0.05},
    "start_hours": {10: 1, 11: 2, 17: 1, 18: 2},
    "max_hours": {3: 1, 5: 1, 9: 0.5},
}
INDUSTRIES = {"construction": 0.2, "wholesale": 0.1, "office": 0.4, "retail": 0.3}


def write_region(folder: Path, n_zones: int = 60, firms_a_zone: int = 40, **changes) -> Path:
    """Write the zones, firms, households and settings, with `changes` to these, and return the path of the settings"""
    draws = np.random.default_rng(7)
    ids = 10 * np.arange(1, n_zones + 1)
    zones = pd.DataFrame({"zone_id": ids, "x": draws.uniform(0, 40, n_zones), "y": draws.uniform(0, 40, n_zones)})
    for carrier, every in (("post", 6), ("express", 20)):  # the nearest depot of each
        at = zones[::every]
        away = np.hypot(*(zones[axis].to_numpy()[:, None] - at[axis].to_numpy() for axis in "xy"))
        zones[carrier] = at["zone_id"].to_numpy()[away.argmin(axis=1)]
    n = n_zones * firms_a_zone
    industry = draws.choice(list(INDUSTRIES), n, p=list(INDUSTRIES.values()))
    jobs = np.ceil(draws.lognormal(1.5, 1.2, n)).astype(int)
    firms = pd.DataFrame(
        {"firm_id": np.arange(n) + 1, "zone_id": draws.choice(ids, n), "industry": industry, "jobs": jobs}
    )
    firms.to_parquet(folder / "firms.parquet")
    n *= 5
    households = {
        "household_id": np.arange(n) + 1,
        "home_zone_id": draws.choice(ids, n),
        "persons": draws.integers(1, 6, n),
    }
    pd.DataFrame(households).to_parquet(folder / "households.parquet")
    zones["jobs"] = zones["zone_id"].map(firms.groupby("zone_id")["jobs"].sum())
    zones["households"] = zones["zone_id"].map(pd.Series(households["home_zone_id"]).value_counts())
    zones.to_csv(folder / "zones.csv", index=False)
    settings = {
        "seed": 1,
        "zones": "zones.csv",
        "firms": "firms.parquet",
        "households": "households.parquet",
        "periods": {"night": [19, 7], "am": [7, 9], "midday": [9, 16], "pm": [16, 19]},
        "classes": CLASSES,
        "segments": SEGMENTS | {"parcels": PARCELS},
    }
    path = folder / "settings.yml"
    path.write_text(yaml.safe_dump(settings | changes, sort_keys=False), encoding="utf-8")
    return path


def ban(zones, vehicles=("lcv", "rigid"), **more) -> dict:
    """The section `bans` with one of them"""
    return {"centre": {"zones": [int(zone) for zone in zones], "vehicles": list(vehicles)} | more}


def road_skim(zones: pd.DataFrame, speed: float) -> AequilibraeMatrix:
    x, y = zones["x"].to_numpy(), zones["y"].to_numpy()
    distance = np.hypot(x[:, None] - x, y[:, None] - y) * 1.3 + 0.2
    road = AequilibraeMatrix(index=zones["zone_id"].to_numpy())
    road.update({"time": distance / speed * 60, "distance": distance})
    return road


def set_skims(model) -> None:
    zones = pd.read_csv(model.settings.path.parent / "zones.csv")
    for period, speed in SPEEDS.items():
        road = road_skim(zones, speed)
        model.skims.set_road(period, road)
        if period == "night":
            model.skims.set_free_flow(road)
