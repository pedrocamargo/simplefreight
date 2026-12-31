# %% [raw]
# ---
# title: "Calibrating to totals"
# description: "Targets for vehicles, stops, trips and hours, by industry and size, and stops held to zone totals."
# categories: [Calibration]
# order: 1
# ---

# %% [markdown]
# [`calibrate`](`simplefreight.FreightModel.calibrate`) adjusts settings iteratively until the model meets
# [targets](../files/calibration-targets.qmd). Both the model and targets here are made up.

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
vans, trades = model.settings.classes["lcv"], model.settings.segments["trades"]


def values() -> pd.Series:
    """The settings that the targets of vans and trades may move"""
    return pd.Series(
        {f"lcv.vehicles.{name}": level for name, level in vans["vehicles"].items()}
        | {f"trades.goes_out.{name}": share for name, share in trades["goes_out"].items()}
        | {f"trades.go_on.{name}": value for name, value in trades["go_on"].items()}
        | {f"trades.customers.{name}": trades["customers"][name] for name in ("time", "time_to_end", "charge")}
    )


first = values()

# %%
targets = pd.read_csv(root / "freight" / "targets.csv")
targets

# %%
report = model.calibrate(targets)
report[["measure", "group", "target", "initial", "final"]].round(2)

# %% [markdown]
# Each target adjusts one group of settings. Van and `trades` parameters before and after:

# %%
pd.DataFrame({"before": first, "after": values()}).round(3)

# %% [markdown]
# ## The profile of the day
#
# `km_share` targets match each period's share of daily km by adjusting non-zero `start_hours`. Seeding every hour from
# 3:00 to 18:00 with a small share lets calibration shift departures across the day, and 50 `replications` damp noise
# from Mount Isa's small truck fleet.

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
# ## By industry and size
#
# Surveys often report van fleets by industry and deliveries by firm size. An
# [industry target](../concepts/calibration.qmd#industries) adjusts that industry's rate, while size-band targets
# adjust `jobs_power`. Here the bands are 1–4, 5–19 and 20+ jobs:

# %%
detailed = pd.DataFrame(
    [
        ("vehicles", "lcv", "industrial", None, 290),
        ("vehicles", "lcv", "service", None, 180),
        ("vehicles", "lcv", None, None, 600),
        ("stops", "deliveries", "retail", 1, 90),
        ("stops", "deliveries", "retail", 5, 120),
        ("stops", "deliveries", "retail", 20, 90),
    ],
    columns=["measure", "group", "industry", "jobs", "target"],
)
receives = model.settings.segments["deliveries"]["receives"]
before = {"rate": receives["firms"]["retail"], "power": receives["jobs_power"]}
model.calibrate(detailed).round(1)

# %% [markdown]
# A single power curve fits the three bands only approximately. Giving large shops more deliveries raises retail's
# `jobs_power`, which now has its own entry while other industries keep the shared value:

# %%
after = {"rate": receives["firms"]["retail"], "power": receives["jobs_power"]["retail"]}
pd.DataFrame({"before": before, "after": after}).round(3)

# %% [markdown]
# ## Stops held to zone totals
#
# Carers visit people at home, so each zone's share of visits should match its share of residents. Left unconstrained,
# homes near care firms draw more visits. `zone_stops=True` fits a
# [per-zone factor](../concepts/calibration.qmd#zone-stops) to service segments:

# %%
households = pd.read_csv(root / "freight" / "households.csv")
part = households.groupby("home_zone_id").persons.sum().reindex(model.zone_ids, fill_value=0)
part = part / part.sum()


def stops_by_zone() -> pd.Series:
    """The part of the visits of carers that each zone gets"""
    trips = model.trips.query("segment == 'care' and customer_id >= 0")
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
ax.scatter(part, held, color="#f47230", edgecolor="white", s=50, label="with a factor per zone")
ax.set(
    xlabel="The zone's part of the persons",
    ylabel="Its part of the visits",
    xscale="log",
    yscale="log",
    xlim=(1e-3, 1),
    ylim=(1e-3, 1),
)
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# The updated settings reference these factors as zone-table columns. Add them to the zone table before reloading the
# written settings:

# %%
pd.DataFrame(report.attrs["zones"]).set_index("zone_id").describe().round(2)

# %% [markdown]
# ```python
# model.write_settings("freight/calibrated.yml")
# ```
