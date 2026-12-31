"""Time and memory of a day by size of the city, chain and number of threads, on the made-up region of the tests

    python benchmarks/speed.py             # about half an hour, on an idle computer
    python benchmarks/speed.py --smoke     # small cities, to try the script
    taskset -c 0-11 python benchmarks/speed.py    # on Linux, with some of the threads: those of the fast cores

Each case runs in a process of its own, once other programs use less than 10% of the CPU, or after two minutes. A time
is the median of five runs. Memory is the highest working set from the time that the skims are in, sampled every 10 ms.
The results go to docs/benchmarks/results.json, which the Performance page reads.
"""

import argparse
import json
import platform
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path
from statistics import median
from typing import Any

import numpy as np
import psutil
import yaml

sys.path.append(str(Path(__file__).parents[1] / "tests"))
from region import CLASSES, GIG, ON_DEMAND, PARCELS, RIDERS, SEGMENTS, set_skims, write_region

from simplefreight import FreightModel

ROOT = Path(__file__).parents[1]
ALL = (
    len(psutil.Process().cpu_affinity() or [0]) if hasattr(psutil.Process, "cpu_affinity") else psutil.cpu_count() or 1
)
GRIDS: dict[
    str, Any
] = {  # zones and firms: of the cities by size, of those with more firms in the same zones, and for the threads
    "full": {
        "size": [(500, 50_000), (1000, 100_000), (2000, 200_000), (4000, 400_000), (6000, 600_000), (8000, 800_000)],
        "firms": [(4000, 100_000), (4000, 200_000), (4000, 400_000), (4000, 800_000), (4000, 1_600_000)],
        "threads": (4000, 400_000),
    },
    "smoke": {"size": [(100, 5000), (200, 10_000)], "firms": [(200, 10_000), (200, 20_000)], "threads": (200, 10_000)},
}
RUNS = 5


class Memory:
    """The highest working set of this process from now on"""

    def __init__(self) -> None:
        self.top, self.process = 0, psutil.Process()
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        while True:
            self.top = max(self.top, self.process.memory_info().rss)
            time.sleep(0.01)


def seconds(function: Callable, *args, runs: int = RUNS) -> float:
    times = []
    for _ in range(runs):
        start = time.perf_counter()
        function(*args)
        times.append(time.perf_counter() - start)
    return median(times)


def measure(settings: Path, scratch: str) -> dict:
    start = time.perf_counter()
    model = FreightModel(settings)
    out = {"lists": time.perf_counter() - start}
    set_skims(model)
    memory, sections = Memory(), dict(model.settings.segments)
    # The name of each time: that of its chain, and on_demand for the gig workers who bring the orders
    chains = {name: "on_demand" if name == "riders" else section["chain"] for name, section in sections.items()}
    for name, section in sections.items():
        if section["chain"] == "on_demand":
            continue
        with_it = [section["works_for"], name] if "works_for" in section else [name]  # with what gig workers bring
        model.settings.segments = {of: sections[of] for of in with_it}
        out[chains[name]] = seconds(model.run)
    model.settings.segments = sections
    out["day"] = seconds(model.run)
    out["matrices"] = seconds(lambda: [model.trip_matrices(period.name) for period in model.periods])
    out["tables"] = seconds(model.write_outputs, scratch, runs=1)
    out["memory_gb"] = memory.top / 1e9
    tours = model.tours
    out |= {
        "vehicles": int((model.vehicles["tours"] > 0).sum()),
        "tours": len(tours),
        "stops": int(tours["stops"].sum()),
    }
    out["stops_by_chain"] = {chains[of]: int(n) for of, n in tours.groupby("segment")["stops"].sum().items()}
    zones, vehicles = model.zone_ids[::10].tolist(), list(model.settings.classes)
    model.settings.bans = {"tenth": {"zones": zones, "vehicles": vehicles, "fuel": "combustion"}}
    out["banned"] = seconds(model.run)
    return out


def case(folder: Path, threads: int, wait: float) -> dict:
    """In a process of its own, once the computer is idle or after `wait` seconds"""
    settings, waited = yaml.safe_load((folder / "settings.yml").read_text(encoding="utf-8")), time.monotonic()
    path = folder / f"settings_{threads}.yml"
    path.write_text(yaml.safe_dump(settings | {"threads": threads}, sort_keys=False), encoding="utf-8")
    while (busy := psutil.cpu_percent(interval=3)) > 10 and time.monotonic() - waited < wait:
        pass
    with tempfile.TemporaryDirectory() as scratch:
        child = [sys.executable, __file__, "--case", str(path), scratch]
        found = subprocess.run(child, check=True, stdout=subprocess.PIPE, text=True).stdout.splitlines()[-1]
    out = {"threads": threads, "cpu_before": busy} | json.loads(found, parse_float=lambda x: float(f"{float(x):.4g}"))
    print(out, flush=True)
    return out


def computer() -> dict:
    name = platform.processor()
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            name = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    elif (cpus := Path("/proc/cpuinfo")).exists():
        name = next(
            line.split(":")[1].strip() for line in cpus.read_text().splitlines() if line.startswith("model name")
        )
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout
    return {
        "Processor": name,
        "Threads used": f"{ALL} of {psutil.cpu_count()}",
        "Memory": f"{psutil.virtual_memory().total / 2**30:.0f} GB",
        "Operating system": platform.platform(),
        "Python and NumPy": f"{platform.python_version()} and {np.__version__}",
        "Commit": commit.strip(),
        "Date": date.today().isoformat(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/benchmarks/results.json")
    parser.add_argument("--case", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.case:
        print(json.dumps(measure(Path(args.case[0]), args.case[1])))
        return
    grid = GRIDS["smoke" if args.smoke else "full"]
    counts = [n for n in (1, 2, 4, 8, 16) if n < ALL]
    cases = []
    for zones, firms in dict.fromkeys(grid["size"] + grid["firms"]):
        with tempfile.TemporaryDirectory() as folder:
            workers = {"number": firms // 125, "time": -0.1}  # they bring a fifth of the parcels
            riders = RIDERS | {"workers": {"number": firms // 8, "time": -0.1}}
            cars = GIG | {"workers": workers}
            segments = SEGMENTS | {"parcels": PARCELS, "gig": cars, "meals": ON_DEMAND, "riders": riders}
            classes = CLASSES | {"car": {}, "moto": {}}
            write_region(Path(folder), zones, firms // zones, segments=segments, classes=classes)
            for threads in [ALL, *(counts if (zones, firms) == grid["threads"] else [])]:
                cases.append({"zones": zones, "firms": firms} | case(Path(folder), threads, 0 if args.smoke else 120))
    args.output.parent.mkdir(exist_ok=True)
    results = {"grid": grid, "computer": computer(), "cases": cases}
    args.output.write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
