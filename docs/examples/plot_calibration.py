# %% [raw]
# ---
# title: "Calibrating to totals"
# description: "Targets for vehicles, stops, trip lengths and the hours of the day, and stops held to zone sizes."
# categories: [Calibration]
# order: 1
# ---

# %% [markdown]
# [`calibrate`](`simplefreight.FreightModel.calibrate`) runs the model and changes its settings until it meets
# [targets](../files/calibration-targets.qmd). The targets here are as made up as the model.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()  # with its skims
trades = model.settings.segments["trades"]
first = {
    "vehicle_days": dict(trades["vehicle_days"]),
    "go_on": dict(trades["go_on"]),
    "next_stop": dict(trades["next_stop"]),
}

# %%
targets = pd.read_csv(root / "freight" / "targets.csv")
targets

# %%
report = model.calibrate(targets)
report[["measure", "group", "target", "initial", "final"]].round(2)

# %% [markdown]
# Each target moved one setting. Those of the trades vehicles, before and after:

# %%
after = {key: trades[key] for key in first}
flat = {
    name: {f"{key}.{k}": v for key, part in values.items() for k, v in part.items() if k != "size"}
    for name, values in {"before": first, "after": after}.items()
}
pd.DataFrame(flat).round(3)

# %% [markdown]
# ## The profile of the day
#
# `km_share` targets give the part of the day's km in each period, as hourly counts do. They move the start hours, and
# only those that have a share, so the deliveries get a small one in every hour from 3:00 to 18:00 first. A small town
# has few trucks, so 50 `replications` keep chance out of their shares.

# %%
model.settings.replications = 50
hours = model.settings.segments["deliveries"]["start_hours"]
for hour in range(3, 19):
    hours.setdefault(hour, 0.02)
model.run()
profile = {
    "early": 0.05,
    "am1": 0.10,
    "am2": 0.15,
    "am3": 0.15,
    "midday": 0.40,
    "pm1": 0.05,
    "pm2": 0.08,
    "night": 0.02,
}
shares = pd.DataFrame({"measure": "km_share", "group": "rigid", "period": profile.keys(), "target": profile.values()})
report = model.calibrate(shares)

fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
x = np.arange(len(report))
ax.bar(x - 0.27, report.initial, 0.26, label="before", color="#939faa")
ax.bar(x, report.final, 0.26, label="after", color="#f47230")
ax.bar(x + 0.27, report.target, 0.26, label="target", color="#16191d")
ax.set(xticks=x, xticklabels=report.period, ylabel="Share of the km of rigid trucks")
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## Stops held to the size of the zones
#
# If the size of `next_stop` stands for a total, such as the deliveries that a zone's shops take, each zone should get
# its part of them. Without help, zones near the depots get more. `zone_stops=True` adds a
# [weight per zone](../concepts/calibration.qmd#zone-stops).

# %%
size = model.settings.segments["deliveries"]["next_stop"]["size"]
with Project.open(root) as project:
    table = project.tables.zones.data.set_index("zone_id").sort_index()
part = sum(weight * table[column] for column, weight in size.items())
part /= part.sum()


def stops_by_zone() -> pd.Series:
    """The part of the stops of the deliveries that each zone gets"""
    tours, trips = model.tours.set_index("tour_id"), model.trips
    trips = trips[(trips.segment == "deliveries") & (trips.trip_id <= trips.tour_id.map(tours.stops))]
    return trips.destination_id.value_counts(normalize=True).reindex(part.index, fill_value=0)


model.run()
free = stops_by_zone()
report = model.calibrate(zone_stops=True)
held = stops_by_zone()
print(
    f"Stops in the wrong zone: {(free - part).abs().sum() / 2:.1%} before and {(held - part).abs().sum() / 2:.1%} after"
)

# %%
fig, ax = plt.subplots(figsize=(5, 5), layout="constrained")
ax.axline((0, 0), slope=1, color="#ddddd8", zorder=0)
ax.scatter(part, free, color="#939faa", edgecolor="white", s=50, label="before")
ax.scatter(part, held, color="#f47230", edgecolor="white", s=50, label="with a weight per zone")
ax.set(
    xlabel="The zone's part of the size",
    ylabel="Its part of the stops",
    xscale="log",
    yscale="log",
    xlim=(1e-3, 1),
    ylim=(1e-3, 1),
)
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# The weights go in the zone table, under the names that the settings now have:

# %%
report.attrs["zones"].describe().round(2)

# %% [markdown]
# ```python
# model.write_settings("freight/calibrated.yml")
# ```
