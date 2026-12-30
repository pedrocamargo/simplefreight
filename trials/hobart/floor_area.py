"""Floor area by zone from Tasmania's building outlines (theLIST, CC BY 3.0 AU) in Hobart's commercial vehicles

    python floor_area.py VARIANT ...     # simulate, on the times of the runs of both years
    python floor_area.py compare         # the errors at the truck counts, against the present settings

`outlines.py` puts the totals by zone in the zones layer of both runs. Each variant is calibrated to the present targets
on 2021, and 2025 then has the same settings. Every industry keeps the deliveries and visits that it has now, all zones
together: only where they are changes. It changes nothing in the model.
"""

import copy
import logging
import sys

import numpy as np
import pandas as pd
import truck_variants as tv  # it sets the paths of the next ones

import freight_inputs  # isort: skip
import landuse_db  # isort: skip
import yaml
from outlines import RUNS

import zoning  # isort: skip
from run.freight import make_firms  # isort: skip

from simplefreight.synthesis import synthesise_variable

WORK = tv.HERE / "work"
GROUPS = {  # the industries that share the floor area of a type of building
    "industrial": ["manufacturing", "wholesale", "transport", "construction", "utilities", "mining"],
    "commercial": ["retail", "food", "personal", "office", "support"],
    "education": ["education"],
    "health": ["health"],
    "government": ["government"],
}
LAND = {"Industrial": "industrial", "Commercial": "commercial", "Education": "education", "Hospital/Medical": "health"}
MAIN = ["visited", "visited_fleets", "placed"]
VARIANTS = {  # what the area does, its power for deliveries and visits, its source, the groups that have it, the seed
    "now": ("", 0.5, "outline", list(GROUPS), 1),
    "now_seed2": ("", 0.5, "outline", list(GROUPS), 2),
    "now_seed3": ("", 0.5, "outline", list(GROUPS), 3),
    "visited": ("visits", 0.5, "outline", list(GROUPS), 1),
    "visited_fleets": ("visits fleets", 0.5, "outline", list(GROUPS), 1),
    "placed": ("jobs", 0.5, "outline", list(GROUPS), 1),
    "visited_power1": ("visits", 1.0, "outline", list(GROUPS), 1),
    "visited_floors": ("visits", 0.5, "floor_area", list(GROUPS), 1),
    "visited_industrial": ("visits", 0.5, "outline", ["industrial"], 1),
    "placed_floors": ("jobs", 0.5, "floor_area", list(GROUPS), 1),
    "placed_visited": ("jobs visits", 0.5, "outline", list(GROUPS), 1),
    # as if the jobs of the city were known, and not those of its areas
    "city_area": ("city", 0.5, "outline", list(GROUPS), 1),
    "city_floors": ("city", 0.5, "floor_area", list(GROUPS), 1),
    "city_households": ("city", 0.5, "households", list(GROUPS), 1),
}


def zone_area(source: str, year: int) -> pd.DataFrame:
    """The totals by zone and type of building, from the zones layer"""
    zones = landuse_db.read(RUNS[year]).set_index("zone_id")
    return pd.DataFrame({group: zones[f"{source}_{group}"] for group in GROUPS})


def placed_jobs(area: pd.DataFrame, year: int) -> pd.DataFrame:
    """The land use of a year, with the jobs of each area among its zones by buildings and not by land"""
    land_by_category = zoning.land_by_category

    def by_buildings(mesh_blocks: pd.DataFrame, households: pd.Series) -> pd.DataFrame:
        land = land_by_category(mesh_blocks, households)
        sa2 = mesh_blocks.groupby("SA1_CODE_2021").SA2_CODE_2021.first().reindex(land.index)
        for category, group in LAND.items():
            of = pd.Series(area[group].to_numpy(), land.index)  # the zones are the SA1s in the order of their codes
            land[category] = of.where(of.groupby(sa2).transform("sum") > 0, land[category])
        return land

    zoning.land_by_category = by_buildings
    jobs = freight_inputs.jobs_by_industry()
    zoning.land_by_category = land_by_category
    landuse = landuse_db.read(RUNS[year]).set_index("zone_id")
    for name in jobs:
        landuse[name] = jobs[name].to_numpy() * landuse[name].sum() / jobs[name].sum()
    return landuse


def city_jobs(area: pd.DataFrame | None, year: int) -> pd.DataFrame:
    """The land use of a year, with the jobs of the city among all zones by buildings, or by households without them"""
    landuse = landuse_db.read(RUNS[year]).set_index("zone_id")
    for group, industries in GROUPS.items():
        weight = landuse.households if area is None else area[group].reindex(landuse.index)
        for name in industries:
            landuse[f"jobs_{name}"] = weight / weight.sum() * landuse[f"jobs_{name}"].sum()
    return landuse


def with_area(firms: pd.DataFrame, area: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """The firms with their `floor_area`, in the jobs that have as much of it on average in their group"""
    group = firms.industry.astype(str).map({name: g for g in groups for name in GROUPS[g]})
    has, firms = group.notna(), firms.assign(floor_area=firms.jobs.astype(float))
    some = firms[has].drop(columns="floor_area").assign(industry=group[has])
    per_job = area[groups].sum() / some.groupby("industry").jobs.sum()
    totals = area[groups].where(area[groups] > 0)  # zones without such a building: the mean of the group for each job
    made = synthesise_variable(some, "floor_area", per_job=per_job, totals=totals)
    firms.loc[has, "floor_area"] = (made.floor_area / group[has].map(per_job)).to_numpy()
    return firms


def use(settings: dict, firms: pd.DataFrame, what: str, power: float) -> None:
    """The settings with the area in place of the jobs"""
    industry = firms.industry.astype(str)

    def swap(section: dict, rates: str, new: float) -> None:
        old = section.pop("jobs_power")
        section["jobs_power"], section["powers"] = 0, {"floor_area": new}
        of = pd.DataFrame({"old": firms.jobs**old, "new": firms.floor_area**new}).groupby(industry).sum()
        section[rates] = {
            k: float(v * of.old[k] / of.new[k]) if k in of.index else v for k, v in section[rates].items()
        }

    if "visits" in what:
        for segment in settings["segments"].values():
            for part in ("receives", "customers"):
                if part in segment:
                    swap(segment[part], "firms", power)
    if "fleets" in what:
        for section in settings["classes"].values():
            swap(section, "vehicles", section["jobs_power"])


def simulate(name: str) -> None:
    what, power, source, groups, seed = VARIANTS[name]
    first = None
    for year, run in RUNS.items():
        area = None if source == "households" else zone_area(source, year)
        if "jobs" in what:
            landuse = placed_jobs(area, year)
        elif "city" in what:
            landuse = city_jobs(area, year)
        else:
            landuse = landuse_db.read(run).set_index("zone_id")
        firms = make_firms(landuse, tv.cf.SETTINGS.with_name("firms.yml"))
        if "visits" in what:
            firms = with_area(firms, area, groups)
        settings = yaml.safe_load(tv.cf.SETTINGS.read_text(encoding="utf-8")) | {"seed": seed}
        use(settings, firms if first is None else first[0], what, power)
        if first is None:
            model = tv.simulate(run, settings, firms)
            worst = tv.calibrate(model)
            first = firms, {n: copy.deepcopy(getattr(model.settings, n)) for n in ("classes", "segments")}
        else:
            for part, sections in first[1].items():
                for key, section in sections.items():
                    settings[part][key] = plain(section)
            model, worst = tv.simulate(run, settings, firms), np.nan
        at = tv.at_sites(run, model.trips, year)
        at.to_csv(WORK / f"outlines/sites_{name}_{year}.csv", index=False)
        some = at[at.observed_heavy.notna()]
        error = np.sqrt(np.mean((some.heavy - some.observed_heavy) ** 2)) / some.observed_heavy.mean()
        print(f"{name} {year}: trucks' RMSE {100 * error:.1f}%, worst target {worst:.1f}% off", flush=True)


def plain(values):
    """As the YAML file has them"""
    if isinstance(values, dict):
        return {key: plain(value) for key, value in values.items()}
    if isinstance(values, (list, tuple)):
        return [plain(value) for value in values]
    return values.item() if isinstance(values, np.generic) else values


def compare() -> None:
    rng = np.random.default_rng(0)
    for year in RUNS:
        base = pd.read_csv(WORK / f"outlines/sites_now_{year}.csv").set_index("site")
        for column, counted in (("heavy", "observed_heavy"), ("all", "observed")):
            of = base[base[counted].notna()]
            draws = rng.integers(len(of), size=(4000, len(of)))
            rows = {}
            for name in VARIANTS:
                path = WORK / f"outlines/sites_{name}_{year}.csv"
                if not path.exists():
                    continue
                at = pd.read_csv(path).set_index("site").loc[of.index]
                was, now = ((x[column] - of[counted]).to_numpy() ** 2 for x in (of, at))
                many = np.sqrt(now[draws].sum(axis=1) / was[draws].sum(axis=1))
                rows[name] = {
                    "RMSE %": 100 * np.sqrt(now.mean()) / of[counted].mean(),
                    "R2": np.corrcoef(at[column], of[counted])[0, 1] ** 2,
                    "model / counted": at[column].sum() / of[counted].sum(),
                    "ratio": np.sqrt(now.sum() / was.sum()),
                    "5%": np.quantile(many, 0.05),
                    "95%": np.quantile(many, 0.95),
                }
            print(f"\n{year}, {column}, {len(of)} sites\n{pd.DataFrame(rows).T.round(3).to_string()}")


if __name__ == "__main__":
    logging.disable(logging.WARNING)
    if sys.argv[1:] == ["compare"]:
        compare()
    for name in sys.argv[1:]:
        if name in VARIANTS:
            simulate(name)
