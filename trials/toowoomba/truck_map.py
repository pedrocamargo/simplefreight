"""A map of the model's trucks a day on every road against the counts: `python truck_map.py` writes truck_map.html"""

import json

import compare
import numpy as np
import pandas as pd
import shapely
import trial
import truck_types

GRAVITY = trial.HERE / "runs/gravity_types"
SIMPLIFY = 4  # metres


def roads() -> pd.DataFrame:
    with compare.read_and_close(GRAVITY / "project_database.sqlite", spatial=True) as database:
        sql = "SELECT link_id, name, link_type, ST_AsBinary(ST_Transform(geometry, 7856)) AS shape FROM links"
        table = pd.read_sql(f"{sql} WHERE instr(modes, 'c') > 0", database, index_col="link_id")
    table["shape"] = shapely.from_wkb(table["shape"].to_numpy())
    table["name"] = table["name"].fillna("")
    return table[table.link_type != "centroid_connector"]


def count_sites() -> pd.DataFrame:
    sites = compare.counts.matched_sites(compare.counts.state_roads(trial.GRAVITY), compare.counts.census())
    with compare.read_and_close(trial.GRAVITY / "public_transport.sqlite") as database:
        by_link = "SELECT link, COUNT(DISTINCT trip_id) AS buses FROM trips JOIN pattern_mapping USING (pattern_id)"
        buses = pd.read_sql(f"{by_link} GROUP BY link", database, index_col="link").buses
    trucks = compare.counted_trucks().loc[sites.site].reset_index(drop=True)
    trucks["rigid"] = (trucks.rigid - truck_types.at_sites(buses, sites)).clip(lower=0)
    return sites.join(trucks)


def main() -> None:
    links, sites = roads(), count_sites()
    runs = {  # the trucks of a day by link
        "gravity": sum(compare.flows(trial.HERE / "runs/gravity_goods").values()),
        "tours": sum(compare.flows(trial.HERE / "runs/tours_goods").values()),
        "gravity, no goods jobs": sum(compare.flows(GRAVITY).values()),
        "today": pd.read_parquet(GRAVITY / "day_by_type.parquet"),
        "sparse areas": sum(compare.flows(trial.HERE / "runs/gravity_density").values()),
        "all changes": sum(compare.flows(trial.HERE / "runs/gravity_rural").values()),
    }
    volumes = {
        (run, kind): sum(day[f"{c}_tot"] for c in classes)
        for run, day in runs.items()
        for kind, classes in compare.TYPES.items()
    }
    west, south, *_ = shapely.total_bounds(links["shape"].to_numpy())
    lines, names = [], {}
    for link in links.itertuples():
        points = shapely.get_coordinates(link.shape.simplify(SIMPLIFY)) - (west, south)
        flows = [round(float(volumes[run, kind].get(link.Index, 0))) for run in runs for kind in compare.TYPES]
        name = names.setdefault(link.name, len(names))
        major = link.link_type in ("motorway", "trunk", "primary", "secondary")
        lines.append([name, int(major), flows, points.round().astype(int).ravel().tolist()])
    out = []
    for i, site in sites.iterrows():
        middle = [links["shape"][x].interpolate(0.5, normalized=True) for x in site.links]
        out.append(
            {
                "site": int(site.site),
                "road": site.road,
                "where": site.description,
                "input": bool(site["external input"]),
                "x": round(np.mean([p.x for p in middle]) - west),
                "y": round(np.mean([p.y for p in middle]) - south),
                "counted": [round(site[kind]) for kind in compare.TYPES],
                "model": [
                    round(truck_types.at_sites(volumes[run, kind], sites.loc[[i]])[0])
                    for run in runs
                    for kind in compare.TYPES
                ],
            }
        )
    data = json.dumps({"names": list(names), "lines": lines, "sites": out}, allow_nan=False, separators=(",", ":"))
    page = (trial.HERE / "truck_map_template.html").read_text(encoding="utf8")
    (trial.HERE / "truck_map.html").write_text(page.replace("__DATA__", data.replace("</", "<\\/")), encoding="utf8")
    table = pd.DataFrame(out)
    print(len(lines), "roads,", len(out), "sites,", round(len(data) / 1e6, 1), "MB")
    for r, run in enumerate(runs):
        check = table[~table.input]
        for k, kind in enumerate(compare.TYPES):
            model, counted = check.model.str[2 * r + k].sum(), check.counted.str[k].sum()
            print(f"{run:22s} {kind:12s} model {model:6d} counted {counted:6d} ratio {model / counted:.2f}")


if __name__ == "__main__":
    main()
