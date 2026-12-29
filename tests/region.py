"""A made-up region: zones scattered over a square, straight roads, and a segment of each kind."""

from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from aequilibrae.matrix import AequilibraeMatrix

SPEEDS = {"night": 50, "am": 28, "midday": 38, "pm": 25}  # km/h; the free-flow speed is that of the night
SEGMENTS = {
    "trades": {
        "class": "lcv",
        "tour": "sequential",
        "vehicle_days": {"jobs": 0.05},
        "start_hours": {6: 0.3, 7: 0.5, 8: 0.2},
        "driver_home": {"start": 0.5, "end": 0.4, "size": {"households": 1}, "time": -0.05},
        "next_stop": {"size": {"households": 1, "jobs": 0.3}, "time": -0.06, "time_to_end": -0.02, "charge": -0.1},
        "go_on": {"constant": 1.8, "hours": -0.2},
        "stop_minutes": 50,
    },
    "deliveries": {
        "class": "rigid",
        "tour": "planned",
        "stops": {"depots": 40},
        "start_hours": {5: 0.4, 6: 0.6, 10: 0.2},
        "next_stop": {"size": {"jobs": 1}, "time": -0.03},
        "max_stops": 12,
        "max_hours": 8,
        "stop_minutes": 25,
    },
}


def write_region(folder: Path, n_zones: int = 60, **changes) -> Path:
    """Write the zones and the settings, with `changes` to them, and return the path of the settings"""
    draws = np.random.default_rng(7)
    zones = pd.DataFrame(
        {
            "zone_id": 10 * np.arange(1, n_zones + 1),
            "x": draws.uniform(0, 40, n_zones),
            "y": draws.uniform(0, 40, n_zones),
            "households": draws.integers(200, 2_000, n_zones),
            "jobs": draws.integers(50, 3_000, n_zones),
            "depots": draws.random(n_zones) < 0.2,
        }
    )
    zones["depots"] = zones["depots"].astype(int)
    zones.to_csv(folder / "zones.csv", index=False)
    settings = {
        "seed": 1,
        "zones": "zones.csv",
        "periods": {"night": [19, 7], "am": [7, 9], "midday": [9, 16], "pm": [16, 19]},
        "classes": ["lcv", "rigid"],
        "segments": SEGMENTS,
    }
    path = folder / "settings.yml"
    path.write_text(yaml.safe_dump(settings | changes, sort_keys=False), encoding="utf-8")
    return path


def set_skims(model) -> None:
    zones = pd.read_csv(model.settings.path.parent / "zones.csv")
    x, y = zones["x"].to_numpy(), zones["y"].to_numpy()
    distance = np.hypot(x[:, None] - x, y[:, None] - y) * 1.3 + 0.2
    for period, speed in SPEEDS.items():
        road = AequilibraeMatrix(index=zones["zone_id"].to_numpy())
        road.update({"time": distance / speed * 60, "distance": distance})
        model.skims.set_road(period, road)
        if period == "night":
            model.skims.set_free_flow(road)
