"""The Python of the Explore page, which runs in the browser under Pyodide: explore.js calls these functions.

It reads the model with the package's own `_settings.py`, and returns plain data for the page to draw.
"""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pandas.compat
import yaml

from simplefreight._settings import RATE, Settings, ZoneRules, Zones, read_settings, read_table

KINDS = {"sequential": "Sequential tours", "planned": "Planned tours"}
LATE = 12  # hours after which most vehicles should have finished
TARGETS = "targets.csv"  # beside the settings, as in the example


def find_pyarrow() -> None:
    """Let pandas find the pyarrow that the page installed after it"""
    pandas.compat.HAS_PYARROW = True


def model_files(settings_path: str) -> str:
    """The files that the settings name, as a JSON list of paths; none for settings that can't be read yet"""
    folder = Path(settings_path).parent
    try:
        file = yaml.safe_load(Path(settings_path).read_text(encoding="utf-8"))
        zones, rules = file["zones"], file.get("zone_rules")
        names = [zones["database"] if isinstance(zones, dict) else zones, *([rules] if rules else [])]
        return json.dumps([_absolute(folder / name) for name in names])
    except (yaml.YAMLError, KeyError, TypeError, AttributeError):
        return "[]"  # open_model says what is wrong


def open_model(settings_path: str) -> str:
    """The pages of a model as JSON, or its first mistake as `error`"""
    path = Path(settings_path)
    try:
        settings, zones, rules = read_settings(path)
        targets = _targets(path.parent / TARGETS)
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as error:
        return json.dumps({"error": f"{path.name}: {error}".replace("/model/", "")})
    ids = {name: f"s{i}" for i, name in enumerate(settings.segments)}
    groups = {"Inputs": ["settings", "zones", "zone_rules", "skims"]}
    for kind, title in KINDS.items():
        if nodes := [ids[name] for name, section in settings.segments.items() if section["tour"] == kind]:
            groups[title] = nodes
    tables = {
        "settings": _settings_tables(settings),
        "zone_rules": _rule_tables(settings, rules),
        **{ids[name]: _segment_tables(name, settings, zones, targets) for name in settings.segments},
    }
    titles = {"settings": "Settings", "zones": "Zones", "zone_rules": "Zone rules", "skims": "Skims"}
    result = {
        "diagram": _diagram(settings, zones, rules, ids),
        "groups": groups | {"Outputs": ["outputs"]},
        "titles": titles | {node: name for name, node in ids.items()} | {"outputs": "Tours, trips and matrices"},
        "tables": tables,
        "columns": _columns(settings, zones, ids),
        "segments": {
            ids[name]: _segment(section, zones, rules, settings) for name, section in settings.segments.items()
        },
        "warnings": _warnings(settings, zones, rules, ids),
    }
    return json.dumps(result, allow_nan=False)


def _absolute(path: Path) -> str:
    return path.resolve().as_posix()


def _targets(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    table = read_table(path, TARGETS)
    return table if {"measure", "group", "target"} <= set(table) else None


def _row(name: str, *values: float | str | None) -> dict:
    return {"name": name, "values": [None if isinstance(v, float) and not math.isfinite(v) else v for v in values]}


def _table(title: str, columns: list[str], rows: list[dict], note: str = "") -> dict:
    return {"title": title, "columns": columns, "rows": rows, "note": note}


def _settings_tables(settings: Settings) -> list[dict]:
    general = ("seed", "replications", "threads", "intrazonal_ratio")
    segments = settings.segments.items()
    return [
        _table(
            "Segments",
            ["class", "tour"],
            [_row(name, section["class"], section["tour"]) for name, section in segments],
        ),
        _table("Periods", ["from", "to"], [_row(p.name, f"{p.start}:00", f"{p.end}:00") for p in settings.periods]),
        _table("General", ["value"], [_row(name, getattr(settings, name)) for name in general]),
    ]


def _rule_tables(settings: Settings, rules: ZoneRules) -> list[dict]:
    names = [period.name for period in settings.periods]
    found = []
    if rules.closed.any():
        rows = [_row(name, *map(int, rules.closed[c].sum(axis=1))) for c, name in enumerate(settings.classes)]
        found.append(_table("Closed zones", names, rows))
    if rules.charge.any():
        rows = [_row(name, *map(int, (rules.charge[c] > 0).sum(axis=1))) for c, name in enumerate(settings.classes)]
        found.append(_table("Zones with a daily charge", names, rows))
        rows = [_row(name, *map(float, rules.charge[c].max(axis=1))) for c, name in enumerate(settings.classes)]
        found.append(_table("Largest daily charge", names, rows))
    return found


def _weights_table(title: str, weights: dict[str, float], zones: Zones, columns: list[str], total: bool) -> dict:
    """A row per zone column: its weight, its total over the zones, and what it adds"""
    parts = {name: weight * zones.table[name].sum() for name, weight in weights.items()}
    whole = sum(parts.values())
    rows = [
        _row(
            name,
            weight,
            float(zones.table[name].sum()),
            *([float(parts[name])] if total else []),
            f"{parts[name] / whole:.0%}" if whole else None,
        )
        for name, weight in weights.items()
    ]
    return _table(title, columns, rows)


def _segment_tables(name: str, settings: Settings, zones: Zones, targets: pd.DataFrame | None) -> list[dict]:
    section = settings.segments[name]
    rate, stop = RATE[section["tour"]], section["next_stop"]
    unit = "vehicles" if rate == "vehicle_days" else "stops"
    tables = [
        _weights_table(rate, section[rate], zones, ["rate", "zones' total", f"{unit} a day", "share"], True),
        _weights_table("next_stop.size", stop["size"], zones, ["weight", "zones' total", "share of the size"], False),
    ]
    coefficients = [
        _row(f"next_stop.{key}", stop[key], _reading(key, stop[key]))
        for key in ("time", "time_to_end", "charge")
        if key in stop
    ]
    if "weight" in stop:
        coefficients.append(_row("next_stop.weight", stop["weight"], "a zone column that multiplies the size"))
    coefficients += [
        _row(f"go_on.{key}", value, "of another stop" if key == "constant" else "for each hour since the start")
        for key, value in section.get("go_on", {}).items()
    ]
    limits = {"stop_minutes": "of each stop", "max_stops": "of a tour", "max_hours": "of a tour, driving and stops"}
    if section["tour"] == "sequential":
        limits["max_hours"] = "since the start, for another stop"
    coefficients += [_row(key, section[key], text) for key, text in limits.items() if key in section]
    tables.append(_table("Coefficients and limits", ["value", ""], coefficients))
    if home := section.get("driver_home"):
        rows = [
            _row(key, home[key], text)
            for key, text in (("start", "share that start there"), ("end", "share that end there"))
        ]
        rows.append(_row("time", home["time"], _reading("time", home["time"]).replace("a zone", "a home")))
        tables.append(_table("driver_home", ["value", ""], rows))
        tables.append(
            _weights_table(
                "driver_home.size", home["size"], zones, ["weight", "zones' total", "share of the size"], False
            )
        )
    made, size = zones.size(section[rate]), zones.stop_size(stop)
    tables.append(_largest(f"Zones with most {unit}", unit, zones, made))
    tables.append(_largest("Zones with most size for a stop", "size", zones, size))
    if targets is not None:
        mine = targets[targets["group"].isin([name, section["class"]])]
        if len(mine):
            period = mine["period"].fillna("") if "period" in mine else [""] * len(mine)
            rows = [
                _row(f"{m} {p}".strip(), g, float(t))
                for m, p, g, t in zip(mine["measure"], period, mine["group"], mine["target"], strict=True)
            ]
            tables.append(
                _table("Calibration targets", ["group", "target"], rows, f"From {TARGETS}, beside the settings.")
            )
    return tables


def _largest(title: str, unit: str, zones: Zones, values: np.ndarray, count: int = 5) -> dict:
    order = np.argsort(-values, kind="stable")[:count]
    total = values.sum()
    rows = [_row(f"zone {zones.ids[z]}", float(values[z]), f"{values[z] / total:.0%}") for z in order if values[z] > 0]
    return _table(title, [unit, "share"], rows)


def _reading(key: str, value: float) -> str:
    """What a coefficient does, in words"""
    if value >= 0:
        return "no effect" if value == 0 else "above 0: more is better"
    half = math.log(2) / -value
    if key == "charge":
        return f"a daily charge of {half:.3g} halves the odds of a zone"
    return f"{half:.3g} minutes more halve the odds of a zone"


def _columns(settings: Settings, zones: Zones, ids: dict[str, str]) -> list[dict]:
    uses = {name: [] for name in zones.table}
    for name, section in settings.segments.items():
        stop, home = section["next_stop"], section.get("driver_home", {})
        rate = RATE[section["tour"]]
        named = [(rate, section[rate]), ("next_stop.size", stop["size"]), ("driver_home.size", home.get("size", {}))]
        named.append(("next_stop.weight", [stop["weight"]] if "weight" in stop else []))
        for key, weights in named:
            for column in weights:
                uses[column].append([ids[name], key])
    return [
        {"name": name, "total": float(np.nansum(zones.table[name])), "uses": uses[name]}
        for name in sorted(uses)
        if name != "ogc_fid"
    ]


def _segment(section: dict, zones: Zones, rules: ZoneRules, settings: Settings) -> dict:
    """What the example vehicle of the page reads"""
    made = zones.size(section[RATE[section["tour"]]])
    charge = rules.charge[settings.classes.index(section["class"])]
    keep = ("class", "tour", "stop_minutes", "max_hours", "max_stops", "go_on")
    return {key: section[key] for key in keep if key in section} | {
        "start_hours": [section["start_hours"].get(hour, 0.0) for hour in range(24)],
        "next_stop": {
            key: value for key, value in section["next_stop"].items() if key in ("time", "time_to_end", "charge")
        },
        "total": float(made.sum()),
        "largest": float(made.max()),
        "daily_charge": float(charge.max()),
    }


def _warnings(settings: Settings, zones: Zones, rules: ZoneRules, ids: dict[str, str]) -> list[dict]:
    """Values that a run takes but that are likely mistakes"""
    found = []

    def warn(node: str, key: str, value: object, message: str) -> None:
        found.append({"node": node, "key": key, "value": str(value), "message": message})

    used = {section["class"] for section in settings.segments.values()}
    for name in settings.classes:
        if name not in used:
            warn("settings", "classes", name, "no segment has this class")
    for name, section in settings.segments.items():
        node, stop, home = ids[name], section["next_stop"], section.get("driver_home", {})
        rate = RATE[section["tour"]]
        signs = [("next_stop", stop, key) for key in ("time", "time_to_end", "charge")]
        signs += [("go_on", section.get("go_on", {}), "hours"), ("driver_home", home, "time")]
        for part, values, key in signs:
            if values.get(key, -1) > 0:
                more = (
                    "hours at work make another stop more likely" if part == "go_on" else "more of it attracts vehicles"
                )
                warn(node, f"{part}.{key}", values[key], f"normally below 0: here {more}")
        for key, weights in (
            (rate, section[rate]),
            ("next_stop.size", stop["size"]),
            ("driver_home.size", home.get("size", {})),
        ):
            for column in weights:
                if zones.table[column].sum() == 0:
                    warn(node, f"{key}.{column}", weights[column], "the column is 0 in every zone, so it adds nothing")
        total = zones.size(section[rate]).sum()
        if total < 1:
            warn(node, rate, f"{total:.2g}", "in the whole city, less than one a day")
        for key in ("start", "end"):
            if home.get(key, 0) > 1:
                warn(node, f"driver_home.{key}", home[key], "a share above 1")
        charged = rules.charge[settings.classes.index(section["class"])].any()
        if section["tour"] == "planned":
            if section["stop_minutes"] > 60 * section["max_hours"]:
                warn(node, "max_hours", section["max_hours"], "shorter than a single stop: no stop can be served")
            continue
        if charged and "charge" not in stop:
            warn(node, "next_stop", "no charge", "its class has daily charges, so a run stops without this coefficient")
        go_on = section["go_on"]
        late = go_on["constant"] + go_on.get("hours", 0.0) * LATE
        if section["max_hours"] > LATE and late > 0:
            message = f"after {LATE} hours, {1 / (1 + math.exp(-late)):.0%} of the vehicles still go on after a stop"
            warn(node, "go_on.constant", go_on["constant"], message)
    return found


def _diagram(settings: Settings, zones: Zones, rules: ZoneRules, ids: dict[str, str]) -> str:
    def text(value: object) -> str:
        return str(value).replace("&", "&amp;").replace('"', "#quot;").replace("<", "&lt;")

    count = int((rules.closed.any(axis=(0, 1)) | rules.charge.any(axis=(0, 1))).sum())
    lines = [
        "flowchart LR",
        '  subgraph inputs["Inputs"]',
        "    direction TB",
        f'    settings[("Settings<br/>{len(settings.segments)} segments, {len(settings.periods)} periods")]',
        f'    zones[("Zones<br/>{len(zones)} zones")]',
        f'    zone_rules[("Zone rules<br/>{f"{count} zones" if count else "none"}")]',
        '    skims[("Skims<br/>by period")]',
        "  end",
    ]
    for kind, title in KINDS.items():
        rate = "vehicles" if kind == "sequential" else "stops"
        mine = {name: part for name, part in settings.segments.items() if part["tour"] == kind}
        if not mine:
            continue
        lines += [f'  subgraph {kind}["{title}"]', "    direction TB"]
        for name, section in mine.items():
            total = zones.size(section[RATE[kind]]).sum()
            lines.append(f'    {ids[name]}["{text(name)}<br/>{text(section["class"])}, {total:,.0f} {rate} a day"]')
        lines += ["  end", f"  inputs --> {kind}", f"  {kind} --> outputs"]
    lines.append(f'  outputs["Tours, trips and matrices<br/>{text(", ".join(settings.classes))}"]')
    nodes = ["settings", "zones", "zone_rules", "skims", *ids.values(), "outputs"]
    return "\n".join([*lines, *(f'  click {node} href "#{node}"' for node in nodes)])
