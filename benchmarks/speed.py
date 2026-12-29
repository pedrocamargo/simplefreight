"""Time and peak memory of a run of a made-up city: python benchmarks/speed.py [zones] [vehicle-days] [threads]"""

import copy
import sys
import tempfile
import time
from pathlib import Path

import psutil

sys.path.append(str(Path(__file__).parents[1] / "tests"))
from region import SEGMENTS, set_skims, write_region

from simplefreight import FreightModel

given = [int(value) for value in sys.argv[1:]]
n_zones, vehicle_days, threads = (*given, *(4_000, 500_000, 0)[len(given) :])


def gigabytes() -> float:
    return psutil.Process().memory_info().peak_wset / 1e9


with tempfile.TemporaryDirectory() as folder:
    segments = copy.deepcopy(SEGMENTS)
    model = FreightModel(write_region(Path(folder), n_zones, threads=threads, segments=segments))
    # Four in five vehicles are of the sequential segment; planned tours of the region have some 12 stops
    jobs, depots = (model._zones.size({column: 1}).sum() for column in ("jobs", "depots"))
    model.settings.segments["trades"]["vehicle_days"]["jobs"] = 0.8 * vehicle_days / jobs
    model.settings.segments["deliveries"]["stops"]["depots"] = 0.2 * vehicle_days * 12 / depots
    set_skims(model)
    print(f"{n_zones} zones: skims set, peak memory {gigabytes():.2f} GB")
    sections = model.settings.segments
    for names in (["trades"], ["deliveries"], list(sections)):
        model.settings.segments = {name: sections[name] for name in names}
        start = time.perf_counter()
        model.run()
        seconds = time.perf_counter() - start
        print(f"{' and '.join(names)}: {seconds:.2f} s, peak memory {gigabytes():.2f} GB")
        print(model.totals().round(2).to_string())
    start = time.perf_counter()
    for period in model.periods:
        model.trip_matrices(period.name)
    print(f"matrices: {time.perf_counter() - start:.2f} s, peak memory {gigabytes():.2f} GB")
