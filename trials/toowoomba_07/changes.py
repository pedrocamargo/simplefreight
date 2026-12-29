# ruff: noqa: E501 - the lines of the model's own files
"""The four truck and road changes for the Toowoomba model on SimpleTour 0.7

python changes.py MODEL                 # the folder with project/, deploy/ and notebooks/

1. Trucks from outside are of two types, `external_rigid` and `external_articulated`, in place of `heavy`, by the mix
   counted at each station. The tables are those of ../toowoomba/truck_types.py.
2. Articulated trucks from outside go to zones by their jobs in manufacturing, transport and wholesale.
3. Rigid trucks make three times the manual's trips in the zones with at most 100 people and 100 jobs per km2. The factor
   is a column of the zones layer, which commercial.yml names.
4. Trunk and primary roads of 90 km/h and more get the delay of motorways, at the same free-flow time.

Each class of truck inside the study area is scaled to the counts of the 34 sites that set no input (check.py scale).
"""

import sys
from pathlib import Path

import pandas as pd

TESTED = Path(__file__).parents[1] / "toowoomba/runs/gravity_rural"
RATE = "rigid_truck_factor"


def replace(path: Path, *pairs: tuple[str, str]) -> None:
    raw = path.read_bytes().decode("utf-8")
    end = "\r\n" if "\r\n" in raw else "\n"
    text = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError(f"{path}: expected {old!r} once, found it {text.count(old)} times")
        text = text.replace(old, new)
    path.write_bytes(text.replace("\n", end).encode("utf-8"))


def apply(model: Path) -> None:
    settings, run, inputs = (model / "project" / name for name in ("demand_model", "run", "inputs"))
    for name in ("external_stations.csv", "external_through.csv"):
        (inputs / name).write_bytes((TESTED / "inputs" / name).read_bytes())
    heavy = "{households: 0.137, emp_retail: 0.318, emp_industrial: 0.405, emp_service: 0.077, emp_office: 0.077, emp_other: 0.077}"
    replace(
        settings / "external.yml",
        ("one for one. Heavy: the truck", "one for one. Rigid trucks: the truck"),
        ("table 4.1\n", "table 4.1. Articulated trucks: goods jobs\n"),
        (
            f"  heavy: {heavy}",
            f"  external_rigid: {heavy}\n  external_articulated: {{jobs_manufacturing_transport_wholesale: 1.0}}",
        ),
    )
    replace(
        settings / "assignment.yml",
        (
            "    secondary: {capacity: 0.5,",
            "    highway: {of: [trunk, primary], min_speed: 90, capacity: 1.0, speed: 0.85, tau: 1.6} # few signals: delay of motorways\n"
            "    secondary: {capacity: 0.5,",
        ),
        ("    heavy: {pce: 2.03, toll_field: toll_heavy, value_of_time: 66.62}\n", ""),
        (
            "value_of_time: 96.70}\n",
            "value_of_time: 96.70}\n"
            "    external_rigid: {pce: 1.40, toll_field: toll_heavy, value_of_time: 50.35}\n"
            "    external_articulated: {pce: 3.21, toll_field: toll_heavy, value_of_time: 96.70}\n",
        ),
    )
    replace(
        settings / "commercial.yml",
        (
            "# On every trip rate, calibrated in notebooks/07b_road_supply.ipynb: as many heavy vehicles at the count sites as\n"
            "# counted\nscale: 0.94\n",
            "# On every trip rate, by class: as many rigid (mcv) and articulated trucks (hcv) at the count sites as counted\n"
            "scale: {lcv: 0.94, mcv: 1.109, hcv: 0.195}\n\n"
            "# Zone columns that multiply the trips of a class: three times the rigid trucks where few people live or work\n"
            f"zone_factors: {{mcv: {RATE}}}\n",
        ),
    )
    replace(
        run / "vehicles.py",
        (
            "        self.ends = pd.DataFrame(ends, model.zone_ids, self.rates.columns)\n",
            "        self.ends = pd.DataFrame(ends, model.zone_ids, self.rates.columns)\n"
            '        for name, column in parameters.get("zone_factors", {}).items():\n'
            "            self.ends[name] *= landuse[column]\n",
        ),
        (
            "    Daily trips of each zone from its jobs and households, the share of each period, and AequilibraE's doubly\n"
            "    constrained synthetic gravity model on the times between zones.\n",
            "    Daily trips of each zone from its jobs and households, times its `zone_factors`, the share of each period, and\n"
            "    AequilibraE's doubly constrained synthetic gravity model on the times between zones.\n",
        ),
    )
    replace(
        run / "config.py",
        (
            'check_keys(entry or {}, at, (), ("capacity", "speed", *road["vdf_parameters"]))',
            'check_keys(entry or {}, at, (), ("of", "min_speed", "capacity", "speed", *road["vdf_parameters"]))',
        ),
    )
    replace(
        run / "road.py",
        (
            '        fields = [settings["time_field"],',
            '        if any("of" in (entry or {}) for entry in (settings.get("link_types") or {}).values()):\n'
            '            vdf_fields.append("speed")\n'
            '        fields = [settings["time_field"],',
        ),
        (
            '    result gets columns of its own, so that a field also read for something else keeps its values.\n    """\n'
            '    entries = {link_type: entry or {} for link_type, entry in road["link_types"].items()}\n',
            "    result gets columns of its own, so that a field also read for something else keeps its values.\n\n"
            '    An entry with `of` takes the links of those types whose posted `speed` is at least its `min_speed`.\n    """\n'
            '    entries = {link_type: entry or {} for link_type, entry in road["link_types"].items()}\n'
            "    links = links.copy()\n"
            "    for link_type, entry in entries.items():\n"
            '        if "of" in entry:\n'
            '            speed = links[link_columns(links, "speed")]\n'
            '            fast = speed.where(speed > 0).min(axis=1) >= entry["min_speed"]\n'
            '            links["link_type"] = links["link_type"].mask(fast & links["link_type"].isin(entry["of"]), link_type)\n',
        ),
    )
    report_code(model)
    zone_factor(model)


def report_code(model: Path) -> None:
    """The tables take runs with either set of truck classes"""
    replace(
        model / "notebooks/counts.py",
        (
            '"all": ["car", "lcv", "mcv", "hcv", "light", "heavy"]',
            '"all": ["car", "lcv", "mcv", "hcv", "light", "heavy", "external_rigid", "external_articulated"]',
        ),
        (
            '"heavy": ["mcv", "hcv", "heavy"]',
            '"heavy": ["mcv", "hcv", "heavy", "external_rigid", "external_articulated"]',
        ),
    )
    replace(
        model / "deploy/passing.py",
        (
            'COMMERCIAL, EXTERNAL = ["lcv", "mcv", "hcv"], ["light", "heavy"]\nCLASSES = ["car", *COMMERCIAL, *EXTERNAL]\n',
            'COMMERCIAL = ["lcv", "mcv", "hcv"]\n'
            'EXTERNAL = {"light": 0, "heavy": 1, "external_rigid": 1, "external_articulated": 1}  # light or heavy counts\n',
        ),
        (
            'road, vehicle_classes = assignment["road"], assignment["vehicles"]["classes"]\n',
            'road, vehicle_classes = assignment["road"], assignment["vehicles"]["classes"]\n'
            '    classes = ["car", *vehicle_classes]\n',
        ),
        ("kind = EXTERNAL.index(name)", "kind = EXTERNAL[name]"),
        ("np.zeros(len(at_sites)) for name in CLASSES}", "np.zeros(len(at_sites)) for name in classes}"),
        ("        for name in CLASSES:\n            key =", "        for name in classes:\n            key ="),
        (
            "        for name in CLASSES:\n            for direction",
            "        for name in classes:\n            for direction",
        ),
    )
    replace(
        model / "deploy/reports/word/facts.py",
        ('"light", "heavy", "lcv"', '"light", "external_rigid", "external_articulated", "lcv"'),
    )
    replace(
        model / "deploy/reports/word/model_report.py",
        (
            '             "heavy": "External, heavy"}',
            '             "external_rigid": "External, rigid trucks", "external_articulated": "External, articulated trucks"}',
        ),
        ('if key in ("light", "heavy") else "Trip rates', 'if name.startswith("External") else "Trip rates'),
        (
            "US Quick Response Freight Manual, scaled by \"\n        f\"{commercial['scale']:.2f} to match counted heavy traffic. A gravity",
            'US Quick Response Freight Manual. Those of rigid "\n'
            "        f\"trucks are scaled by {commercial['scale']['mcv']:.2f} and those of articulated trucks by {commercial['scale']['hcv']:.2f} to match the counts of each, and rigid \"\n"
            '        "trucks make three times the trips in zones with at most 100 people and 100 jobs per km². A gravity"\n'
            '        f"',
        ),
        (
            "{pct(through.heavy / m.heavy)} of heavy vehicle trips pass straight through, with shares taken from US models of through traffic.",
            '{pct(through[TRUCKS].sum() / m[TRUCKS].sum())} of truck trips pass straight through, with shares taken from US models of through traffic. "\n'
            '        "Trucks are rigid or articulated by the mix counted at each road, and articulated trucks go to zones by their jobs in manufacturing, "\n'
            '        "transport and wholesale.',
        ),
        ("(km.light + km.heavy) / 1e6", "(km.light + km[TRUCKS].sum()) / 1e6"),
        ('"Total heavy traffic at the count sites"', '"Total rigid and total articulated trucks at the count sites"'),
        ('ROADS = ["motorway",', 'TRUCKS = ["external_rigid", "external_articulated"]\nROADS = ["motorway",'),
        (
            "are halved on roads with intersections. Lane numbers",
            "are halved on roads with intersections. Trunk and primary roads of 90 km/h or more, which have few, keep the full "
            'capacity and the delay of motorways. "\n        "Lane numbers',
        ),
        (
            "car ownership, commercial and external vehicles, assignment methods and the travel time",
            "car ownership, light vehicles from outside, assignment methods and the travel time",
        ),
        ("with the same road and bus networks and assignment settings.", "with the same road and bus networks."),
        (
            "It changes how residents choose destinations, stops and hours:",
            "It changes how residents choose destinations, stops and hours, the trucks and the delay on fast highways:",
        ),
        (
            '        "**Mode shares** of walking on escort',
            '        "**Trucks:** those from outside are rigid or articulated, by the mix counted at each road. Articulated trucks go to zones by their jobs in "\n'
            '        "manufacturing, transport and wholesale. Each type is scaled to its own counts, and rigid trucks make three times the trips in sparse zones.",\n'
            '        "**Fast highways:** trunk and primary roads of 90 km/h or more no longer have the delay of city streets with signals.",\n'
            '        "**Mode shares** of walking on escort',
        ),
    )


def zone_factor(model: Path) -> None:
    sys.path.insert(0, str(model / "notebooks"))
    import landuse_db

    factor = pd.read_csv(TESTED / "inputs/rigid_factor.csv").rename(columns={"factor": RATE})
    text = "Factor on the rigid truck trips of the zone: 3 with at most 100 people and 100 jobs per km2, else 1"
    landuse_db.write(model / "project", factor, {RATE: text})


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
