"""Makes the lists of the Mount Isa example: its firms, households, their persons and the parcel depots.

    python scripts/mount_isa_lists.py SIMPLETOUR_MODEL

SIMPLETOUR_MODEL is the folder of the Mount Isa example of simpletour, which has to be installed. Its census tables
give the households. The sizes of the firms, the mine and the depots are made up.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project
from simpletour.synthesis import synthesise_population  # ty: ignore[import-not-found], a package of its own

from simplefreight.synthesis import synthesise_depots, synthesise_firms

MODEL = Path(__file__).parents[1] / "models" / "mount_isa"
INDUSTRIES = ["retail", "service", "office", "industrial", "other"]
# Firms with 1 to 4 jobs, 5 to 9, and so on
SIZES = pd.DataFrame(
    {
        1: [60, 65, 66, 50, 70],
        5: [20, 18, 18, 20, 18],
        10: [12, 10, 10, 14, 8],
        20: [6, 5, 4, 10, 3],
        50: [2, 2, 2, 6, 1],
    },
    index=INDUSTRIES,
)
# The households of Mount Isa by type and persons, up to 6 or more: Census 2021, tables G29 and G35
TYPES = pd.DataFrame(
    {
        "lone": [1779, 0, 0, 0, 0, 0],
        "couple": [0, 1340, 116, 12, 1, 0],
        "couple_children": [0, 0, 540, 692, 384, 279],
        "one_parent": [0, 345, 228, 186, 65, 30],
        "other": [0, 262, 52, 17, 0, 0],
    },
    index=range(1, 7),
)


def work_rates(controls: pd.DataFrame, by_age: pd.DataFrame) -> pd.DataFrame:
    """The shares of the persons from 15 who work full time, 1, and part time, 2, by age and sex: those of the region"""
    work, people = controls[["ft_M", "pt_M", "ft_F", "pt_F"]].sum(), by_age.sum()
    older = controls["workers_65"].sum() / work.sum()
    rates = {}
    for sex, letter in enumerate("MF"):
        for ages, share in (((15, 20, 25, 35, 45, 55), 1 - older), ((65, 75, 85), older)):
            rate = share * work[[f"ft_{letter}", f"pt_{letter}"]] / people[[(age, sex) for age in ages]].sum()
            rates |= {(age, sex): rate.to_numpy() for age in ages}
    return pd.DataFrame.from_dict(rates, orient="index", columns=[1, 2]).set_axis(pd.MultiIndex.from_tuples(rates))


def make_households(tables: Path, zones: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    controls = pd.read_csv(tables / "zone_controls.csv", index_col="zone_id")
    incomes = pd.read_csv(tables / "zone_incomes.csv", index_col="zone_id")
    split = TYPES.div(TYPES.sum(axis=1), axis=0)
    by_size = controls.filter(like="size_").set_axis(range(1, 7), axis=1)
    by_age = controls.filter(regex=r"^age_\d+_[MF]$")
    by_age.columns = pd.MultiIndex.from_tuples(
        [(int(age), int(sex == "F")) for _, age, sex in by_age.columns.str.split("_")]
    )
    nobody = pd.DataFrame({1: 0.0}, index=pd.MultiIndex.from_product([[0], [0, 1]]))  # studies, for this list
    population = synthesise_population(
        zones[["households", "persons"]].astype(int),
        households=pd.concat({kind: by_size * split[kind] for kind in split}, axis=1),
        age_sex=by_age,
        worker=work_rates(controls, by_age),
        student=nobody,
        industry=pd.Series({0: 1}),
        cars=controls.filter(like="cars_").rename(columns=lambda name: int(name.removeprefix("cars_"))),
        income=incomes.rename(columns=lambda weekly: 52 * int(weekly)),
        seed=1,
    )
    households = population.households[["household_id", "home_zone_id", "cars", "income"]].copy()
    households.insert(2, "persons", households["household_id"].map(population.persons["household_id"].value_counts()))
    households["income"] = households["income"].clip(upper=300_000).round(-2).astype(int)  # without the long tail
    return households, population.persons[["person_id", "household_id", "age", "worker"]]


def make_firms(zones: pd.DataFrame) -> pd.DataFrame:
    jobs = zones[[f"emp_{industry}" for industry in INDUSTRIES]].round().set_axis(INDUSTRIES, axis=1)
    mine = pd.DataFrame({"zone_id": [jobs["industrial"].idxmax()], "industry": "industrial", "jobs": 2000})
    return synthesise_firms(jobs, sizes=SIZES, known=mine, seed=1)


def make_depots(project: Project, zones: pd.DataFrame) -> pd.DataFrame:
    ids, time = zones.index.to_numpy(), "free_flow_time"
    free_flow = AequilibraeMatrix(index=ids)
    graph = project.road.build_graph("c", time, centroids=ids, skimming=[time])
    free_flow["time"] = np.array(graph.compute_skims().results.skims[time])
    carriers = {"depot_post": zones["households"], "depot_express": zones[["emp_retail", "emp_office"]].sum(axis=1)}
    sites = zones.index[zones["emp_industrial"] >= zones["emp_industrial"].quantile(0.75)]
    return synthesise_depots(pd.DataFrame(carriers), free_flow, number=dict.fromkeys(carriers, 1), sites=sites)


with Project.open(MODEL) as project:
    zones = project.tables.zones.data.set_index("zone_id").sort_index()
    households, persons = make_households(Path(sys.argv[1]) / "inputs" / "population", zones)
    for name, table in {"households": households, "persons": persons, "firms": make_firms(zones)}.items():
        table.to_csv(MODEL / "freight" / f"{name}.csv", index=False, lineterminator="\n")
    for carrier, depots in make_depots(project, zones).items():
        if carrier not in zones:
            what = str(carrier).removeprefix("depot_")
            project.tables.zones.fields.add(
                carrier, f"Zone of the {what} depot that serves the zone, made up", "INTEGER"
            )
        with project.db_connection as connection:
            rows = [(int(depot), int(zone)) for zone, depot in zip(depots.index, depots, strict=True)]
            connection.executemany(f"UPDATE zones SET {carrier} = ? WHERE zone_id = ?", rows)
