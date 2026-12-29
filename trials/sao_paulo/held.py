"""Do São Paulo's tours fit its truck counts better with the stops of each zone held to its size?

python run.py held; python held.py load PERIOD    # once for each period, then:
python held.py compare

On paths that avoid small roads (`check.py`, avoid=1), which fit the counts better.
"""

import sys

import check
import numpy as np
import openmatrix as omx
import pandas as pd

of_model = check.demand


def demand(period: str, name: str, ids: np.ndarray) -> dict[str, np.ndarray]:
    out = of_model(period, name, ids)
    del out["planned"]
    out["held"] = np.zeros((len(ids),) * 2)
    with omx.open_file(str(check.WORK / f"held_{period}.omx")) as file:
        at = pd.Index(ids).get_indexer(list(file.mapping("main_index")))
        out["held"][np.ix_(at, at)] = np.array(file[name])
    return out


if __name__ == "__main__":
    check.PARTS, check.demand = ("external", "gravity", "sequential", "held"), demand
    check.volume_files = lambda way, strength: "loaded_held"
    if sys.argv[1] == "load":
        check.load(sys.argv[2:], "avoid", 1.0)
    else:
        check.local("loaded_held")
