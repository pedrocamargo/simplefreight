"""Do the connectors put a zone's trips on the wrong side of a count? On the trips and road times of runs/gravity_types

python connectors.py sides    # every count: zones it cuts, by the share of their land and of their trips on one side
python connectors.py split    # zone 284 with a part of its trips from Carrington Road, just west of the count there

A zone's land says where its trips could start, not where they do: its businesses may all be on one side. So it is for
zone 284: its west is a housing estate that doesn't reach Carrington Road (fix/FIX.md): `split` shows what isn't there.
"""

import dataclasses
import sys

import compare
import numpy as np
import openmatrix as omx
import pandas as pd
import shapely
import trial
import truck_types
from aequilibrae.project.project import Project

RUN = trial.HERE / "runs/gravity_types"
KINDS = {  # classes, the one whose toll and value of time choose the path, and the count
    "light": (["car", "light", "lcv"], "car", "observed light"),
    "rigid": (["mcv", "external_rigid"], "mcv", "rigid"),
}
ZONE, WEST_OF_COUNT = 284, 115545  # and a node of Carrington Road
SHARES = (0, 0.2, 0.3, 0.4)  # of the zone; 0.3 to 0.4 of its land is west of the count


def layer(database, table: str, fields: str, where: str = "1") -> pd.DataFrame:
    sql = f"SELECT {fields}, ST_AsBinary(ST_Transform(geometry, 7856)) AS shape FROM {table} WHERE {where}"
    found = pd.read_sql(sql, database)
    found["shape"] = shapely.from_wkb(found["shape"].to_numpy())
    return found.set_index(found.columns[0])


def sides() -> None:
    with compare.read_and_close(RUN / "project_database.sqlite", spatial=True) as database:
        links = layer(database, "links", "link_id, a_node, b_node, link_type", "instr(modes, 'c') > 0")
        nodes, zones = layer(database, "nodes", "node_id"), layer(database, "zones", "zone_id")
    sites, day, rows = truck_types.independent_sites(), sum(compare.flows(RUN).values()), []
    connectors = links[links.link_type == "centroid_connector"].join(day[[c for c in day if c.endswith("_tot")]])
    for site in sites.itertuples():
        road = links["shape"][site.links[0]]
        middle = road.length / 2
        at, before, after = (
            np.array(road.interpolate(m).coords[0]) for m in (middle, max(0, middle - 40), middle + 40)
        )
        along = (after - before) / np.linalg.norm(after - before)
        across = np.array([-along[1], along[0]])
        corners = [across, across + along, along - across, -across]
        ahead = shapely.Polygon([at + 30_000 * corner for corner in corners])
        for zone, shape in zones["shape"][shapely.distance(zones["shape"], shapely.Point(at)) < 60].items():
            own = connectors[connectors.a_node.eq(zone) | connectors.b_node.eq(zone)]
            ends = nodes["shape"][own.b_node.where(own.a_node.eq(zone), own.a_node)]
            is_ahead = np.array([(np.array(end.coords[0]) - at) @ along > 0 for end in ends])
            row = {"site": site.site, "road": site.road, "zone": zone}
            row["land"] = shape.intersection(ahead).area / shape.area
            for kind, (classes, *_) in KINDS.items():
                trips = sum(own[f"{c}_tot"] for c in classes).fillna(0).to_numpy()
                row[kind] = trips[is_ahead].sum() / max(trips.sum(), 1)
                row[f"{kind} trips to move"] = abs(row[kind] - row["land"]) * trips.sum()
            rows.append(row)
    table = pd.DataFrame(rows).sort_values("rigid trips to move", ascending=False)
    print(len(table), "zones cut by", table.site.nunique(), "counts\n", table.head(20).round(2).to_string(index=False))


def split() -> None:
    sys.path.insert(0, str(RUN))
    from run.config import read_assignment
    from run.road import RoadNetwork

    sites, flows = truck_types.independent_sites(), compare.flows(RUN)
    settings = read_assignment(RUN / "demand_model/assignment.yml")
    volumes = {(kind, share): np.zeros(len(sites)) for kind in KINDS for share in SHARES}
    with Project.open(RUN) as project:
        with omx.open_file(str(RUN / f"matrices/demand_midday_{compare.last_iteration(RUN)}.omx")) as file:
            ids = np.array(list(file.mapping("main_index")), np.int64)
        road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
        links, start = road.network.links, int(road.network.links[["a_node", "b_node"]].max().max()) + 1
        connector = links[links.link_type == "centroid_connector"].iloc[[0]]
        changes = {"link_id": links.link_id.max() + 1, "a_node": start, "b_node": WEST_OF_COUNT, "direction": 0}
        links = pd.concat([links, connector.assign(**changes)], ignore_index=True)
        at_site = {f"s{k}": links.link_id.isin(site).astype(float) for k, site in enumerate(sites.links)}
        every, zone = np.append(ids, start), list(ids).index(ZONE)
        for period, volume in flows.items():
            with omx.open_file(str(RUN / f"matrices/demand_{period}_{compare.last_iteration(RUN)}.omx")) as file:
                demand = {kind: sum(np.array(file[c]) for c in classes) for kind, (classes, *_) in KINDS.items()}
            for kind, (_, of_class, _) in KINDS.items():
                _, toll, value_of_time = road.classes[of_class]
                cost = {
                    f"cost_{way.lower()}": links.link_id.map(volume[f"Congested_Time_{way}"]).fillna(0.1)
                    + links[toll].fillna(0) / value_of_time
                    for way in ("AB", "BA")
                }
                network = dataclasses.replace(road.network, links=links.assign(**cost, **at_site), centroids=every)
                graph = network.build_graph(
                    settings["road"]["mode"],
                    "cost",
                    skimming=list(at_site),
                    compact=True,
                    remove_dead_ends=True,
                    block_centroid_flows=road.block_centroids,
                )
                skims = graph.compute_skims().results.skims
                order = pd.Index(np.asarray(skims.index, np.int64)).get_indexer(every)
                passes = np.stack([np.asarray(skims[s], np.float32)[np.ix_(order, order)] for s in at_site])
                for share in SHARES:
                    trips = np.pad(demand[kind], (0, 1))
                    trips[-1], trips[zone] = share * trips[zone], (1 - share) * trips[zone]
                    trips[:, -1], trips[:, zone] = share * trips[:, zone], (1 - share) * trips[:, zone]
                    volumes[kind, share] += np.tensordot(passes, trips, 2)
    for (kind, share), volume in volumes.items():
        count = sites[KINDS[kind][2]].to_numpy(float)
        rmse, at = np.sqrt(((volume - count) ** 2).mean()), pd.Series(volume / count, sites.site)
        near = {site: float(at[site].round(2)) for site in (32014, 32078, 32074, 30075, 30074, 30071)}
        print(f"{kind} {share:.0%} from the west: RMSE {rmse:,.0f}, model / count {near}")


if __name__ == "__main__":
    {"sides": sides, "split": split}[sys.argv[1]]()
