from pathlib import Path

import pandas as pd


def key(w):
    x = next(iter(Path(w, "output").glob("*expanded_household_ids*")))
    s = pd.read_csv(Path(w, "data/firms.csv"))
    return (
        pd.read_csv(x)
        .merge(s, left_on="hh_id", right_on="firm")
        .sort_values("jobs")
        .groupby(["ind", "TAZ"])
        .jobs.agg(tuple)
    )


a, b = key("work/ps_abc_free_5_1000"), key("work/ps_abc_free_5_1000_bump")
i = a.index.union(b.index)
a, b = a.reindex(i), b.reindex(i)
print("PopulationSim: zone-industries changed", int((a != b).sum()), "of", len(i))
