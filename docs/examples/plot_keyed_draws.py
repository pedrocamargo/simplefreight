# %% [raw]
# ---
# title: "What changes between two runs"
# description: "The same vehicles in every run: repeated runs, growth, other times, and replications to cut noise."
# categories: [Step by step]
# order: 2
# ---

# %% [markdown]
# Every random draw belongs to a vehicle ([keyed draws](../concepts/keyed-draws.qmd)). This example changes one thing
# at a time and looks at which vehicles notice.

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
    """The tours of a segment in the last run, by the vehicle: its base zone and its number there"""
    tours = model.tours
    return tours[tours.segment == segment].set_index(["base_zone_id", "number"])[["out_hour", "stops", "km"]]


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
# With 10% more vehicles for each job, those of the base stay as they were, and the new ones come on top:

# %%
rates = model.settings.segments["trades"]["vehicle_days"]
for column in rates:
    rates[column] *= 1.1
model.run()
grown = by_vehicle("trades")
print(f"{len(grown) - len(base)} new vehicles; those of the base unchanged: {grown.loc[base.index].equals(base)}")

for column in rates:
    rates[column] /= 1.1

# %% [markdown]
# ## Other travel times
#
# Midday trips take 10% longer. Tours change where a vehicle now prefers another zone, or finishes a stop earlier:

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
# Another seed is another day. The spread between seeds is the noise of a result, here the daily km of the rigid trucks,
# a small group. With ten `replications`, each vehicle is simulated ten times with a tenth of the weight:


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
