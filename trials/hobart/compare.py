"""Runs of the Hobart model beside each other: vehicle km by class and the fit to the counts

    python compare.py YEAR NAME=FOLDER ...

It uses the counts code of the model in work/model_copy, and only reads the runs.
"""

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "work/model_copy/notebooks"))
import counts  # noqa: E402
from aequilibrae.project.project import Project  # noqa: E402

CLASSES = ["car", "light", "heavy", "lcv", "mcv", "hcv"]


def roads(folder: Path):
    """The counted roads of a project, or of a scenario given by its folder"""
    if folder.parent.name == "scenarios":
        return counts.roads(folder.parents[1], folder.name)
    return counts.roads(folder)


def main() -> None:
    year = int(sys.argv[1])
    km, day, heavy, sites = {}, {}, {}, {}
    table = counts.read()
    for name, folder in (argument.split("=", 1) for argument in sys.argv[2:]):
        folder = Path(folder)
        with Project.open(folder) as project:
            metres = project.tables.links.data.set_index("link_id")["distance"]
        flows = 0
        for period in counts.HOURS:
            result = counts.last_result(folder, f"traffic_{period}")
            flows = flows + pd.DataFrame(
                {c: result[f"{c}_ab"].fillna(0) + result[f"{c}_ba"].fillna(0) for c in CLASSES}
            )
        km[name] = flows.mul(metres.reindex(flows.index), axis=0).sum() / 1e6
        matched = counts.matched_sites(roads(folder), table, year)
        volumes = counts.daily_volumes(folder, matched)
        inside = volumes[~volumes["model input"]]
        day[name] = counts.regression(inside)
        trucks = inside[inside["observed heavy"].notna()]
        heavy[name] = counts.regression(trucks.assign(model=trucks["model heavy"], observed=trucks["observed heavy"]))
        sites[name] = trucks.set_index("site")[["observed heavy", "model heavy"]]
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print("Vehicle km on the links, million a day\n", pd.DataFrame(km).round(3).to_string())
        print("All vehicles at the sites\n", pd.DataFrame(day).round(3).to_string())
        print("Heavy vehicles at the sites\n", pd.DataFrame(heavy).round(3).to_string())
        first = next(iter(sites.values()))["observed heavy"]
        both = pd.concat([first, *(s["model heavy"].rename(n) for n, s in sites.items())], axis=1)
        for low, high in ((0, 200), (200, 500), (500, 1000), (1000, 1e9)):
            part = both[(first >= low) & (first < high)]
            print(
                f"heavy, sites of {low:,.0f} to {high:,.0f} counted ({len(part)}):",
                (part.sum() / part["observed heavy"].sum()).round(2).to_dict(),
            )


if __name__ == "__main__":
    main()
