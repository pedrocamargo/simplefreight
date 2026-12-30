"""Do synthetic firms place Toowoomba's trucks better? Tried on the final run of toowoomba_07, on fixed routes

python toowoomba.py jobs     # jobs by zone and industry of the Census, spread as the model's; with ../toowoomba/.venv
python toowoomba.py firms    # the firms, with the sizes of the Rhone's; with the package's .venv
python toowoomba.py paths    # the count sites on the path of each pair of zones; with ../toowoomba/.venv, as the next
python toowoomba.py test     # error at the counts, each left out in turn
python toowoomba.py power rigid|articulated  # the same if the size of firms differed between areas as in the Rhone
"""

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
WORK, RUN = HERE / "work", HERE.parent / "toowoomba_07/runs/final"
RAW = Path("D:/OL/AequilibraE/Models/Toowoomba/data/raw/abs")
sys.path[:0] = [str(HERE.parent / "toowoomba"), str(HERE)]
SEEDS, EXPONENTS = 10, (0.0, 0.25, 0.5, 0.75)
TYPES = {"rigid": ("mcv", "external_rigid"), "articulated": ("hcv", "external_articulated")}
# ANZSIC division: the industry of the Rhone whose sizes it takes (none: those of all), and the model's column
INDUSTRIES = {
    "AgFF": (None, "jobs_agriculture_mining_construction"),
    "Min": ("manufacturing", "jobs_agriculture_mining_construction"),
    "Const": ("construction", "jobs_agriculture_mining_construction"),
    "Mnf": ("manufacturing", "jobs_manufacturing_transport_wholesale"),
    "EGWWS": ("utilities_waste", "jobs_manufacturing_transport_wholesale"),
    "WST": ("wholesale", "jobs_manufacturing_transport_wholesale"),
    "TPW": ("transport", "jobs_manufacturing_transport_wholesale"),
    "RetT": ("retail", "emp_retail"),
    "AcFd": ("food_lodging", "emp_retail"),
    **dict.fromkeys(["IMT", "FinIns", "RHRE", "ProSTS", "AdSup"], ("office", "emp_office")),
    "PubAS": ("public_health", "emp_office"),
    **dict.fromkeys(["EdTrn", "HC_SA"], ("public_health", "emp_service")),
    **dict.fromkeys(["ArtsR", "OthSvs"], ("other", "emp_service")),
}


def zones() -> pd.DataFrame:
    import compare

    with compare.read_and_close(RUN / "project_database.sqlite") as database:
        table = pd.read_sql("SELECT * FROM zones", database)
    return table.drop(columns="geometry").set_index("zone_id").sort_index()


def jobs() -> None:
    import compare  # noqa: F401 - it finds the notebooks' modules
    import zoning

    table = zones()
    blocks = pd.read_excel(RAW / "MB_2021_AUST.xlsx", dtype={"SA1_CODE_2021": str, "SA2_CODE_2021": str})
    blocks = blocks[blocks.SA1_CODE_2021.isin(table.name)]
    area = blocks.groupby("SA1_CODE_2021").SA2_CODE_2021.first()
    land = zoning.land_by_category(blocks, table.set_index("name").households.reindex(area.index))
    work = zoning.place_of_work(RAW / "2021_WPP_SA2_for_QLD_short-header.zip")
    _, by_division = zoning.employment(land, work.loc[area.unique()], area)
    out = pd.DataFrame(by_division)[list(INDUSTRIES)].reindex(table.name).set_index(table.index)
    for column in dict.fromkeys(c for _, c in INDUSTRIES.values()):
        made = out[[i for i, (_, c) in INDUSTRIES.items() if c == column]].sum(axis=1)
        assert np.allclose(made, table[column], atol=0.01), column
    out.assign(area_id=table.name.map(area).astype(int)).to_parquet(WORK / "toowoomba_jobs.parquet")
    print(out.sum().round().astype(int).to_dict(), area.nunique(), "areas")


def firms() -> None:
    from prep import lyon

    from simplefreight.synthesis import synthesise_firms

    real = lyon()
    bands = real.groupby(["industry", "band"]).size().unstack(fill_value=0)
    sizes = pd.DataFrame({i: bands.loc[a] if a else bands.sum() for i, (a, _) in INDUSTRIES.items()}).T
    table = pd.read_parquet(WORK / "toowoomba_jobs.parquet").drop(columns="area_id")
    trips = {}
    for seed in range(SEEDS):
        made = synthesise_firms(table.round().astype(int), sizes=sizes, seed=seed)
        for power in EXPONENTS:
            trips[power, seed] = (made.jobs**power).groupby([made.industry, made.zone_id]).sum()
    print(len(made), "firms,", made.jobs.sum(), "jobs; the largest:", made.nlargest(3, "jobs").to_dict("records"))
    trips = pd.DataFrame(trips).fillna(0)
    trips.columns = [f"{power}_{seed}" for power, seed in trips.columns]
    trips.to_parquet(WORK / "toowoomba_firms.parquet")
    # Rhone: how much the trips of a job differ between communes of 500 jobs or more in an industry, at a power of 0.5
    by = real.assign(trips=real.jobs**0.5).groupby(["industry", "area_id"])[["jobs", "trips"]].sum().query("jobs>=500")
    rate = np.log(by.trips / by.jobs)
    print(
        "spread of log trips per job between communes:",
        round((rate - rate.groupby("industry").transform("mean")).std(), 2),
    )


def paths() -> None:
    """As generation.paths, on the final run and for each type of truck"""
    sys.path.insert(0, str(RUN))
    import compare
    import truck_types
    from aequilibrae.project.project import Project
    from run.config import read_assignment
    from run.road import RoadNetwork

    sites, flows, passes = truck_types.independent_sites(), compare.flows(RUN), {}
    settings = read_assignment(RUN / "demand_model/assignment.yml")
    import openmatrix as omx

    with omx.open_file(str(RUN / f"matrices/demand_midday_{compare.last_iteration(RUN)}.omx")) as file:
        ids = np.array(list(file.mapping("main_index")), np.int64)
    n = compare.ZONES
    with Project.open(RUN) as project:
        road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
        links = road.network.links
        at_site = {f"s{k}": links.link_id.isin(site).astype(float) for k, site in enumerate(sites.links)}
        for name in ("mcv", "hcv"):
            _, toll, value_of_time = road.classes[name]
            for period in compare.PERIODS:
                cost = {
                    f"cost_{way.lower()}": links.link_id.map(flows[period][f"Congested_Time_{way}"]).fillna(1e6)
                    + links[toll].fillna(0) / value_of_time
                    for way in ("AB", "BA")
                }
                graph = dataclasses.replace(road.network, links=links.assign(**cost, **at_site)).build_graph(
                    settings["road"]["mode"],
                    "cost",
                    skimming=list(at_site),
                    compact=True,
                    remove_dead_ends=True,
                    block_centroid_flows=road.block_centroids,
                )
                skims = graph.compute_skims().results.skims
                passes[f"{name}_{period}"] = np.stack([np.asarray(skims[s], np.float32)[:n, :n] for s in at_site])
    np.savez(WORK / "toowoomba_paths.npz", **passes)


class Trucks:
    """The trucks of a type inside the study area: the model's gravity step, and their volumes at the counts"""

    def __init__(self, kind: str) -> None:
        import compare
        import truck_types
        import yaml

        inside, outside = TYPES[kind]
        self.sites, day = truck_types.independent_sites(), sum(compare.flows(RUN).values())
        self.count = self.sites[kind].to_numpy(float)
        self.goal = self.count - truck_types.at_sites(day[f"{outside}_tot"], self.sites)
        self.assigned = truck_types.at_sites(day[f"{inside}_tot"], self.sites)
        parameters = yaml.safe_load((RUN / "demand_model/commercial.yml").read_text(encoding="utf-8"))
        table = zones()
        rates = pd.DataFrame(parameters["trip_rates"]).T[inside] * parameters["scale"][inside]
        jobs = table[rates.index.drop("households")]
        rates["emp_other"] = (rates[jobs.columns] * jobs.sum()).sum() / jobs.sum().sum()
        factor = parameters.get("zone_factors", {}).get(inside)
        self.factor = table[factor].to_numpy(float) if factor else np.ones(len(table))
        self.rest = (table[["households", "emp_other"]] @ rates[["households", "emp_other"]]).to_numpy(float)
        work = pd.read_parquet(WORK / "toowoomba_jobs.parquet")
        self.areas = work.pop("area_id")
        self.by_job = work * pd.Series({i: rates[column] for i, (_, column) in INDUSTRIES.items()})
        self.deterrence, self.shares, self.passes = [], [], []
        with np.load(WORK / "toowoomba_paths.npz") as passes:
            for period in compare.PERIODS:
                minutes = compare.read(RUN, "skims_road", period, "time")
                self.deterrence.append(np.exp(-parameters["beta"][inside] * minutes))
                self.shares.append(compare.read(RUN, "demand", period, inside).sum())
                self.passes.append(passes[f"{inside}_{period}"].reshape(len(self.sites), -1))
        self.shares = np.array(self.shares) / sum(self.shares)
        self.total = self.ends(self.by_job).sum()

    def ends(self, of_firms: pd.DataFrame) -> np.ndarray:
        return (of_firms.sum(axis=1).to_numpy() + self.rest) * self.factor

    def by_firm(self, weight: pd.DataFrame) -> pd.DataFrame:
        """The trips of each industry shared by `weight`, zone by industry"""
        weight = weight.reindex(index=self.by_job.index, columns=self.by_job.columns, fill_value=0)
        return weight * (self.by_job.sum() / weight.sum())

    def volumes(self, of_firms: pd.DataFrame) -> np.ndarray:
        ends, out = self.ends(of_firms), 0
        balance = np.sqrt(ends / ends.sum())
        for deterrence, share, passes in zip(self.deterrence, self.shares, self.passes, strict=True):
            for _ in range(40):
                to = np.divide(ends, deterrence.T @ balance, out=np.zeros_like(ends), where=ends > 0)
                balance = np.divide(ends, deterrence @ to, out=np.zeros_like(ends), where=ends > 0)
            out = out + share * (passes @ (balance[:, None] * deterrence * to).ravel())
        return out

    def misses(self, volumes: np.ndarray) -> np.ndarray:
        """Miss at each site with the factor that the other sites give"""
        return volumes * (self.goal.sum() - self.goal) / (volumes.sum() - volumes) - self.goal


def rmse(miss: np.ndarray) -> float:
    return np.sqrt((miss**2).mean())


def test() -> None:
    made = pd.read_parquet(WORK / "toowoomba_firms.parquet")
    draws = np.random.default_rng(0).integers(0, 34, (4000, 34))
    for kind in TYPES:
        model = Trucks(kind)
        base = model.volumes(model.by_job)
        assert len(model.sites) == draws.shape[1]
        r = np.corrcoef(base, model.assigned)[0, 1]
        print(f"{kind}: fixed routes give {base.sum() / model.assigned.sum():.3f} of the assigned trucks, r {r:.3f}")
        first, rows = model.misses(base), {"a rate per job, as now": base}
        for power in EXPONENTS:
            weight = made[[f"{power}_{s}" for s in range(SEEDS)]].mean(axis=1).unstack(0)
            rows[f"jobs of each firm to the power {power}"] = model.volumes(model.by_firm(weight))
        one = made["0.5_0"].unstack(0)
        rows["power 0.5, one draw"] = model.volumes(model.by_firm(one))
        for name, volumes in rows.items():
            miss = model.misses(volumes)
            change = np.sqrt((miss**2)[draws].mean(1) / (first**2)[draws].mean(1)) - 1
            low, high = np.quantile(change, [0.05, 0.95])
            moved = np.abs(volumes / volumes.sum() - base / base.sum()).sum() / 2
            print(f"  {name:38s} RMSE left out {rmse(miss):5.0f} ({low:+.1%} to {high:+.1%}), moved {moved:.1%}")
        weight = made[[f"0.5_{s}" for s in range(SEEDS)]].mean(axis=1).unstack(0)
        change = (model.ends(model.by_firm(weight)) / model.ends(model.by_job)) - 1
        print(
            "  trips by zone, change at 0.5, quantiles",
            np.quantile(change, [0, 0.05, 0.25, 0.5, 0.75, 0.95, 1]).round(2),
        )


def power(kind: str, spread: float = 0.37, draws: int = 100) -> None:
    """What the counts would say if the trips per job of an industry differed between areas by `spread`, in logs"""
    draw, model, found = np.random.default_rng(0), Trucks(kind), []
    base, names = rmse(model.misses(model.volumes(model.by_job))), model.areas.unique()
    for _ in range(draws):
        factor = pd.DataFrame(np.exp(draw.normal(0, spread, (len(names), len(INDUSTRIES)))), names, INDUSTRIES)
        weight = model.by_job * factor.loc[model.areas].to_numpy()
        found.append(rmse(model.misses(model.volumes(model.by_firm(weight)))))
    low, half, high = np.quantile(found, [0.05, 0.5, 0.95])
    print(f"{kind}: {base:.0f} now; {low:.0f}, {half:.0f}, {high:.0f} at 5, 50 and 95% of the draws; "
          f"better than now in {np.mean(np.array(found) < base):.0%}")  # fmt: skip


if __name__ == "__main__":
    {"jobs": jobs, "firms": firms, "paths": paths, "test": test, "power": power}[sys.argv[1]](*sys.argv[2:])
