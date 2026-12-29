"""Scales rigid and articulated trucks separately to the counts, in further copies of the two runs of trial.py

python truck_types.py prepare; python truck_types.py assign gravity_types; python truck_types.py assign tours_types;
python truck_types.py factors; python trial.py run gravity_types; python trial.py run tours_types

python truck_types.py assign tours_types segment; python truck_types.py fit    # the same by FreightModel.fit_to_counts

The external trucks become two classes, by the counted share of rigid trucks at each external station.
"""

import sys
from pathlib import Path

import compare
import numpy as np
import openmatrix as omx
import pandas as pd
import trial
import yaml
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project

from simplefreight import FreightModel

RUNS = {"gravity_types": trial.GRAVITY, "tours_types": trial.TOURS}  # and the run that each is a copy of
# Count site of each external station, as the model has them; those without trucks are left out. That of the bypass
# counts the vehicles of the Toowoomba Connection Road too, and has its split by type of 2019 only
SITES = {1001: 30086, 1002: 32147, 1004: 32636, 1006: 32684, 1007: 32019, 1008: 30042, 1009: 32062, 1010: 32641}
BYPASS, BYPASS_SITE, ALSO_COUNTED = 1003, 30070, 38644


def rigid_shares() -> pd.Series:
    """Share of rigid trucks in the heavy vehicles of each external station"""
    table = compare.counts.census()
    table = table[table.TRAVEL_DIRECTION.eq("BOTH DIRECTIONS")].drop_duplicates(["SITE_ID", "TRAFFIC_YEAR"])
    table = table.set_index(["SITE_ID", "TRAFFIC_YEAR"])
    heavy, rigid = table.AADT_CLASS_0B, table.AADT_CLASS_1B
    shares = {station: rigid[site, 2021] / heavy[site, 2021] for station, site in SITES.items()}
    growth = table.AADT[BYPASS_SITE, 2021] / table.AADT[BYPASS_SITE, 2019]
    trucks = [growth * of[BYPASS_SITE, 2019] - of[ALSO_COUNTED, 2021] for of in (rigid, heavy)]
    return pd.Series(shares | {BYPASS: trucks[0] / trucks[1]}).sort_index()


def prepare() -> None:
    shares = rigid_shares()
    print(shares.round(2).to_string())
    for name, source in RUNS.items():
        copy = trial.HERE / "runs" / name
        trial.copy_inputs(source, copy)
        if (source / "freight").exists():
            trial.shutil.copytree(source / "freight", copy / "freight")
        split_external(copy, shares)


def split_external(copy: Path, shares: pd.Series) -> None:
    """Make the class `heavy` of the external trips into two, with the values of the trucks inside the study area"""
    stations = pd.read_csv(copy / "inputs/external_stations.csv")
    through = pd.read_csv(copy / "inputs/external_through.csv")
    at_station = stations.centroid_id.map(shares).fillna(0.5)  # no trucks at the others
    passing = (through.entry.map(shares).fillna(0.5) + through.exit.map(shares).fillna(0.5)) / 2
    for table, share, values, file in (
        (stations, at_station, ["entering", "leaving"], "external_stations.csv"),
        (through, passing, ["vehicles"], "external_through.csv"),
    ):
        heavy, parts = table["class"].eq("heavy"), []
        for name, part in (("external_rigid", share), ("external_articulated", 1 - share)):
            of_type = table[heavy].assign(**{"class": name})
            of_type[values] = of_type[values].mul(part[heavy], axis=0)
            parts.append(of_type)
        pd.concat([table[~heavy], *parts]).to_csv(copy / "inputs" / file, index=False)
    for file, key, new in (
        ("external.yml", "zone_size", {"external_rigid": "heavy", "external_articulated": "heavy"}),
        ("assignment.yml", "classes", {"external_rigid": "mcv", "external_articulated": "hcv"}),
    ):
        path = copy / "demand_model" / file
        settings = yaml.safe_load(path.read_text(encoding="utf-8"))
        section = settings[key] if key in settings else settings["vehicles"][key]
        section.update({name: dict(section[like]) for name, like in new.items()})
        del section["heavy"]
        path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")


def assign(name: str, by: str = "class") -> None:
    """Assign the trips of the run that `name` is a copy of, with the external trucks by type, to a gap of 1e-3

    By `segment`, those of the tours are a class of each segment.
    """
    copy, source = trial.HERE / "runs" / name, RUNS[name]
    sys.path.insert(0, str(copy))
    from run.config import read_assignment
    from run.road import RoadNetwork

    freight = tours(source) if by == "segment" else None
    shares = rigid_shares()
    settings = read_assignment(copy / "demand_model/assignment.yml")
    settings["road"]["rgap"] = 1e-3
    volumes = {}
    with Project.open(copy) as project:
        for period in compare.PERIODS:
            file = source / f"matrices/demand_{period}_{compare.last_iteration(source)}.omx"
            with omx.open_file(str(file)) as matrices:
                ids = np.array(list(matrices.mapping("main_index")))
                demand = {c: np.array(matrices[c]) for c in ("car", "light", "lcv", "mcv", "hcv", "heavy")}
            share = pd.Series(ids).map(shares).to_numpy()
            rigid = np.nanmean(np.stack(np.broadcast_arrays(share[:, None], share[None])), axis=0)
            heavy = demand.pop("heavy")
            demand["external_rigid"] = heavy * np.nan_to_num(rigid)
            demand["external_articulated"] = heavy - demand["external_rigid"]
            if freight:
                matrices = freight.trip_matrices(period)
                same = {c: matrices[c].sum() / demand.pop(c).sum() for c in trial.VEHICLES}
                print(period, "trips by class, of those that the run assigned:", same)
                matrices, of_class = freight.trip_matrices(period, by="segment"), settings["vehicles"]["classes"]
                for segment, section in freight.settings.segments.items():
                    demand[segment] = np.zeros((len(ids), len(ids)))
                    n = len(freight.zone_ids)
                    demand[segment][:n, :n] = matrices[segment]
                    of_class[segment] = of_class[section["class"]]
            road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
            road.assign(compare.SimpleNamespace(name=period), demand)
            volumes[period] = road.link_flows[period]
    day = sum(volumes.values())
    day.to_parquet(copy / f"day_by_{'type' if by == 'class' else by}.parquet")


def tours(run: Path) -> FreightModel:
    """The tours of a run, on its last road skims"""
    freight = FreightModel(run / "freight/calibrated.yml")
    freight.skims.set_free_flow(AequilibraeMatrix.from_omx(run / "freight/free_flow.omx"))
    for period in compare.PERIODS:
        file = run / f"matrices/skims_road_{period}_{compare.last_iteration(run)}.omx"
        with omx.open_file(str(file)) as cores:  # the external stations come after the zones
            skims = AequilibraeMatrix(index=freight.zone_ids)
            n = len(freight.zone_ids)
            skims.update({name: np.array(cores[name])[:n, :n] for name in ("time", "distance")})
        freight.skims.set_road(period, skims)
    freight.run()
    return freight


def independent_sites() -> pd.DataFrame:
    """The count sites that gave the model no input, with their rigid trucks, less scheduled buses, and articulated"""
    table = compare.counts.matched_sites(compare.counts.state_roads(trial.GRAVITY), compare.counts.census())
    sites = table[~table["external input"]].reset_index(drop=True)
    with compare.read_and_close(trial.GRAVITY / "public_transport.sqlite") as database:
        by_link = "SELECT link, COUNT(DISTINCT trip_id) AS buses FROM trips JOIN pattern_mapping USING (pattern_id)"
        buses = pd.read_sql(f"{by_link} GROUP BY link", database, index_col="link").buses
    trucks = compare.counted_trucks().loc[sites.site].reset_index(drop=True)
    trucks["rigid"] = (trucks.rigid - at_sites(buses, sites)).clip(lower=0)
    return sites.join(trucks)


def at_sites(by_link: pd.Series, sites: pd.DataFrame) -> np.ndarray:
    return np.array([by_link.reindex(links).fillna(0).sum() for links in sites.links])


def fit() -> None:
    """Fit the segments of the tours to the counts of each site, and check that on the sites left out of a fit"""
    sites, day = independent_sites(), pd.read_parquet(trial.HERE / "runs/tours_types/day_by_segment.parquet")
    rows = []
    for truck, segments in (("rigid", ["rigid_deliveries", "rigid_works"]), ("articulated", ["articulated"])):
        volumes = {name: at_sites(day[f"{name}_tot"], sites) for name in segments}
        other = at_sites(day[f"external_{truck}_tot"], sites)
        rows.append(
            pd.DataFrame({"site": sites.site, "truck": truck, "count": sites[truck], "other": other, **volumes})
        )
    table = pd.concat(rows, ignore_index=True)
    settings = trial.TOURS / "freight/calibrated.yml"
    for spread in (0.5, 1.0):
        print(f"spread {spread}\n", FreightModel(settings).fit_to_counts(table, spread).round(2).to_string())
    draws, errors = np.random.default_rng(1), []
    for _ in range(200):
        left_out = table.site.isin(draws.choice(sites.site, len(sites) // 5, replace=False))
        factor = FreightModel(settings).fit_to_counts(table[~left_out]).factor
        rest = table[left_out]
        after = rest.other + rest[factor.index].fillna(0) @ factor
        before = rest.other + rest[factor.index].fillna(0).sum(axis=1)
        errors.append(
            pd.DataFrame({"truck": rest.truck, "before": before - rest["count"], "after": after - rest["count"]})
        )
    error = pd.concat(errors).groupby("truck")
    print("RMSE at the sites left out\n", error.agg(lambda e: np.sqrt((e**2).mean())).round().to_string())
    print("mean error there\n", error.mean().round().to_string())


def factors() -> None:
    """Scale each type of truck inside the study area to the total of the counts, less the external trucks and buses"""
    sites = independent_sites()
    counted = sites[["rigid", "articulated"]].sum()
    for name in RUNS:
        copy = trial.HERE / "runs" / name
        day = pd.read_parquet(copy / "day_by_type.parquet")
        total = {
            c: at_sites(day[f"{c}_tot"], sites).sum() for c in ("mcv", "hcv", "external_rigid", "external_articulated")
        }
        factor = {
            "mcv": (counted["rigid"] - total["external_rigid"]) / total["mcv"],
            "hcv": (counted["articulated"] - total["external_articulated"]) / total["hcv"],
        }
        print(name, counted.round().to_dict(), {k: round(v) for k, v in total.items()}, factor)
        if name == "gravity_types":
            path = copy / "demand_model/commercial.yml"
            settings = yaml.safe_load(path.read_text(encoding="utf-8"))
            scale = settings["scale"]
            settings["scale"] = {c: float(scale * factor.get(c, 1.0)) for c in trial.VEHICLES}
            path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")
        else:
            trial.scale_km(copy, factor)


if __name__ == "__main__":
    {"prepare": prepare, "assign": assign, "factors": factors, "fit": fit}[sys.argv[1]](*sys.argv[2:])
