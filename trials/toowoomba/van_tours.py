"""Service vans of Toowoomba with the values estimated from Chicago's household survey instead of the made-up ones

python van_tours.py   # after ../surveys/work_tours.py toowoomba and chicago

Toowoomba's own survey, which gave none of the values, is the check. All are scaled to the same km, that of the made-up
ones, so what differs is how they are driven. Of the survey, the tours inside the study area on the times of
the model. Jobs in offices got a weight of 0 from vans in Chicago.
"""

import sys

import numpy as np
import pandas as pd
import trial
import yaml
from aequilibrae.matrix import AequilibraeMatrix

sys.path.insert(0, "../surveys")

FOLDER = trial.HERE / "runs/tours_goods/freight"
CHICAGO = {  # ../surveys/estimate.py chicago: vans and pickups, and trades by any vehicle
    "services": {
        "size": {"households": 1, "emp_industrial": 0.92, "emp_retail": 1.06, "emp_service": 0.88},
        "time": -0.085, "time_to_end": -0.030, "go_on": {"constant": 0.39, "hours": -0.235},
    },
    "trades": {
        "size": {"households": 1, "emp_industrial": 0.97, "emp_retail": 1.85, "emp_service": 0.56, "emp_office": 0.05},
        "time": -0.095, "time_to_end": -0.009, "go_on": {"constant": 1.32, "hours": -0.277},
    },
}  # fmt: skip
# from the table of work_tours.py: vans and pickups, and trades by van, with the median minutes at a stop
START = {
    4: 0.03,
    5: 0.03,
    6: 0.21,
    7: 0.15,
    8: 0.15,
    9: 0.08,
    10: 0.10,
    11: 0.04,
    12: 0.06,
    13: 0.04,
    14: 0.02,
    15: 0.04,
    18: 0.05,
}
STOP_MINUTES = {"median stop": {"services": 70, "trades": 60}, "mean stop": {"services": 170, "trades": 200}}


def settings(stop: str) -> dict:
    made_up = yaml.safe_load((FOLDER / "calibrated.yml").read_text(encoding="utf-8"))
    made_up["segments"] = {name: made_up["segments"][name] for name in CHICAGO}
    for name, values in CHICAGO.items() if stop in STOP_MINUTES else ():
        segment = made_up["segments"][name]
        segment["next_stop"] |= {key: values[key] for key in ("size", "time", "time_to_end")}
        segment |= {"go_on": values["go_on"], "start_hours": START, "stop_minutes": STOP_MINUTES[stop][name]}
    return made_up


def main() -> None:
    free_flow, rows, km = AequilibraeMatrix.from_omx(FOLDER / "free_flow.omx"), [], None
    for name in ("made up", *STOP_MINUTES):
        path = FOLDER / f"van_tours_{name.replace(' ', '_')}.yml"
        path.write_text(yaml.safe_dump(settings(name), sort_keys=False), encoding="utf-8")
        freight = trial.with_skims(path, free_flow)
        freight.run()
        if km is None:
            km = freight.totals().km
        else:
            targets = pd.DataFrame({"measure": "km", "group": km.index, "target": km.to_numpy()})
            freight.calibrate(targets)
            freight.write_settings(path)
        tours, trips = freight.tours, freight.trips
        for segment, of in tours.groupby("segment", observed=True):
            mine = trips[trips.tour_id.isin(of.tour_id)]
            rows.append(
                {"values": name, "group": segment, "vehicle-days": of.weight.sum(), "trips": mine.weight.sum(),
                 "stops a tour": np.average(of.stops, weights=of.weight),
                  "one stop": np.average(of.stops == 1, weights=of.weight),
                  "minutes a trip": mine.minutes.median(),
                 "mean": mine.minutes.mean(), "km a trip": mine.km.median(), "km a tour": of.km.median(),
                 "start": of.start_time.median()}
            )  # fmt: skip
    from estimate import region

    survey, minutes, zones, _ = region("toowoomba", pd.read_parquet("../surveys/work/toowoomba.parquet"))
    inside = (survey.from_zone.isin(zones.index) & survey.zone.isin(zones.index)).groupby(survey.tour).transform("all")
    survey = survey[inside & survey.closed]
    at = (zones.index.get_indexer(survey.from_zone), zones.index.get_indexer(survey.zone))
    survey = survey.assign(modelled=minutes[at])
    van = survey.groupby("tour").vehicle.transform("first").isin(["van", "pickup"])
    for name, at in (("vans and utes", van), ("trades", survey.trade == "trades"), ("all", van | True)):
        here = survey[at]
        tours, first = here.groupby("tour"), here[here["rank"] == 0]
        visits = tours.place.agg(lambda place: (place == "visit").sum())
        rows.append(
            {"values": "Toowoomba's survey", "group": name, "vehicle-days": len(tours), "trips": len(here),
             "stops a tour": visits.mean(), "one stop": (visits == 1).mean(), "minutes a trip": here.modelled.median(),
             "mean": here.modelled.mean(), "km a trip": here.km.median(), "km a tour": tours.km.sum().median(),
             "start": first.leaves.median() / 60}
        )  # fmt: skip
    print(pd.DataFrame(rows).round(2).to_string(index=False))


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
