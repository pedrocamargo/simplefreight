"""Simulates the goods vehicles of São Paulo with settings.yml, on the road times of the model's saved run

python run.py sequential    # calibrates the stops and the km a trip to targets.csv, and writes calibrated.yml
python run.py planned
python run.py held    # as sequential, with the stops of each zone held to its part of the sizes of next_stop

They write their tours and trips to demand_results/.
"""

import sys
import time
from pathlib import Path

import numpy as np
import openmatrix as omx
import pandas as pd
import yaml
from aequilibrae.matrix import AequilibraeMatrix
from zones import MODEL, WORK

from simplefreight import FreightModel

HERE = Path(__file__).parent


def skims(period: str, zones: np.ndarray) -> AequilibraeMatrix:
    """Times and distances of the model's last iteration, between zones"""
    out = AequilibraeMatrix(index=zones)
    with omx.open_file(str(MODEL / f"project/matrices/skims_road_{period}_iter03.omx")) as file:
        at = file.mapping("main_index")
        at = [at[zone] for zone in zones]
        if at != list(range(len(zones))):
            raise ValueError("the zones aren't the first of the skims")
        for name in ("time", "distance"):
            out[name] = np.array(file[name][: len(zones), : len(zones)], np.float64)
    return out


def model(settings: Path) -> FreightModel:
    freight = FreightModel(settings)
    freight.skims.set_free_flow(skims("night", freight.zone_ids))  # only planned tours use them: there are none
    for period in freight.periods:
        freight.skims.set_road(period.name, skims(period.name, freight.zone_ids))
    return freight


def planned() -> Path:
    """The same goods as delivery tours: the stops of a zone's firms, chosen from the zone, and then joined into tours

    The survey's destinations are seen from the firm, so its coefficient of time is used whole. Nothing is calibrated:
    the km of the tours can be compared with those stated.
    """
    settings = yaml.safe_load((HERE / "settings.yml").read_text(encoding="utf-8"))
    stops = pd.read_csv(HERE / "targets.csv").query("measure == 'stops_per_tour'").set_index("group").target
    for name, section in settings["segments"].items():
        rates, choice = section.pop("vehicle_days"), section["next_stop"]
        del section["go_on"]
        section["tour"] = "planned"
        section["stops"] = {column: round(rate * float(stops[name]), 5) for column, rate in rates.items()}
        section["next_stop"] = {"size": choice["size"], "time": round(choice["time"] + choice["time_to_end"], 4)}
        section |= {"max_stops": round(float(stops[name])), "max_hours": 12}
    path = HERE / "planned.yml"
    text = yaml.safe_dump(settings, sort_keys=False, allow_unicode=True, width=120, default_flow_style=None)
    path.write_text("# Written by run.py from settings.yml\n" + text, encoding="utf-8")
    return path


if __name__ == "__main__":
    kind = sys.argv[1]
    freight = model(planned() if kind == "planned" else HERE / "settings.yml")
    if kind != "planned":
        report = freight.calibrate(HERE / "targets.csv", zone_stops=kind == "held")
        print(report.round(3).to_string(index=False))
    if kind == "sequential":
        freight.write_settings(HERE / "calibrated.yml")
    start = time.perf_counter()
    freight.run()
    print(f"{time.perf_counter() - start:.1f} s")
    print(freight.totals().round(2).to_string())
    freight.write_outputs(HERE / f"demand_results/{kind}", summary=True)
    for period in freight.periods:  # for check.py
        freight.trip_matrices(period.name).save_as_omx(WORK / f"{kind}_{period.name}.omx", mode="w")
