"""Why cars and rigid trucks miss the counts: corrections to the network, assigned in a copy of runs/gravity_types

python roads.py prepare
python roads.py assign base am2 midday pm2      # and the same for each of VARIANTS, one at a time
python roads.py screen base taylor rural probe_324 no_bans
python roads.py assign base early am1 am3 pm1 night    # the rest of the day, also for `taylor` and `rural`
python roads.py assign corrected early am1 am2 am3 midday pm1 pm2 night
python roads.py compare base taylor rural corrected
python roads.py screenlines corrected
python roads.py save corrected                  # its network and results in runs/roads, as in the other runs

The demand is that of the last pass of runs/gravity_types: there is no feedback. `screen` assigns only some periods and
scales the whole day of `base` by their change at each site. A `probe_` is not a correction: it shows what route choice
can move. `no_bans` is without turn bans: the network has no truck restrictions.
"""

import os
import shutil
import sqlite3
import sys

for name in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "AEQ_CPUS", "AEQ_ELEMENTWISE_CPUS"):
    os.environ.setdefault(name, "3")

import compare  # noqa: E402
import numpy as np  # noqa: E402
import openmatrix as omx  # noqa: E402
import pandas as pd  # noqa: E402
import trial  # noqa: E402
import truck_types  # noqa: E402
from aequilibrae.project.project import Project  # noqa: E402

SOURCE, COPY = trial.HERE / "runs/gravity_types", trial.HERE / "runs/roads"
GAP = 1e-4
CLASSES = ["car", "light", "lcv", "mcv", "hcv", "external_rigid", "external_articulated"]
KINDS = {  # the model's classes and the column of the counts
    "light": (["car", "light", "lcv"], "observed light"),
    "rigid": (["mcv", "external_rigid"], "rigid"),
    "articulated": (["hcv", "external_articulated"], "articulated"),
}
VARIANTS = {
    "base": [],
    "taylor": ["taylor"],
    "rural": ["rural"],
    "corrected": ["taylor", "rural"],
    "probe_324": ["probe_324"],
    "no_bans": ["no_bans"],
}
SCREENLINES = {
    "north: New England Hwy, Murphys Creek Rd": [32662, 32655],
    "north-west entry: Toowoomba Connection, Cecil Plains, Athol": [38586, 38585, 38584],
    "west radials: Toowoomba Connection, Carrington, Athol": [38586, 32014, 32640],
    "south: New England Hwy, Karara, Drayton Connection": [32661, 32012, 30015],
    "east-west at the city's west edge: Bridge, Taylor, James": [30075, 32078, 30071],
    "south-west of the centre: Anzac Ave, Ruthven St": [37732, 30002],
}
PROFILES = {  # sites in order along a road
    "Warrego Hwy to Bridge St": [30025, 38587, 38586, 32645, 30075],
    "Cecil Plains Rd to Taylor St": [32664, 38585, 32014, 32078],
    "ring through the city": [30075, 30074, 37608, 30071, 32686, 37610],
}


def prepare() -> None:
    """Copy the run without its results, with the demand of its last pass"""
    trial.copy_inputs(SOURCE, COPY)
    (COPY / "matrices").mkdir()
    for period in compare.PERIODS:
        file = f"demand_{period}_{compare.last_iteration(SOURCE)}.omx"
        shutil.copy(SOURCE / "matrices" / file, COPY / "matrices" / file)


def correct(names: list[str]) -> None:
    """The network of runs/gravity_types with these corrections, in the copy"""
    shutil.copy(SOURCE / "project_database.sqlite", COPY / "project_database.sqlite")
    with Project.open(COPY) as project:
        links = project.tables.links.data
        table = project.tables.links
        if "taylor" in names:
            # the two carriageways of state road 324 are `secondary`, with one lane, and its Carrington Road `primary`
            for link in links[links["name"].eq("Taylor Street") & links.link_type.eq("secondary")].itertuples():
                table.update(
                    link.link_id,
                    link_type="primary",
                    free_flow_time=link.free_flow_time * 0.80 / 0.85,  # notebook 02's shares of the limit
                    capacity_ab=2000 if link.direction >= 0 else 0,
                    capacity_ba=2000 if link.direction <= 0 else 0,
                )
        if "rural" in names:
            # highways with no junctions to speak of have the lane capacity and delay of an urban signalised trunk:
            # give them those of a motorway, at the same free-flow time
            fast = links[["speed_ab", "speed_ba"]].min(axis=1) >= 90
            for link in links[fast & links.link_type.isin(["trunk", "primary"])].itertuples():
                table.update(link.link_id, link_type="motorway", free_flow_time=link.free_flow_time / 0.85)
        if "probe_324" in names:
            road = links["name"].isin(["Toowoomba Cecil Plains Road", "Carrington Road", "Taylor Street"])
            for link in links[road & links.link_type.isin(["primary", "secondary"])].itertuples():
                table.update(link.link_id, free_flow_time=link.free_flow_time * 0.7)


def assign(variant: str, *periods: str) -> None:
    correct(VARIANTS[variant])
    sys.path.insert(0, str(COPY))
    from run.config import read_assignment
    from run.road import RoadNetwork

    settings = read_assignment(COPY / "demand_model/assignment.yml")
    settings["road"] |= {"rgap": GAP, "turn_restrictions": "no_bans" not in VARIANTS[variant]}
    out = COPY / "flows"
    out.mkdir(exist_ok=True)
    with Project.open(COPY) as project:
        for period in periods:
            with omx.open_file(str(COPY / f"matrices/demand_{period}_{compare.last_iteration(COPY)}.omx")) as matrices:
                ids = np.array(list(matrices.mapping("main_index")))
                demand = {c: np.array(matrices[c]) for c in CLASSES}
            road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
            road.assign(compare.SimpleNamespace(name=period), demand)
            road.link_flows[period].to_parquet(out / f"{variant}_{period}.parquet")
            gap = road.link_flows[period].attrs["report"]["convergence"]
            print(variant, period, "iterations", len(gap["iteration"]), "gap", gap["rgap"][-1], flush=True)


def at_sites(variant: str, sites: pd.DataFrame, periods: list[str]) -> pd.DataFrame:
    """Vehicles of these periods at each site, by kind"""
    flows = sum(pd.read_parquet(COPY / f"flows/{variant}_{period}.parquet") for period in periods)
    return pd.DataFrame(
        {k: truck_types.at_sites(sum(flows[f"{c}_tot"] for c in of), sites) for k, (of, _) in KINDS.items()},
        index=sites.site,
    )


def fit(model: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    rows = {}
    for kind, (_, column) in KINDS.items():
        x, y = sites.set_index("site")[column], model[kind]
        rows[kind] = {
            "model / count": y.sum() / x.sum(),
            "R²": np.corrcoef(x, y)[0, 1] ** 2,
            "RMSE": np.sqrt(((y - x) ** 2).mean()),
        }
    return pd.DataFrame(rows).T


def screen(*variants: str) -> None:
    """The day's fit of each variant, from the periods of `screened`, and the volumes over the counts at the misses"""
    screened, every = ["am2", "midday", "pm2"], list(compare.PERIODS)
    sites = truck_types.independent_sites()
    saved = compare.flows(SOURCE)  # the whole day of the run, which the change of the screened periods scales
    day = sum(saved.values())
    day = pd.DataFrame(
        {k: truck_types.at_sites(sum(day[f"{c}_tot"] for c in of), sites) for k, (of, _) in KINDS.items()},
        index=sites.site,
    )
    base = at_sites("base", sites, screened)
    print("periods done:", every if (COPY / "flows/base_night.parquet").exists() else screened)
    ratios = {}
    for variant in variants:
        model = day * (at_sites(variant, sites, screened) / base.where(base > 0)).fillna(1)
        print(f"\n{variant}\n", fit(model, sites).round(3).to_string())
        x = sites.set_index("site")
        ratios[f"{variant} light"] = model.light / x["observed light"]
        ratios[f"{variant} rigid"] = model.rigid / x.rigid
    watch = [32014, 32078, 38585, 38586, 32074, 30071, 30074, 37608, 37732, 32686, 32661, 30034, 32662]
    print("\n", pd.DataFrame(ratios).loc[watch].round(2).to_string())


def compare_fit(*variants: str) -> None:
    """The fit of whole days at all 34 sites, also with later counts for the sites last counted in 2020"""
    sites = truck_types.independent_sites()
    census = compare.counts.census()
    census = census[census.TRAVEL_DIRECTION.eq("BOTH DIRECTIONS")].drop_duplicates(["SITE_ID", "TRAFFIC_YEAR"])
    census = census.set_index(["SITE_ID", "TRAFFIC_YEAR"])
    of_2020 = [s for s in sites.site if census.COLLECTION_YEAR[s, 2021] == 2020]
    later = sites.set_index("site")
    fields = {"observed light": ["0A"], "rigid": ["1B"], "articulated": ["1C", "1D"]}
    for column, classes in fields.items():
        counted = census[[f"AADT_CLASS_{c}" for c in classes]].sum(axis=1)
        ratio = pd.Series({s: counted[s, 2022] / counted[s, 2021] for s in of_2020})
        later[column] = later[column] * ratio.reindex(later.index).fillna(1)
    print("sites whose 2021 count was taken in 2020:", of_2020)
    every = list(compare.PERIODS)
    detail = {}
    for variant in variants:
        model = at_sites(variant, sites, every)
        print(f"\n{variant}\n", fit(model, sites).round(3).to_string())
        print(f"{variant}, those sites with their 2022 counts\n", fit(model, later.reset_index()).round(3).to_string())
        x = sites.set_index("site")
        for kind, (_, column) in KINDS.items():
            detail[f"{kind} count"] = x[column]
            detail[f"{variant} {kind}"] = model[kind] / x[column]
    table = sites.set_index("site")[["road"]].join(pd.DataFrame(detail))
    print("\n", table.sort_values(f"{variants[0]} light").round(2).to_string())


def screenlines(variant: str) -> None:
    sites = truck_types.independent_sites()
    model, x = at_sites(variant, sites, list(compare.PERIODS)), sites.set_index("site")
    for title, groups in (("Screenlines", SCREENLINES), ("Along a road", PROFILES)):
        print(f"\n{title}")
        for name, members in groups.items():
            if title == "Screenlines":
                text = ", ".join(
                    f"{k} {x[c].loc[members].sum():,.0f} -> {model[k].loc[members].sum():,.0f} "
                    f"({model[k].loc[members].sum() / x[c].loc[members].sum():.2f})"
                    for k, (_, c) in list(KINDS.items())[:2]
                )
                print(f"{name}: {text}")
            else:
                print(name)
                for k, (_, c) in list(KINDS.items())[:2]:
                    print(f"  {k}", "  ".join(f"{s}: {x[c][s]:,.0f}/{model[k][s]:,.0f}" for s in members))


def save(variant: str) -> None:
    """The variant's network and, as in the other runs, its traffic tables"""
    correct(VARIANTS[variant])
    with sqlite3.connect(COPY / "results_database.sqlite") as database:
        for period in compare.PERIODS:
            table = f"traffic_{period}_{compare.last_iteration(COPY)}"
            flows = pd.read_parquet(COPY / f"flows/{variant}_{period}.parquet")
            flows.to_sql(table, database, index=True, index_label="link_id", if_exists="replace")


if __name__ == "__main__":
    import ctypes

    kernel = ctypes.windll.kernel32
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x00004000)  # below normal
    commands = {"prepare": prepare, "assign": assign, "screen": screen, "compare": compare_fit}
    commands |= {"screenlines": screenlines, "save": save}
    commands[sys.argv[1]](*sys.argv[2:])
