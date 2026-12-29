"""The other large cases of the screen: does the share of a zone that lies on the far side of a count, moved to a street
there, bring the model nearer to the counts?

python fix/cases.py    # in trials/toowoomba: the trips and road times of the model's saved run, shortest paths
"""

import dataclasses

import numpy as np
import pandas as pd
from evaluate import CLASSES, RUN, demand, evaluate, model_flows, sites_and_counts

# site, zone: node of a street on the side of the count that holds no trips of the zone, and the share of the zone's
# land there. The streets are those of the network; see FIX.md for what stands on that land
CASES = {
    (37798, 211): (102363, 0.30),
    (37798, 254): (112158, 0.33),
    (32078, 337): (115165, 0.40),
    (37732, 62): (103844, 0.47),
    (32645, 283): (115548, 0.37),
    (30003, 180): (124741, 0.50),
    (30071, 61): (101915, 0.39),
    (31379, 64): (105295, 0.57),
    (32661, 39): (107834, 0.43),
    (32014, 284): (115545, 0.30),  # Carrington Road west of the count, as in connectors.py split
}


def main() -> None:
    from aequilibrae.project.project import Project
    from run.config import read_assignment
    from run.road import RoadNetwork

    sites, saved, trips = sites_and_counts(), model_flows(), demand()
    settings = read_assignment(RUN / "demand_model/assignment.yml")
    ids = trips.pop("ids")
    volumes = {name: {kind: 0.0 for kind in CLASSES} for name in ["before", *CASES]}
    with Project.open(RUN) as project:
        road = RoadNetwork(project, settings["road"], ids, settings["vehicles"]["classes"])
        links = road.network.links
        first, start = int(links.link_id.max()) + 1, int(links[["a_node", "b_node"]].max().max()) + 1
        connector = links[links.link_type == "centroid_connector"].iloc[[0]]
        extra = [
            connector.assign(link_id=first + k, a_node=start + k, b_node=node, direction=0)
            for k, (node, _) in enumerate(CASES.values())
        ]
        links = pd.concat([links, *extra], ignore_index=True)
        every = np.r_[ids, start + np.arange(len(CASES))]
        at_site = {f"s{k}": links.link_id.isin(site).astype(float) for k, site in enumerate(sites.links)}
        for period, flows in saved.items():
            for kind, (_, of_class) in CLASSES.items():
                _, toll, value_of_time = road.classes[of_class]
                cost = {
                    f"cost_{way}": links.link_id.map(flows[f"Congested_Time_{way.upper()}"]).fillna(0.1)
                    + links[toll].fillna(0) / value_of_time
                    for way in ("ab", "ba")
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
                base = np.pad(trips[period][kind], (0, len(CASES)))
                volumes["before"][kind] += np.tensordot(passes, base, 2)
                for k, ((site, zone), (_, share)) in enumerate(CASES.items()):
                    moved, at, new = base.copy(), list(ids).index(zone), len(ids) + k
                    moved[new], moved[at] = share * moved[at], (1 - share) * moved[at]
                    moved[:, new], moved[:, at] = share * moved[:, at], (1 - share) * moved[:, at]
                    volumes[site, zone][kind] += np.tensordot(passes, moved, 2)

    before = evaluate(sites, volumes["before"])
    print("Before, all sites:\n", before.round(3).to_string())
    for (site, zone), (node, share) in CASES.items():
        after = evaluate(sites, volumes[site, zone])
        k = list(sites.site).index(site)
        print(f"\nzone {zone}, site {site}: {share:.0%} to node {node}")
        for kind in CLASSES:
            count = sites[kind].iloc[k]
            moved = np.abs(volumes[site, zone][kind] - volumes["before"][kind]) / sites[kind].to_numpy()
            others = ", ".join(
                f"{sites.site[j]} {volumes['before'][kind][j] / sites[kind][j]:.2f}>"
                f"{volumes[site, zone][kind][j] / sites[kind][j]:.2f}"
                for j in np.argsort(moved)[::-1][:4]
                if j != k and moved[j] > 0.03
            )
            print(
                f"  {kind}: at the site {volumes['before'][kind][k] / count:.2f} > "
                f"{volumes[site, zone][kind][k] / count:.2f}; RMSE {before.RMSE[kind]:,.0f} > {after.RMSE[kind]:,.0f}; "
                f"also {others}"
            )


if __name__ == "__main__":
    main()
