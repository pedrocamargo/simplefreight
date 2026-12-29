"""All the changes that the trials support for the Toowoomba model, in one full run

python candidate.py; python trial.py run gravity_rural
python density.py compare gravity gravity_types gravity_goods gravity_density gravity_rural

A copy of runs/gravity_density, which has trucks by type, outside articulated trucks that go to goods jobs, and more
rigid trucks where few people live or work, with the highway correction of roads.py: trunk and primary roads of 90 km/h
and more had the delay of streets with signals, and get that of motorways at the same free-flow time.
"""

import trial
from aequilibrae.project.project import Project

COPY = trial.HERE / "runs/gravity_rural"


def main() -> None:
    trial.copy_inputs(trial.HERE / "runs/gravity_density", COPY)
    with Project.open(COPY) as project:
        links = project.tables.links.data
        fast = links[["speed_ab", "speed_ba"]].min(axis=1) >= 90
        rural = links[fast & links.link_type.isin(["trunk", "primary"])]
        for link in rural.itertuples():
            project.tables.links.update(link.link_id, link_type="motorway", free_flow_time=link.free_flow_time / 0.85)
    print(len(rural), "links,", round(rural["distance"].sum() / 1000), "km")


if __name__ == "__main__":
    main()
