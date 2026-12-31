# %% [raw]
# ---
# title: "What changes between two runs"
# description: "Stable vehicle draws across runs: repeatability, growth, travel-time shifts, and replications."
# categories: [Step by step]
# order: 2
# ---

# %% [markdown]
# Every random draw is keyed to a firm, vehicle or household ([keyed draws](../concepts/keyed-draws.qmd)). Each step
# below changes one input and checks which vehicles react.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()


def by_vehicle(segment: str) -> pd.DataFrame:
    """The tours of a segment in the last run, by the vehicle: its firm and its number there"""
    tours = model.tours.join(model.vehicles.number, on="vehicle_id")
    return tours[tours.segment == segment].set_index(["firm_id", "number"])[["out_hour", "stops", "km"]]


base = by_vehicle("trades")
len(base)

# %% [markdown]
# ## The same run again

# %%
model.run()
by_vehicle("trades").equals(base)

# %% [markdown]
# ## Growth
#
# Raising `goes_out` by 10% keeps every base-run van identical and adds the extra vans on top:

# %%
goes_out = model.settings.segments["trades"]["goes_out"]
for industry in goes_out:
    goes_out[industry] *= 1.1
model.run()
grown = by_vehicle("trades")
print(f"{len(grown) - len(base)} more vans; those of the base unchanged: {grown.loc[base.index].equals(base)}")

for industry in goes_out:
    goes_out[industry] /= 1.1

# %% [markdown]
# ## More electric vehicles
#
# Doubling the electric share keeps every previously electric vehicle electric and converts roughly as many more:

# %%
electric = model.vehicles.electric
model.settings.classes["lcv"]["electric"] *= 2
model.run()
more = model.vehicles.electric
print(f"{electric.sum()} electric before, {more.sum()} after, {(electric & more).sum()} of them in both")

model.settings.classes["lcv"]["electric"] /= 2

# %% [markdown]
# ## Other travel times
#
# With midday trips 10% slower, tours change only where a vehicle picks another zone or ends a stop earlier:

# %%
time, distance = model.skims.road("lcv", "midday")
slower = AequilibraeMatrix(index=model.zone_ids)
slower.update({"time": 1.1 * time.astype(np.float64), "distance": distance.astype(np.float64)})
model.skims.set_road("midday", slower)
model.run()
delayed = by_vehicle("trades")
same_stops = delayed.km == base.km
print(f"{1 - same_stops.mean():.1%} of the trades vehicles made other stops")
print(f"The km of all of them changed by {delayed.km.sum() / base.km.sum() - 1:+.1%}")

# %% [markdown]
# ## Another seed, and replications
#
# Changing `seed` simulates another day; spread across seeds measures simulation noise (shown here for Mount Isa's small
# rigid-truck fleet). Setting `replications: 10` simulates ten days and weights each row by 0.1:


# %%
def spread(replications: int) -> list[float]:
    """The km of the deliveries with each of 20 seeds"""
    model.settings.replications = replications
    found = []
    for seed in range(1, 21):
        model.settings.seed = seed
        model.run()
        found.append(model.totals().km["deliveries"])
    return found


km = {f"{n} replication{'s' if n > 1 else ''}": spread(n) for n in (1, 10)}
fig, ax = plt.subplots(figsize=(8, 2.4), layout="constrained")
for row, values in enumerate(km.values()):
    ax.scatter(values, np.full(len(values), row), color="#f47230", alpha=0.6, edgecolor="white", s=60)
    ax.plot([np.mean(values)] * 2, [row - 0.25, row + 0.25], color="#16191d", linewidth=2)
ax.set(yticks=range(len(km)), yticklabels=km, ylim=(-0.6, 1.6), xlabel="Km of the deliveries in a day, a dot per seed")
ax.spines[["top", "right"]].set_visible(False)
{name: f"mean {np.mean(values):.0f} km, standard deviation {np.std(values):.1f}" for name, values in km.items()}
