"""The Python of the Explore page, which runs in the browser under Pyodide: explore.js calls these functions.

It reads the model with the package's own `_settings.py`, and returns plain data for the page to draw. Numbers of
vehicles, deliveries and parcels are those expected: a run draws whole ones around them.
"""

import importlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pandas.compat
import yaml

from simplefreight._settings import (
    MAX_HOURS,
    Inputs,
    Settings,
    gig_classes,
    most_stops,
    powers,
    read_settings,
    read_table,
    works_for,
)

CHAINS = {  # in the diagram's order
    "services": "Services chain",
    "goods": "Goods chain",
    "parcels": "Parcels chain",
    "on_demand": "On-demand chain",
    "gig": "Gig chain",
}
RATES = {
    "services": "goes_out",
    "goods": "receives",
    "parcels": "parcels",
    "gig": "works_for",
    "on_demand": "orders",
}
WHO = {"services": "customers", "goods": "receives", "parcels": "parcels", "on_demand": "orders"}  # who it goes to
CHOICE = {  # whose coefficient of time a segment has
    "services": "customers",
    "goods": "suppliers",
    "gig": "workers",
    "on_demand": "pickups",
}
UNITS = {
    "services": "vehicles go out",
    "goods": "deliveries",
    "parcels": "parcels",
    "gig": "workers",
    "on_demand": "orders",
}
SIZES = ["under 1 job", "1–4 jobs", "5–9 jobs", "10–19 jobs", "20–49 jobs", "50–99 jobs", "100+ jobs"]
EDGES = [1, 5, 10, 20, 50, 100]  # where each of SIZES but the first starts
LATE = 12  # hours after which most vehicles should have finished
TARGETS = "targets.csv"  # beside the settings, as in the example


def find_pyarrow() -> None:
    """Let pandas find the pyarrow that the page installed after it, and see which version it is"""
    found = importlib.reload(pandas.compat.pyarrow)
    for name, value in vars(found).items():
        if name == "HAS_PYARROW" or name.startswith("pa_version"):
            setattr(pandas.compat, name, value)


def model_files(settings_path: str) -> str:
    """The files that the settings name, as a JSON list of paths; none for settings that can't be read yet"""
    folder = Path(settings_path).parent
    try:
        file = yaml.safe_load(Path(settings_path).read_text(encoding="utf-8"))
        zones = file["zones"]
        names = [zones["database"] if isinstance(zones, dict) else zones]
        names += [file.get(key) for key in ("firms", "households", "persons")]
        return json.dumps([_absolute(folder / name) for name in names if name])
    except (yaml.YAMLError, KeyError, TypeError, AttributeError):
        return "[]"  # open_model says what is wrong


def open_model(settings_path: str) -> str:
    """The pages of a model as JSON, or its first mistake as `error`"""
    path = Path(settings_path)
    try:
        settings, inputs = read_settings(path)
        targets = _targets(path.parent / TARGETS)
        fleets = {name: _fleet(name, settings, inputs) for name in settings.classes}
        made = {name: _made(name, settings, inputs, fleets) for name in settings.segments}
        carried = {
            name: _by_carrier(name, settings, inputs, fleets)
            for name, section in settings.segments.items()
            if "carriers" in section
        }
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as error:
        return json.dumps({"error": f"{path.name}: {error}".replace("/model/", "")})
    classes = {name: f"c{i}" for i, name in enumerate(settings.classes)}
    segments = {name: f"s{i}" for i, name in enumerate(settings.segments)}
    ids = classes | segments  # no name is both
    groups = {"Inputs": ["settings", "firms", "households", "persons", "zones", "restrictions", "skims"]}
    if inputs.persons is None:
        groups["Inputs"].remove("persons")
    groups["Vehicle classes"] = list(classes.values())
    for chain in CHAINS:
        if nodes := [segments[name] for name, section in settings.segments.items() if section["chain"] == chain]:
            groups[f"Segments of {chain.replace('_', ' ')}"] = nodes
    tables = {
        "settings": _settings_tables(settings),
        "firms": _firm_tables(inputs),
        "households": _household_tables(inputs),
        "persons": _person_tables(settings, inputs),
        "restrictions": _restriction_tables(settings, inputs),
        **{classes[name]: _class_tables(name, settings, inputs, fleets[name], targets) for name in classes},
        **{
            segments[name]: _segment_tables(name, settings, inputs, fleets, made[name], carried.get(name), targets)
            for name in segments
        },
    }
    titles = {"settings": "Settings", "firms": "Firms", "households": "Households", "zones": "Zones"}
    titles["persons"] = "Persons"
    titles |= {"restrictions": "Restrictions", "skims": "Skims", "outputs": "Outputs"}
    result = {
        "diagram": _diagram(settings, inputs, fleets, made, ids),
        "groups": groups | {"Outputs": ["outputs"]},
        "titles": titles | {node: name for name, node in ids.items()},
        "tables": tables,
        "columns": _columns(settings, inputs, ids),
        "classes": {classes[name]: _class(name, settings, inputs, fleets[name]) for name in classes},
        "segments": {
            segments[name]: _segment(name, settings, inputs, fleets, made[name], carried.get(name)) for name in made
        },
        "warnings": _warnings(settings, inputs, fleets, made, ids),
    }
    return json.dumps(result, allow_nan=False)


def _absolute(path: Path) -> str:
    return path.resolve().as_posix()


def _targets(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    table = read_table(path, TARGETS)
    return table if {"measure", "group", "target"} <= set(table) else None


# What a day is expected to have ---------------------------------------------------------------------------------------


def _gig_for(name: str, settings: Settings) -> list[str]:
    """The gig segments that work for a segment"""
    return [of for of, part in settings.segments.items() if part["chain"] == "gig" and name in works_for(part)]


def _shares(section: dict) -> dict[str, float]:
    """The share of the workers of a gig segment who have each vehicle class"""
    classes = gig_classes(section)
    total = sum(of["share"] for of in classes.values())
    return {name: of["share"] / total for name, of in classes.items()}


def _may_work(name: str, section: dict, inputs: Inputs) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Those who may work in a gig segment, in any of its classes: their ids, and the row and zone of their household"""
    found = list(inputs.candidates(name, section).values())
    ids, first = np.unique(np.concatenate([of.ids for of in found]), return_index=True)
    household = np.concatenate([of.household for of in found])[first]
    return ids, household, found[0].households.zone[household]


def _fleet(name: str, settings: Settings, inputs: Inputs) -> np.ndarray:
    """float64 per firm, the vehicles of a class that it has"""
    firms, section = inputs.firms, settings.classes[name]
    if "vehicles" not in section:
        return np.zeros(len(firms))
    expected = firms.weights(section, "vehicles", f"classes.{name}")
    known = firms.known(name)
    return expected if known is None else np.where(np.isnan(known), expected, known)


def _supplies(name: str, settings: Settings, inputs: Inputs, fleets: dict) -> np.ndarray:
    """float64 per firm, its weight as a supplier of a segment of goods, with all its vehicles and at no distance"""
    section = settings.segments[name]
    vehicles = np.sum([fleets[of] for of in section["vehicles"]], axis=0)
    weights = inputs.firms.weights(section["suppliers"], "firms", f"segments.{name}.suppliers")
    power = section["suppliers"]["vehicles_power"]
    return weights * np.where(vehicles > 0, np.maximum(vehicles, 1e-9) ** power, 0.0)


def _made(name: str, settings: Settings, inputs: Inputs, fleets: dict) -> np.ndarray:
    """float64, a day of a segment: by firm, its vehicles that go out; by zone, the deliveries, parcels or orders
    it gets, or the parcels and orders that gig workers may bring"""
    section = settings.segments[name]
    if section["chain"] == "services":
        rates = inputs.firms.levels(section["goes_out"], f"segments.{name}")
        return rates[inputs.firms.industry] * fleets[section["class"]]
    if section["chain"] == "gig":
        return np.sum(list(_demands(name, settings, inputs, fleets).values()), axis=0)
    gets, part = np.zeros(len(inputs.zones)), WHO[section["chain"]]
    for rows, weight in inputs.sources(section[part], f"segments.{name}.{part}"):
        gets += np.bincount(rows.zone, weight, len(gets))
    return gets


def _demands(name: str, settings: Settings, inputs: Inputs, fleets: dict) -> dict[str, np.ndarray]:
    """By segment that a gig segment works for, the parcels or orders a day that its workers may bring, by zone"""
    section, zones, found = settings.segments[name], inputs.zones, {}
    for of in works_for(section):
        if settings.segments[of]["chain"] == "parcels":
            carried = _by_carrier(name, settings, inputs, fleets)
            found[of] = np.sum([by_zone for by_zone, _ in carried.values()], axis=0)
            continue
        found[of] = _made(of, settings, inputs, fleets)
        if "zones" in section:
            among = zones.among(section["zones"], f"segments.{name}.zones")
            found[of] = np.where(np.isin(np.arange(len(zones)), among), found[of], 0)
    return found


def _by_carrier(
    name: str, settings: Settings, inputs: Inputs, fleets: dict
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """By carrier, the parcels a day that the vans or gig workers of a segment may bring, by zone and by zone of the
    depot"""
    section, zones = settings.segments[name], inputs.zones
    employer = name
    if section["chain"] == "gig":
        employer = next(of for of in works_for(section) if settings.segments[of]["chain"] == "parcels")
    gets, shares = _made(employer, settings, inputs, fleets), settings.segments[employer]["carriers"]
    found = {}
    for column in section["carriers"]:
        mine = gets * shares[column] / sum(shares.values())
        depots = zones.depots(column, mine)
        for key, at in (("zones", np.arange(len(zones))), ("depots", depots)):
            if key in section:
                mine = np.where(np.isin(at, zones.among(section[key], f"segments.{name}.{key}")), mine, 0)
        some = mine > 0
        found[column] = mine, np.bincount(depots[some], mine[some], len(zones))
    return found


# Tables ---------------------------------------------------------------------------------------------------------------


def _row(name: str, *values: float | str | None) -> dict:
    return {"name": name, "values": [None if isinstance(v, float) and not math.isfinite(v) else v for v in values]}


def _table(title: str, columns: list[str], rows: list[dict], note: str = "") -> dict:
    return {"title": title, "columns": columns, "rows": rows, "note": note}


def _share(part: float, whole: float) -> str | None:
    return f"{part / whole:.0%}" if whole else None


def _bands(jobs: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """The size bands that have firms, and which firms are in each"""
    band = np.searchsorted(EDGES, jobs, side="right")
    return [(label, band == i) for i, label in enumerate(SIZES) if (band == i).any()]


def _settings_tables(settings: Settings) -> list[dict]:
    general = ("seed", "replications", "threads", "intrazonal_ratio")
    segments = settings.segments.items()
    return [
        _table(
            "Segments",
            ["chain", "class"],
            [_row(name, part["chain"], ", ".join(settings.classes_of(name)) or None) for name, part in segments],
        ),
        _table("Periods", ["from", "to"], [_row(p.name, f"{p.start}:00", f"{p.end}:00") for p in settings.periods]),
        _table("General", ["value"], [_row(name, getattr(settings, name)) for name in general]),
    ]


def _firm_tables(inputs: Inputs) -> list[dict]:
    firms = inputs.firms
    industries = [(name, firms.industry == i) for i, name in enumerate(firms.industries)]
    everyone = ("all", np.ones(len(firms), bool))
    tables = []
    for title, groups in (("By industry", industries), ("By size", _bands(firms.jobs))):
        rows = []
        for name, mine in [*groups, everyone]:
            count, jobs = int(mine.sum()), float(firms.jobs[mine].sum())
            rows.append(_row(name, count, jobs, jobs / count if count else None))
        tables.append(_table(title, ["firms", "jobs", "jobs per firm"], rows))
    return tables


def _household_tables(inputs: Inputs) -> list[dict]:
    if inputs.households is None:
        return []
    count, zones = len(inputs.households), len(np.unique(inputs.households.zone))
    rows = [_row("households", count), _row("zones with households", zones)]
    return [_table("Households", ["value"], rows)]


def _person_tables(settings: Settings, inputs: Inputs) -> list[dict]:
    if inputs.persons is None:
        return []
    rows = [_row("persons", len(inputs.persons.ids))]
    for name, section in settings.segments.items():
        if section["chain"] == "gig":
            rows.append(_row(f"may work in {name}", len(_may_work(name, section, inputs)[0])))
    return [_table("Persons", ["value"], rows)]


def _restriction_tables(settings: Settings, inputs: Inputs) -> list[dict]:
    """The bans and charges, how many zones each class can't stop in, and the range of electric vehicles"""
    rules, periods = inputs.rules, [period.name for period in settings.periods]

    def rows(sections: dict, *more: str) -> list[dict]:
        found = []
        for name, section in sections.items():
            area = section["zones"]
            zones = inputs.zones.table[area].sum() if isinstance(area, str) else len(area)
            fuel, when = section.get("fuel", "all"), ", ".join(section.get("periods", ["the whole day"]))
            values = (float(section[key]) for key in more)
            found.append(_row(name, int(zones), ", ".join(section["vehicles"]), fuel, when, *values))
        return found

    tables, columns = [], ["zones", "vehicles", "fuel", "when"]
    if settings.bans:
        note = "Zones where these vehicles may not stop or be based."
        tables.append(_table("Bans", columns, rows(settings.bans), note))
        by_class = [
            _row(f"{name}, {fuel}", *map(int, rules.banned[c, f].sum(axis=1)))
            for c, name in enumerate(settings.classes)
            for f, fuel in enumerate(("combustion", "electric"))
            if rules.banned[c, f].any()
        ]
        tables.append(_table("Zones closed to each class, by period", periods, by_class))
    if settings.charges:
        tables.append(_table("Daily charges", [*columns, "price"], rows(settings.charges, "price")))
    if far := [_row(name, float(part["range"])) for name, part in settings.classes.items() if "range" in part]:
        tables.append(_table("Range of electric vehicles", ["km a day"], far))
    return tables


def _class_tables(
    name: str, settings: Settings, inputs: Inputs, fleet: np.ndarray, targets: pd.DataFrame | None
) -> list[dict]:
    section, firms = settings.classes[name], inputs.firms
    tables, limits = [], []
    electric = section["electric"]
    if "vehicles" in section:
        total = float(fleet.sum())
        rows = []
        for i, industry in enumerate(firms.industries):
            mine = firms.industry == i
            vehicles, count = float(fleet[mine].sum()), int(mine.sum())
            level = section["vehicles"].get(industry, 0.0)
            rows.append(_row(industry, level, count, vehicles, vehicles / count, _share(vehicles, total)))
        rows.append(_row("all", None, len(firms), total, total / len(firms)))
        size = " × ".join(f"{of} to its power" for of in powers(section))
        note = f"Expected numbers: level × {size}, or the known number of a firm."
        columns = ["level", "firms", "vehicles", "per firm", "share"]
        tables.append(_table("Vehicles by industry of the firm", columns, rows, note))
        rows = []
        for band, mine in _bands(firms.jobs):
            vehicles, count = float(fleet[mine].sum()), int(mine.sum())
            rows.append(_row(band, count, vehicles, vehicles / count, _share(vehicles, total)))
        tables.append(_table("Vehicles by size of the firm", ["firms", "vehicles", "per firm", "share"], rows))
        limits += _power_rows(section)
        limits.append(_row("even", section["even"], "below 1, fewer firms have more of the vehicles"))
        known = firms.known(name)
        if known is not None:
            count = int((~np.isnan(known)).sum())
            limits.append(_row("known vehicles", count, f"firms whose number is in the column {name}"))
        if isinstance(electric, str):
            share = firms.column(electric, f"classes.{name}.electric")
        else:
            share = np.full(len(firms), electric)
        limits.append(_row("electric vehicles", float((fleet * share).sum()), "of the firms, expected"))
    text = "a column with the share" if isinstance(electric, str) else "the share of the vehicles that are electric"
    limits.append(_row("electric", electric, text))
    meanings = {
        "tours_a_day": "tours of a vehicle that goes out with deliveries, on average",
        "max_growth": "times that the fleet may grow to, when it is too small for the deliveries",
        "max_hours": "longest day of a vehicle, all its tours included, in hours",
        "range": "km that an electric vehicle goes in a day, at most",
        "speed": "km/h: its times are its distances at this speed, the same at all hours",
        "kwh_per_km": "energy that an electric vehicle uses, in kWh per km",
        "charger_kw": "power of its charger, in kW",
    }
    limits += [_row(key, section[key], text) for key, text in meanings.items() if key in section]
    tables.append(_table("Fleet, fuel and limits", ["value", ""], limits))
    rows = [_row(of, part["chain"]) for of, part in settings.segments.items() if name in settings.classes_of(of)]
    if rows:
        tables.append(_table("Segments of this class", ["chain"], rows))
    return tables + _target_tables(targets, [name])


def _target_tables(targets: pd.DataFrame | None, groups: list[str]) -> list[dict]:
    if targets is None or not (mine := targets["group"].isin(groups)).any():
        return []
    mine = targets[mine]
    period = mine["period"].fillna("") if "period" in mine else [""] * len(mine)
    rows = [
        _row(f"{measure} {p}".strip(), group, float(target))
        for measure, p, group, target in zip(mine["measure"], period, mine["group"], mine["target"], strict=True)
    ]
    columns, note = ["group", "target"], f"From {TARGETS}, beside the settings."
    if by := [
        column for column in mine if column not in ("measure", "group", "period", "target")
    ]:  # industry and sizes
        columns.insert(1, "firms")
        for row, (_, of) in zip(rows, mine[by].iterrows(), strict=True):
            cells = [str(v) if column == "industry" else f"{column} from {v:g}" for column, v in of.dropna().items()]
            row["values"].insert(1, ", ".join(cells))
    return [_table("Calibration targets", columns, rows, note)]


def _power_rows(section: dict, prefix: str = "") -> list[dict]:
    """The powers of the jobs and other columns of the firms that a section names"""
    rows = []
    for column, power in powers(section).items():
        text = f"the power of the {column} of a firm"
        if isinstance(power, dict):
            values = [f"{industry} {value:.3g}" for industry, value in power.items()]
            most = f"{min(power.values()):.3g} to {max(power.values()):.3g}"
            power, text = ", ".join(values) if len(values) < 4 else most, f"{text}, by industry"
        rows.append(_row(prefix + ("jobs_power" if column == "jobs" else f"powers.{column}"), power, text))
    return rows


def _sources_table(title: str, columns: list[str], section: dict, inputs: Inputs) -> dict:
    """A row per industry of firms and per column of households that a section `customers`, `receives` or `parcels`
    names: its weight, what that multiplies, and its part of the whole"""
    entries = []
    if "firms" in section:
        firms = inputs.firms
        size = firms.weights(section | {"firms": dict.fromkeys(firms.industries, 1.0)}, "firms", title)
        size = np.bincount(firms.industry, size, len(firms.industries))
        entries += [
            (f"firms: {name}", weight, float(size[firms.industries.index(name)]))
            for name, weight in section["firms"].items()
        ]
    if "households" in section:
        households = inputs.households
        assert households is not None  # read_settings checks it
        for name, weight in section["households"].items():
            total = len(households) if name == "constant" else households.column(name, title).sum()
            entries.append((f"households: {name}", weight, float(total)))
    whole = sum(weight * total for _, weight, total in entries)
    rows = [_row(name, weight, total, weight * total, _share(weight * total, whole)) for name, weight, total in entries]
    rows.append(_row("all", None, None, whole))
    note = (
        "In the list: for firms, their jobs and other columns to their powers, added up; for households, the column, "
    )
    note += "or how many."
    return _table(title, columns, rows, note)


def _rate_table(name: str, settings: Settings, inputs: Inputs, fleets: dict, made: np.ndarray) -> dict:
    """Which vehicles of the firms go out for a segment of services, by industry"""
    section, firms, rows = settings.segments[name], inputs.firms, []
    for industry, rate in section["goes_out"].items():
        mine = firms.industry == firms.industries.index(industry)
        rows.append(_row(industry, rate, float(fleets[section["class"]][mine].sum()), float(made[mine].sum())))
    rows.append(_row("all", None, None, float(made.sum())))
    return _table("Which vehicles go out", ["share that goes out", "vehicles", "go out"], rows)


def _supplier_table(name: str, settings: Settings, inputs: Inputs, fleets: dict) -> dict:
    """Who may supply a segment of goods, by industry"""
    section, firms, rows = settings.segments[name], inputs.firms, []
    vehicles = np.sum([fleets[of] for of in section["vehicles"]], axis=0)
    weight = _supplies(name, settings, inputs, fleets)
    for industry, value in section["suppliers"]["firms"].items():
        mine = firms.industry == firms.industries.index(industry)
        rows.append(_row(industry, value, float(vehicles[mine].sum()), _share(weight[mine].sum(), weight.sum())))
    size = "".join(f" × {column} to its power" for column in powers(section["suppliers"]))
    note = f"Expected vehicles. The share is by weight{size} × vehicles ** vehicles_power, before distances and bans."
    return _table("Suppliers", ["weight", "vehicles", "share"], rows, note)


def _coefficients(name: str, settings: Settings) -> list[dict]:
    section = settings.segments[name]
    chain, part = section["chain"], CHOICE.get(section["chain"])
    rows = [
        _row(
            f"{part}.{key}",
            section[part][key],
            _reading(key, section[part][key], "sender" if part == "pickups" else part[:-1]),
        )
        for key in ("time", "time_to_end", "charge")
        if part and key in section[part]
    ]
    if chain == "goods":
        text = "the power of the vehicles that a supplier has for a delivery"
        rows.append(_row("suppliers.vehicles_power", section["suppliers"]["vehicles_power"], text))
        rows += _power_rows(section["suppliers"], "suppliers.")
        rows.append(_row("vehicles", ", ".join(section["vehicles"]), "the classes, the one that it prefers first"))
    part = WHO.get(chain, "")
    sources = section.get(part, {})
    if "firms" in sources:
        rows += _power_rows(sources, f"{part}.")
    if "firms" in section.get("pickups", {}):
        rows += _power_rows(section["pickups"], "pickups.")
    if "weight" in sources:
        rows.append(_row(f"{part}.weight", sources["weight"], "a zone column that multiplies their weight"))
    rows += [
        _row(f"go_on.{key}", value, "of another stop" if key == "constant" else "for each hour since the start")
        for key, value in section.get("go_on", {}).items()
    ]
    if chain in ("parcels", "gig"):
        whose = "of each household's" if chain == "gig" else "at each depot"
        classes = settings.classes_of(name)
        for of in classes:
            electric = section.get("electric", settings.classes[of]["electric"])
            text = f"a column with the share {whose}" if isinstance(electric, str) else "the share that is electric"
            rows.append(_row("electric" if len(classes) == 1 else f"electric, {of}", electric, text))
    hours = {"services": "since the start, for another stop", "gig": "from leaving home to being back"}
    limits = {"stop_minutes": "of each stop, in minutes", "max_stops": "of a tour"}
    limits["max_hours"] = hours.get(chain, "of a tour, driving and stops")
    limits["stop_hours"] = "of a tour, at its stops: in long rounds each takes less"
    limits |= {
        "pickup_minutes": "to pick an order up",
        "max_minutes": "from when an order is asked for to the door",
    }
    if chain == "gig":
        limits["max_stops"] = "parcels that a worker loads, at most"
        if isinstance(by_hours := section["max_hours"], dict):
            mean = sum(length * share for length, share in by_hours.items()) / sum(by_hours.values())
            section = section | {"max_hours": f"{min(by_hours):g} to {max(by_hours):g}"}
            limits["max_hours"] += f", each worker their own: {mean:.3g} on average"
    if chain == "goods":
        most = most_stops(section, section["vehicles"][0])
        if isinstance(most, dict):
            mean = sum(stops * share for stops, share in most.items()) / sum(most.values())
            section = section | {"max_stops": f"{min(most)} to {max(most)}"}
            limits["max_stops"] = f"of a tour, each firm its own: {mean:.3g} on average"
        elif isinstance(section["max_stops"], dict):
            by_class = section["max_stops"].items()
            section = section | {"max_stops": ", ".join(f"{of}: {stops}" for of, stops in by_class)}
    rows += [_row(key, section[key], text) for key, text in limits.items() if key in section]
    return rows


def _reading(key: str, value: float, what: str) -> str:
    """What a coefficient does, in words"""
    if value >= 0:
        return "no effect" if value == 0 else "above 0: more is better"
    half = math.log(2) / -value
    if key == "charge":
        return f"a daily charge of {half:.3g} halves the odds of a {what}"
    return f"{half:.3g} minutes more halve the odds of a {what}"


def _largest(title: str, unit: str, ids: np.ndarray, values: np.ndarray, count: int = 5) -> dict:
    order = np.argsort(-values, kind="stable")[:count]
    total = values.sum()
    rows = [_row(f"zone {ids[z]}", float(values[z]), _share(values[z], total)) for z in order if values[z] > 0]
    return _table(title, [unit, "share"], rows)


def _segment_tables(
    name: str,
    settings: Settings,
    inputs: Inputs,
    fleets: dict,
    made: np.ndarray,
    carried: dict[str, tuple[np.ndarray, np.ndarray]] | None,
    targets: pd.DataFrame | None,
) -> list[dict]:
    section, zones = settings.segments[name], inputs.zones
    chain = section["chain"]
    coefficients = _table("Coefficients and limits", ["value", ""], _coefficients(name, settings))
    carriers, depots = [], []  # the tables of a segment whose parcels come from depots
    if carried is not None:
        by_depot = {column: parcels for column, (_, parcels) in carried.items()}
        total = sum(parcels.sum() for parcels in by_depot.values())
        rows = [
            _row(column, float(parcels.sum()), _share(parcels.sum(), total), int((parcels > 0).sum()))
            for column, parcels in by_depot.items()
        ]
        note = "A carrier is the zone column with the depot that serves each zone."
        carriers = [_table("Carriers", ["parcels a day", "share", "depots"], rows, note)]
        busiest = [
            (float(parcels[z]), f"{column}: zone {zones.ids[z]}")
            for column, parcels in by_depot.items()
            for z in np.flatnonzero(parcels)
        ]
        rows = [_row(label, parcels, _share(parcels, total)) for parcels, label in sorted(busiest, reverse=True)[:5]]
        depots = [_table("Depots with most parcels", ["parcels", "share"], rows)]
    if chain == "gig":
        rows = []
        for of, gets in _demands(name, settings, inputs, fleets).items():
            kind = settings.segments[of]["chain"].replace("_", " ")
            rows.append(_row(of, kind, float(gets.sum()), _share(gets.sum(), made.sum())))
        note = "What the workers may bring. Vans bring the parcels left."
        tables = [
            *_worker_tables(name, section, inputs),
            _table("What they work for", ["chain", "a day", "share"], rows, note),
            *carriers,
            coefficients,
            _largest("Zones with most deliveries", "deliveries", zones.ids, made),
            *depots,
        ]
    elif chain == "parcels":
        columns = ["parcels each", "in the list", "parcels a day", "share"]
        tables = [
            _sources_table("Parcels a day: who gets them", columns, section["parcels"], inputs),
            *carriers,
            coefficients,
            _largest("Zones with most parcels", "parcels", zones.ids, made),
            *depots,
        ]
    elif chain == "on_demand":
        columns, senders_of = ["in the list", "orders a day", "share"], section["pickups"]
        senders = np.zeros(len(zones))
        for rows, weight in inputs.sources(senders_of, f"segments.{name}.pickups"):
            senders += np.bincount(rows.zone, weight, len(zones))
        brought = [
            _row(of, ", ".join(settings.classes_of(of)), float(settings.segments[of]["workers"]["number"]))
            for of in _gig_for(name, settings)
        ]
        tables = [
            _sources_table("Orders a day: who gets them", ["orders each", *columns], section["orders"], inputs),
            _sources_table("Who sends them", ["weight", columns[0], "part of the whole", "share"], senders_of, inputs),
            _table("Gig segments that bring them", ["class", "workers"], brought),
            coefficients,
            _largest("Zones with most orders", "orders", zones.ids, made),
            _largest("Zones with most weight of senders", "weight", zones.ids, senders),
        ]
    elif chain == "goods":
        columns = ["deliveries each", "in the list", "deliveries a day", "share"]
        weight = np.bincount(inputs.firms.zone, _supplies(name, settings, inputs, fleets), len(zones))
        tables = [
            _sources_table("Deliveries a day: who gets them", columns, section["receives"], inputs),
            _supplier_table(name, settings, inputs, fleets),
            coefficients,
            _largest("Zones with most deliveries", "deliveries", zones.ids, made),
            _largest("Zones with most weight of suppliers", "weight", zones.ids, weight),
        ]
    else:
        columns = ["weight", "in the list", "part of the whole", "share"]
        tables = [
            _rate_table(name, settings, inputs, fleets, made),
            _sources_table("Customers: what their weight comes from", columns, section["customers"], inputs),
            coefficients,
        ]
        if home := section.get("driver_home"):
            texts = {"start": "share of the vehicles that start there", "end": "share that end there"}
            rows = [_row(key, home[key], text) for key, text in texts.items()]
            rows.append(_row("time", home["time"], _reading("time", home["time"], "home")))
            note = "Homes are those of the households, chosen by the free-flow minutes from the firm."
            tables.append(_table("driver_home", ["value", ""], rows, note))
        at_base = np.bincount(inputs.firms.zone, made, len(zones))
        tables.append(_largest("Zones where most vehicles go out", "vehicles", zones.ids, at_base))
        customers = inputs.customers(name, section) * inputs.zone_weight(section)
        tables.append(_largest("Zones with most weight of customers", "weight", zones.ids, customers))
    return tables + _target_tables(targets, [name, *settings.classes_of(name)])


def _conditions(where: dict) -> list[tuple[str, str]]:
    """What a `where` wants of each column, in words"""
    found = []
    for column, wanted in where.items():
        if isinstance(wanted, dict):
            text = " and ".join(f"at {'least' if key == 'min' else 'most'} {value}" for key, value in wanted.items())
        else:
            text = " or ".join(map(str, wanted if isinstance(wanted, list) else [wanted]))
        found.append((column, text))
    return found


def _worker_tables(name: str, section: dict, inputs: Inputs) -> list[dict]:
    """How many gig workers there are, who may be one, and their vehicles"""
    (ids, households, zone), workers = _may_work(name, section, inputs), section["workers"]
    rows = [
        _row("number", workers["number"], "work today"),
        _row("may work", len(ids), "meet every condition"),
        _row("their households", len(np.unique(households)), "of which each has one worker at most"),
    ]
    rows += [_row(f"where.{column}", text, "a condition") for column, text in _conditions(workers.get("where", {}))]
    for of, share in _shares(section).items():
        part = gig_classes(section)[of]
        only = ", ".join(f"{column} {text}" for column, text in _conditions(part.get("where", {})))
        rows.append(_row(f"class {of}", f"{share:.0%}", f"of the workers{f', only with {only}' if only else ''}"))
    homes = np.bincount(zone, minlength=len(inputs.zones)).astype(float)
    return [
        _table("Workers", ["value", ""], rows),
        _largest("Zones where most of those who may work live", "people", inputs.zones.ids, homes),
    ]


def _columns(settings: Settings, inputs: Inputs, ids: dict[str, str]) -> dict[str, list[dict]]:
    """The numeric columns of the zones and lists, each with its total or mean and what uses it"""
    lists = {"zones": inputs.zones.table, "firms": inputs.firms.table}
    if inputs.households is not None:
        lists["households"] = inputs.households.table
    if inputs.persons is not None:
        lists["persons"] = inputs.persons.table
    uses: dict[tuple[str, str], list] = {}

    def use(of: str, column: str, name: str, key: str) -> None:
        uses.setdefault((of, column), []).append([ids[name], key])

    def use_powers(name: str, section: dict, prefix: str) -> None:
        for column in powers(section):
            use("firms", column, name, prefix + ("jobs_power" if column == "jobs" else f"powers.{column}"))

    for name, section in settings.classes.items():
        if "vehicles" not in section:
            continue
        use_powers(name, section, "")
        if isinstance(section["electric"], str):
            use("firms", section["electric"], name, "electric")
        if name in inputs.firms.table:
            use("firms", name, name, "known vehicles")
    for key, sections in (("bans", settings.bans), ("charges", settings.charges)):
        for name, section in sections.items():
            if isinstance(section["zones"], str):
                uses.setdefault(("zones", section["zones"]), []).append(["restrictions", f"{key}.{name}"])
    for name, section in settings.segments.items():
        part = WHO.get(section["chain"], "")
        sources = section.get(part, {})
        if "firms" in sources:
            use_powers(name, sources, f"{part}.")
        use_powers(name, section.get("suppliers", {}), "suppliers.")
        for column in sources.get("households", {}):
            use("households", column, name, f"{part}.households")
        if "weight" in sources:
            use("zones", sources["weight"], name, "customers.weight")
        if senders := section.get("pickups", {}):
            use_powers(name, senders if "firms" in senders else {}, "pickups.")
            for column in senders.get("households", {}):
                use("households", column, name, "pickups.households")
        if section["chain"] in ("parcels", "gig"):
            for column in section.get("carriers", ()):
                use("zones", column, name, "carriers")
            for of in settings.classes_of(name):
                electric = section.get("electric", settings.classes[of]["electric"])
                if isinstance(electric, str):
                    use("households" if section["chain"] == "gig" else "zones", electric, name, "electric")
            for key in ("zones", "depots"):
                if isinstance(section.get(key), str):
                    use("zones", section[key], name, key)
            wheres = [("workers.where", section.get("workers", {}).get("where", {}))]
            if section["chain"] == "gig":
                wheres += [(f"class.{of}.where", part.get("where", {})) for of, part in gig_classes(section).items()]
            for key, where in wheres:
                for column in where:
                    use("persons" if column in lists.get("persons", ()) else "households", column, name, key)
    found = {}
    for of, table in lists.items():
        found[of] = []
        for column in table.select_dtypes("number").columns.difference(
            ["ogc_fid", "zone_id", "home_zone_id", "household_id", "person_id"]
        ):
            value = table[column].mean() if of in ("households", "persons") else table[column].sum()
            found[of].append(
                {"name": column, "value": None if pd.isna(value) else float(value), "uses": uses.get((of, column), [])}
            )
    return found


# Charts ---------------------------------------------------------------------------------------------------------------


def _class(name: str, settings: Settings, inputs: Inputs, fleet: np.ndarray) -> dict | None:
    """What the chart of a class reads: the three industries with most vehicles by the jobs of their firms"""
    section, firms = settings.classes[name], inputs.firms
    if "vehicles" not in section:
        return None
    totals = np.bincount(firms.industry, fleet, len(firms.industries))
    # With other columns, a firm of the average effect of these
    level = np.bincount(firms.industry, firms.weights(section | {"jobs_power": 0.0}, "vehicles", f"classes.{name}"))
    level /= np.bincount(firms.industry)
    power = section["jobs_power"]
    power = power if isinstance(power, dict) else dict.fromkeys(firms.industries, power)
    most = [int(i) for i in np.argsort(-totals) if level[i] > 0][:3]
    return {
        "industries": [(firms.industries[i], float(level[i]), power[firms.industries[i]]) for i in most],
        "largest": max(10, math.ceil(np.quantile(firms.jobs, 0.99))),
    }


def _segment(
    name: str,
    settings: Settings,
    inputs: Inputs,
    fleets: dict,
    made: np.ndarray,
    carried: dict[str, tuple[np.ndarray, np.ndarray]] | None,
) -> dict:
    """What the example vehicle of a segment reads"""
    section = settings.segments[name]
    chain, classes = section["chain"], settings.classes_of(name)
    by_hour = {}
    if chain == "on_demand":
        at_work = sum((_at_work(settings.segments[of]) for of in _gig_for(name, settings)), np.zeros(24))
        by_hour = {"orders": _by_hour(section, made).tolist(), "at_work": at_work.tolist()}
    if chain == "gig":
        demands = _demands(name, settings, inputs, fleets).items()
        orders = [
            _by_hour(settings.segments[of], gets)
            for of, gets in demands
            if settings.segments[of]["chain"] == "on_demand"
        ]
        if orders:
            by_hour = {"orders": np.sum(orders, axis=0).tolist(), "at_work": _at_work(section).tolist()}
        if isinstance(section["max_hours"], dict):
            by_hour["hours"] = sorted(section["max_hours"].items())
    if carried is not None:
        made = np.concatenate([by_depot for _, by_depot in carried.values()])
    elif chain == "goods":  # of the firm that is likely to supply most, before distances
        weight = _supplies(name, settings, inputs, fleets)
        made = made.sum() * weight / max(weight.sum(), 1e-9)
    charges = [float(inputs.rules.charge[list(settings.classes).index(of)].max()) for of in classes[:1]]
    choice = section.get(CHOICE.get(chain), {})
    keep = ("chain", "stop_minutes", "stop_hours", "max_hours", "go_on", "pickup_minutes", "max_minutes")
    most = most_stops(section, classes[0]) if "max_stops" in section else None
    if isinstance(section.get("max_hours"), dict):
        keep = tuple(key for key in keep if key != "max_hours")  # each gig worker has their own, in `hours`
    return {key: section[key] for key in keep if key in section} | {
        "class": ", ".join(classes),
        **({} if most is None or isinstance(most, dict) else {"max_stops": most}),
        "rounds": sorted(most.items()) if isinstance(most, dict) else None,  # stops a tour, share of the firms
        "start_hours": [section.get("start_hours", {}).get(hour, 0.0) for hour in range(24)],
        "choice": {key: choice[key] for key in ("time", "time_to_end", "charge") if key in choice},
        "largest": float(made.max()),  # stops of a firm or of a depot
        "daily_charge": max(charges, default=0.0),
        **by_hour,
    }


def _by_hour(section: dict, gets: np.ndarray) -> np.ndarray:
    """float64[24], the orders of a segment that are asked for in each clock hour"""
    shares = np.array([section["order_hours"].get(hour, 0.0) for hour in range(24)])
    return gets.sum() * shares / shares.sum()


def _at_work(section: dict) -> np.ndarray:
    """float64[24], the gig workers of a segment who are at work in each clock hour, on average"""
    found, hours = np.zeros(48), np.arange(48)
    most = section["max_hours"]
    lengths = most if isinstance(most, dict) else {most: 1.0}
    for first, start_share in section["start_hours"].items():
        for length, share in lengths.items():
            for start in first + (np.arange(10) + 0.5) / 10:
                there = np.minimum(start + length, hours + 1) - np.maximum(start, hours)
                found += start_share * share * np.maximum(there, 0) / 10
    found *= section["workers"]["number"] / sum(section["start_hours"].values()) / sum(lengths.values())
    return found[:24] + found[24:]


# Warnings -------------------------------------------------------------------------------------------------------------


def _warnings(settings: Settings, inputs: Inputs, fleets: dict, made: dict, ids: dict[str, str]) -> list[dict]:
    """Values that a run takes but that are likely mistakes"""
    found = []

    def warn(name: str, key: str, value: object, message: str) -> None:
        found.append({"node": ids[name], "key": key, "value": str(value), "message": message})

    used = {of for name in settings.segments for of in settings.classes_of(name)}
    for name in settings.classes:
        if name not in used:
            warn(name, "class", name, "no segment has this class")
    firms = inputs.firms
    for name, section in settings.segments.items():
        chain, customers, home = section["chain"], section.get("customers", {}), section.get("driver_home", {})
        choice = CHOICE.get(chain, "customers")
        signs = [(choice, section.get(choice, {}), key) for key in ("time", "time_to_end", "charge")]
        signs += [("go_on", section.get("go_on", {}), "hours"), ("driver_home", home, "time")]
        for part, values, key in signs:
            if values.get(key, -1) > 0:
                more = (
                    "hours at work make another stop more likely" if part == "go_on" else "more of it attracts vehicles"
                )
                warn(name, f"{part}.{key}", values[key], f"normally below 0: here {more}")

        # Columns and industries that add nothing
        part = WHO.get(chain, "")
        sources = section.get(part, {})
        for column, weight in sources.get("households", {}).items():
            if (
                column != "constant"
                and inputs.households is not None
                and inputs.households.column(column, "").sum() == 0
            ):
                warn(name, f"{part}.households.{column}", weight, "the column is 0 in every household: adds nothing")
        for industry, weight in sources.get("firms", {}).items():
            if weight and not (firms.jobs[firms.industry == firms.industries.index(industry)] > 0).any():
                warn(name, f"{part}.firms.{industry}", weight, "no firm of this industry has jobs: adds nothing")
        if "weight" in customers and inputs.zones.table[customers["weight"]].sum() == 0:
            column = customers["weight"]
            warn(name, "customers.weight", column, "the column is 0 in every zone, so there are no customers")
        if chain in ("services", "goods"):
            classes = settings.classes_of(name)
            vehicles = np.sum([fleets[of] for of in classes], axis=0)
            goods = chain == "goods"
            key = "suppliers.firms" if goods else "goes_out"
            for industry, rate in (section["suppliers"]["firms"] if goods else section["goes_out"]).items():
                if rate and not (vehicles[firms.industry == firms.industries.index(industry)] > 0).any():
                    warn(name, f"{key}.{industry}", rate, f"its firms have no {' or '.join(classes)}: adds nothing")

        total = made[name].sum()
        if total < 1:
            warn(name, RATES[chain], f"{total:.2g}", "in the whole city, less than one a day")
        alone = chain == "gig" and all(settings.segments[of]["chain"] == "parcels" for of in works_for(section))
        if alone and (number := section["workers"]["number"]) * section["max_stops"] > total:
            text = f"with max_stops each, they could bring more than the {total:,.0f} parcels that there are for them"
            warn(name, "workers.number", number, text)
        if chain == "on_demand":
            hours = {hour for hour, share in section["order_hours"].items() if share}
            at_work = sum((_at_work(settings.segments[of]) for of in _gig_for(name, settings)), np.zeros(24))
            if alone := sorted(hours & set(np.flatnonzero(at_work == 0).tolist())):
                text = f"orders at {', '.join(f'{hour}:00' for hour in alone)}, when no gig worker may be out"
                warn(name, "order_hours", alone[0], text)
            continue
        for key in ("start", "end"):
            if home.get(key, 0) > 1:
                warn(name, f"driver_home.{key}", home[key], "a share above 1")
        if chain != "services":
            most = section["max_hours"]
            most = max(most) if isinstance(most, dict) else most
            if section.get("stop_minutes", 0) > 60 * most:
                warn(name, "max_hours", most, "shorter than a single stop: no stop can be made")
            continue
        go_on = section["go_on"]
        late = go_on["constant"] + go_on.get("hours", 0.0) * LATE
        if section.get("max_hours", MAX_HOURS) > LATE and late > 0:
            message = f"after {LATE} hours, {1 / (1 + math.exp(-late)):.0%} of the vehicles still go on after a stop"
            warn(name, "go_on.constant", go_on["constant"], message)
    return found


# The diagram ----------------------------------------------------------------------------------------------------------


def _diagram(settings: Settings, inputs: Inputs, fleets: dict, made: dict, ids: dict[str, str]) -> str:
    """The lists, the vehicles of the firms, the decisions of each chain in order and what comes after them"""
    firms, households = inputs.firms, inputs.households
    clicks = {}

    def node(name: str, page: str, *lines: str, shape: str = "[]") -> str:
        text = "<br/>".join(line.replace("&", "&amp;").replace('"', "#quot;").replace("<", "&lt;") for line in lines)
        clicks[name] = page
        half = len(shape) // 2
        return f'    {name}{shape[:half]}"{text}"{shape[half:]}'

    # Edges join boxes, not their nodes, so that each box keeps its own direction. In a box from left to right, nodes
    # without an edge between them are stacked
    def box(name: str, title: str, direction: str, nodes: list[str]) -> list[str]:
        return [f'  subgraph {name}["{title}"]', f"    direction {direction}", *nodes, "  end"]

    carriers = dict.fromkeys(column for part in settings.segments.values() for column in part.get("carriers", ()))
    size = [f"{len(firms):,} in {len(firms.industries)} industries", f"{firms.jobs.sum():,.0f} jobs"]
    count = ["none"] if households is None else [f"{len(households):,}"]
    used = dict.fromkeys(
        column
        for part in settings.segments.values()
        for column in part.get(WHO.get(part["chain"], ""), {}).get("households", {})
        if column != "constant"
    )
    if used:
        count.append(f"by {', '.join(used)}")
    lists = [
        node("firms", "firms", "Firms", *size, shape="[()]"),
        node("households", "households", "Households", *count, shape="[()]"),
        *(
            [node("persons", "persons", "Persons", f"{len(inputs.persons.ids):,}", shape="[()]")]
            if inputs.persons
            else []
        ),
        node("zones", "zones", "Zones and skims", f"{len(inputs.zones):,} zones", shape="[()]"),
    ]
    if carriers:
        depots = (f"{column}: {len(np.unique(inputs.zones.table[column].dropna()))}" for column in carriers)
        lists.append(node("depots", "zones", "Parcel depots by carrier", *depots, shape="[()]"))
    limits = []
    for name, ban in settings.bans.items():
        fuel, when = (
            " combustion" if "fuel" in ban else "",
            f" in {', '.join(ban['periods'])}" if "periods" in ban else "",
        )
        limits.append(f"{name}: no{fuel} {', '.join(ban['vehicles'])}{when}")
    limits += [f"{name}: {charge['price']:g} a day" for name, charge in settings.charges.items()]
    if far := [name for name, section in settings.classes.items() if "range" in section]:
        limits.append(f"range of {', '.join(far)}")
    lists.append(node("rules", "restrictions", "Restrictions", *(limits or ["none"]), shape="[()]"))
    spacing = {"nodeSpacing": 20, "rankSpacing": 28, "padding": 8, "subGraphTitleMargin": {"bottom": 8}}
    lines = [
        f"%%{{init: {json.dumps({'flowchart': spacing})}}}%%",
        "flowchart LR",
        *box("lists", "Inputs", "LR", lists),
    ]

    vehicles = []
    for name, section in settings.classes.items():
        if "vehicles" not in section:
            continue
        electric = section["electric"]
        fuel = f"electric by {electric}" if isinstance(electric, str) else f"{electric:.0%} electric"
        vehicles.append(node(ids[name], ids[name], name, f"{fleets[name].sum():,.0f} vehicles", fuel))
    if vehicles:
        lines += [*box("fleet", "Each firm: its vehicles", "LR", vehicles), "  lists --> fleet"]

    for chain, title in CHAINS.items():
        mine = {name: part for name, part in settings.segments.items() if part["chain"] == chain}
        if not mine:
            continue
        first = ids[next(iter(mine))]
        sources = {key for part in mine.values() for key in part.get(WHO.get(chain, ""), {})}
        who = [word for word, key in (("firm", "firms"), ("household", "households")) if key in sources]
        if chain == "services":
            home = any("driver_home" in part for part in mine.values())
            steps = [
                ("Each firm:", "which vehicles go out"),
                ("Each vehicle:", "start hour", *(["and driver's home"] if home else [])),
                ("Each vehicle:", f"next {' or '.join(who)}", "that it may go to"),
                ("Each vehicle:", "another stop?"),
            ]
        elif chain == "goods":
            steps = [
                (f"Each {' and '.join(reversed(who))}:", "the deliveries it gets"),
                ("Each delivery:", "its supplier, with a", "truck that may go there"),
                ("Each supplier:", "type of truck, and tours"),
                ("Each supplier:", "the trucks that go out,", "and when"),
            ]
        elif chain == "parcels":
            steps = [
                (f"Each {' and '.join(reversed(who))}:", "its parcels"),
                ("Each parcel:", "its carrier, and", "the depot of its zone"),
                ("Each depot:", "its vans, by fuel"),
                ("Each depot:", "tours that its vans", "may make, and when"),
            ]
        elif chain == "on_demand":
            steps = [
                (f"Each {' and '.join(reversed(who))}:", "its orders, and when"),
                ("Each order:", "who sends it"),
            ]
        else:
            demands = {settings.segments[of]["chain"] for part in mine.values() for of in works_for(part)}
            steps = [
                ("Where deliveries start:", "workers, by what", "starts there"),
                ("Each worker:", "who they are, their", "vehicle and hours"),
            ]
            if "on_demand" in demands:
                steps.append(("Each order, in turn:", "the worker who is", "there first"))
            if "parcels" in demands:
                steps.append(("Each worker, in turn:", "parcels in the", "time in between"))
                steps.append(("Vans of the depot:", "the parcels left"))
        nodes = []
        for name in mine:
            kinds = settings.classes_of(name)
            if chain == "gig" and len(kinds) > 1:
                kinds = [f"{of} {share:.0%}" for of, share in _shares(mine[name]).items()]
            total = mine[name]["workers"]["number"] if chain == "gig" else made[name].sum()
            total = f"{total:,.0f} {UNITS[chain]}"
            nodes.append(node(ids[name], ids[name], name, ", ".join([*kinds, total]), shape="([])"))
        for i, step in enumerate(steps):
            shape = "{{}}" if step[-1].endswith("?") else "[]"  # a hexagon for the choice to go on
            nodes.append(node(f"{chain}{i}", first, *step, shape=shape))
        nodes += [f"    {ids[name]} --> {chain}0" for name in mine]
        nodes += [f"    {chain}{i - 1} --> {chain}{i}" for i in range(1, len(steps))]
        if chain == "services":
            nodes.append(f"    {chain}3 -->|yes| {chain}2")
        lines += box(chain, title, "LR", nodes)
        lines.append(f"  fleet --> {chain}" if chain in ("services", "goods") else f"  lists ---> {chain}")
        lines.append(f"  {chain} --> {'gig' if chain == 'on_demand' else 'outputs'}")

    outputs = ("Outputs:", "vehicles, tours, trips,", "undone stops, charging")
    lines.append(node("outputs", "outputs", *outputs))
    return "\n".join([*lines, *(f'  click {name} href "#{page}"' for name, page in clicks.items())])
