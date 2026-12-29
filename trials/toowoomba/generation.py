"""Where rigid trucks come from in Toowoomba: adjusts their matrix to the counts and estimates generation from it

python generation.py paths; python generation.py zones; python generation.py adjust; python generation.py test

`zones` and `adjust` keep their totals in the zone table of runs/tours_types, with their descriptions.

No reassignment: `paths` keeps the shortest path between each two zones on the congested times of runs/gravity, which
gives nearly the volumes of that assignment.
"""

import dataclasses
import sys
from pathlib import Path

import compare
import numpy as np
import openmatrix as omx
import pandas as pd
import trial
import truck_types
import yaml
from aequilibrae.project.project import Project
from scipy.optimize import least_squares, nnls

NOTEBOOKS = trial.MODEL.parent / "notebooks"
ZONES = trial.HERE / "runs/tours_types"  # the copy whose zone table gets the land use for trucks
PATHS = trial.HERE / "runs/paths.npz"
JOBS = {  # by ANZSIC division of the census, in the zone table along with the land of industry and commerce
    "jobs_agriculture": (["AgFF"], "agriculture, forestry and fishing"),
    "jobs_mining": (["Min"], "mining"),
    "jobs_construction": (["Const"], "construction"),
    "jobs_manufacturing": (["Mnf"], "manufacturing"),
    "jobs_wholesale": (["WST"], "wholesale trade"),
    "jobs_transport_warehousing": (["TPW"], "transport, postal and warehousing"),
    "jobs_utilities_waste": (["EGWWS"], "electricity, gas, water and waste services"),
}
USED = ["jobs_agriculture_mining_construction", "jobs_manufacturing_transport_wholesale", "emp_retail", "emp_office"]
USED += ["emp_service", "emp_other", "households"]
DETAILED = [*JOBS, *USED[2:]]
NOISE = 1  # variance of a count over its size, in the adjustment: near 0, the trips meet the counts


def paths() -> None:
    """Whether the path of each pair of zones passes each count site, by period, and the times of midday"""
    sys.path.insert(0, str(trial.GRAVITY))
    from run.config import read_assignment
    from run.road import RoadNetwork

    sites, flows = truck_types.independent_sites(), compare.flows(trial.GRAVITY)
    settings, passes = read_assignment(trial.GRAVITY / "demand_model/assignment.yml"), {}
    ids = np.asarray(trial.gravity("midday").index, np.int64)
    with Project.open(trial.GRAVITY) as project:
        road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
        links, (_, toll, value_of_time) = road.network.links, road.classes["mcv"]
        at_site = {f"s{k}": links.link_id.isin(site).astype(float) for k, site in enumerate(sites.links)}
        for period in compare.PERIODS:
            cost = {
                f"cost_{way.lower()}": links.link_id.map(flows[period][f"Congested_Time_{way}"]).fillna(1e6)
                + links[toll].fillna(0) / value_of_time
                for way in ("AB", "BA")
            }
            network = dataclasses.replace(road.network, links=links.assign(**cost, **at_site))
            graph = network.build_graph(
                settings["road"]["mode"],
                "cost",
                skimming=list(at_site),
                compact=True,
                remove_dead_ends=True,
                block_centroid_flows=road.block_centroids,
            )
            skims = graph.compute_skims().results.skims
            passes[period] = np.stack([np.asarray(skims[name], np.float32) for name in at_site])
    np.savez(PATHS, **passes)


def read_zones(project: Path) -> pd.DataFrame:
    with compare.read_and_close(project / "project_database.sqlite") as database:
        return pd.read_sql("SELECT * FROM zones", database).drop(columns="geometry").set_index("zone_id").sort_index()


def zones() -> None:
    """Add the jobs by industry and the land of industry and commerce to the zone table, made as the model's jobs"""
    sys.path.insert(0, str(NOTEBOOKS))
    import landuse_db
    import zoning

    table, abs_data = read_zones(ZONES), trial.MODEL.parent / "data/raw/abs"
    blocks = pd.read_excel(abs_data / "MB_2021_AUST.xlsx", dtype={"SA1_CODE_2021": str, "SA2_CODE_2021": str})
    blocks = blocks[blocks.SA1_CODE_2021.isin(table.name)]
    sa2_of = blocks.groupby("SA1_CODE_2021").SA2_CODE_2021.first()
    land = zoning.land_by_category(blocks, table.set_index("name").households.reindex(sa2_of.index))
    by_work = zoning.place_of_work(abs_data / "2021_WPP_SA2_for_QLD_short-header.zip")
    _, by_division = zoning.employment(land, by_work.loc[sa2_of.unique()], sa2_of)
    new = pd.DataFrame({name: sum(by_division[d] for d in parts) for name, (parts, _) in JOBS.items()})
    about = {name: f"Jobs at the place of work in {text} (2021 Census)" for name, (_, text) in JOBS.items()}
    for kind in ("Industrial", "Commercial"):
        new[f"land_{kind.lower()}_km2"] = land[kind]
        about[f"land_{kind.lower()}_km2"] = f"Area of the {kind.lower()} Mesh Blocks (km2, ABS ASGS 2021)"
    landuse_db.write(ZONES, table[["name"]].join(new, on="name").drop(columns="name"), about)


class Rigid:
    """Rigid trucks inside the study area on a day: a gravity model on the times of midday, and its counts"""

    def __init__(self) -> None:
        sites = truck_types.independent_sites()
        day = pd.read_parquet(trial.HERE / "runs/gravity_types/day_by_type.parquet")
        self.sites, self.count = sites, sites.rigid.to_numpy(float)
        self.other = truck_types.at_sites(day.external_rigid_tot, sites)
        self.zones = read_zones(ZONES)
        n = len(self.zones)
        parameters = yaml.safe_load((trial.GRAVITY / "demand_model/commercial.yml").read_text(encoding="utf-8"))
        trips = {period: np.array(trial.gravity(period)["mcv"])[:n, :n] for period in compare.PERIODS}
        day = sum(trips.values()).sum()
        with np.load(PATHS) as passes:
            self.passes = sum(passes[p][:, :n, :n] * (trips[p].sum() / day) for p in trips).reshape(len(sites), -1)
        with omx.open_file(str(trial.MODEL / f"matrices/skims_road_midday_{trial.LAST}.omx")) as skims:
            self.minutes = np.array(skims["time"])[:n, :n]
        rates = pd.DataFrame(parameters["trip_rates"]).T.mcv * parameters["scale"]
        jobs = self.zones[rates.index.drop("households")].sum()
        rates["emp_other"] = (rates[jobs.index] * jobs).sum() / jobs.sum()
        self.rates, self.beta = rates, parameters["beta"]["mcv"]
        self.ends = self.zones[rates.index].to_numpy(float) @ rates.to_numpy(float)

    def trips(self, ends: np.ndarray, beta: float | None = None) -> np.ndarray:
        """As many trips to a zone as from it"""
        friction = np.exp(-(self.beta if beta is None else beta) * self.minutes)
        balance = np.sqrt(ends / ends.sum())
        for _ in range(60):  # symmetric but for the times, so one factor by zone and way
            to = np.divide(ends, friction.T @ balance, out=np.zeros_like(ends), where=ends > 0)
            balance = np.divide(ends, friction @ to, out=np.zeros_like(ends), where=ends > 0)
        return balance[:, None] * friction * to

    def volumes(self, trips: np.ndarray) -> np.ndarray:
        return self.passes @ trips.ravel()

    def adjusted(self, trips: np.ndarray, use: np.ndarray, noise: float) -> np.ndarray:
        """The trips nearest to `trips`, by entropy, given the counts in `use`, of variance `noise` times their size"""
        passes, goal = self.passes[use], (self.count - self.other)[use]
        spread, pull = noise * self.count[use], np.zeros(use.sum())
        for _ in range(50):
            new = trips.ravel() * np.exp(np.clip(passes.T @ pull, -5, 5))
            miss = goal - passes @ new - spread * pull
            pull += np.linalg.solve(np.diag(spread) + (passes * new) @ passes.T, miss)
            if np.abs(miss).max() < 0.01:
                break
        return new.reshape(trips.shape)


def adjust() -> None:
    """Adjust the rigid trucks to all the counts and keep the trips from and to each zone in the zone table"""
    sys.path.insert(0, str(NOTEBOOKS))
    import landuse_db

    model = Rigid()
    every, trips = np.ones(len(model.count), bool), model.trips(model.ends)
    first = trips * scale(model, model.volumes(trips), every)
    new = model.adjusted(first, every, NOISE)
    ends = pd.Series((new.sum(0) + new.sum(1)) / 2, model.zones.index, name="rigid_trips_adjusted")
    about = "Rigid truck trips a day from the zone, those of the gravity step adjusted to the truck counts"
    landuse_db.write(ZONES, ends.to_frame(), {"rigid_trips_adjusted": about})
    for name, of in (("scaled", first), ("adjusted", new)):
        miss = model.volumes(of) + model.other - model.count
        print(f"{name}: {of.sum():,.0f} trips, RMSE {np.sqrt((miss**2).mean()):.0f} trucks a day at the counts")


def scale(model: Rigid, inside: np.ndarray, use: np.ndarray) -> float:
    return (model.count - model.other)[use].sum() / inside[use].sum()


def fitted(model: Rigid, use: np.ndarray, variables: list[str] | None) -> np.ndarray:
    """The volumes with the trip rates of `variables` or, for None, one rate and `beta`, fitted to the counts"""
    rates, goal = model.rates, model.count - model.other
    if variables is None:
        first, x = np.array([1.0, 1.0]), model.ends[:, None]
    else:
        of_group = {
            name: USED[0] if name in ("jobs_agriculture", "jobs_mining", "jobs_construction") else USED[1]
            for name in JOBS
        }
        first, x = (
            rates[[of_group.get(name, name) for name in variables]].to_numpy(),
            model.zones[variables].to_numpy(float),
        )
    spread, factor = (
        np.sqrt(20 * np.maximum(model.count, 100)),
        scale(model, model.volumes(model.trips(model.ends)), use),
    )

    def volumes(change: np.ndarray) -> np.ndarray:
        if variables is None:
            return model.volumes(model.trips(x[:, 0] * factor * np.exp(change[0]), model.beta * np.exp(change[1])))
        return model.volumes(model.trips(x @ (first * factor * np.exp(change))))

    found = least_squares(  # each rate within a factor of about 3 of what it was, unless the counts say otherwise
        lambda change: np.r_[((volumes(change) - goal) / spread)[use], change], 0 * first, diff_step=1e-3, max_nfev=12
    )
    return volumes(found.x)


def from_adjusted(model: Rigid, use: np.ndarray, variables: list[str]) -> np.ndarray:
    """The volumes with the trip rates of a regression of the adjusted trips of the zones"""
    trips = model.trips(model.ends)
    new = model.adjusted(trips * scale(model, model.volumes(trips), use), use, NOISE)
    weight, x = 1 / np.sqrt(np.maximum(model.ends, 1)), model.zones[variables].to_numpy(float)
    rates, _ = nnls(x * weight[:, None], (new.sum(0) + new.sum(1)) / 2 * weight)
    return model.volumes(model.trips(x @ rates))


def test() -> None:
    """What reduces the error at a count that the fit didn't see: every count is left out in turn"""
    model = Rigid()
    flows, sites = sum(compare.flows(trial.GRAVITY).values()), model.sites
    light = truck_types.at_sites(flows.car_tot + flows.light_tot + flows.lcv_tot, sites)
    light = np.log(light / sites["observed light"].to_numpy(float))
    inside = model.volumes(model.trips(model.ends))

    def as_light(use: np.ndarray, volumes: np.ndarray) -> np.ndarray:
        """Less what the misses of light vehicles at the same sites explain"""
        total = np.maximum(volumes + model.other, 1)
        line = np.polyfit(light[use], np.log(total / model.count)[use], 1)
        return total / np.exp(np.polyval(line, light)) - model.other

    ways = {
        "one factor": lambda use: inside * scale(model, inside, use),
        "trip length": lambda use: fitted(model, use, None),
        "rates of today's variables": lambda use: fitted(model, use, USED),
        "rates of detailed industry": lambda use: fitted(model, use, DETAILED),
        "adjusted trips, then rates of detailed industry": lambda use: from_adjusted(model, use, DETAILED),
        "misses of light vehicles": lambda use: as_light(use, inside * scale(model, inside, use)),
        "detailed industry and light vehicles": lambda use: as_light(use, fitted(model, use, DETAILED)),
    }
    goal, every, rows, first = model.count - model.other, np.eye(len(sites), dtype=bool), [], None
    draws = np.random.default_rng(0).integers(0, len(sites), (4000, len(sites)))
    for name, volumes in ways.items():
        miss = np.array([(volumes(~out) - goal)[out][0] for out in every]) ** 2
        first = miss if first is None else first
        change = np.sqrt(miss[draws].mean(1) / first[draws].mean(1)) - 1
        seen = np.sqrt(((volumes(np.ones(len(sites), bool)) - goal) ** 2).mean())
        rows.append((name, seen, np.sqrt(miss.mean()), *np.quantile(change, [0.025, 0.975])))
    print(pd.DataFrame(rows, columns=["changed", "RMSE seen", "RMSE left out", "low", "high"]).round(2).to_string())


if __name__ == "__main__":
    {"paths": paths, "zones": zones, "adjust": adjust, "test": test}[sys.argv[1]]()
