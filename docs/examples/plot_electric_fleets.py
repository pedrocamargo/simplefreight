# %% [raw]
# ---
# title: "Electric fleets and a ban in the centre"
# description: "A centre for electric vehicles only: who serves it, by their share of all, and when they charge."
# categories: [Full example]
# order: 3
# ---

# %% [markdown]
# From now on, only electric vehicles may stop in the town's centre. The model knows that before it chooses a customer
# or a supplier, so each firm and depot works with the vehicles that may go there
# ([policies and electric fleets](../concepts/policies.qmd#fuel)).
#
# The values of the model are made up, so the size of the effects means nothing for Mount Isa. A small town also has few
# vehicles, so each day is simulated 20 times.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
freight = root / "freight"
settings = yaml.safe_load((freight / "settings.yml").read_text(encoding="utf-8")) | {"replications": 20}
_ = (freight / "settings.yml").write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")

# %%
with Project.open(root) as project:
    model = project.run["freight_model"]()

# %% [markdown]
# The centre is the three zones with most retail jobs. The ban is for combustion vans and trucks, all day.
# In `settings.yml` it is:

# %%
firms = pd.read_csv(freight / "firms.csv")
centre = firms[firms.industry == "retail"].groupby("zone_id").jobs.sum().nlargest(3).index.tolist()
bans = {"centre": {"zones": centre, "vehicles": ["lcv", "rigid"], "fuel": "combustion"}}
print(yaml.safe_dump({"bans": bans}, sort_keys=False))

# %% [markdown]
# ## The ban, with the vehicles of today
#
# A tenth of the vans and a twentieth of the trucks are electric. The stops in the centre before the ban and with it:


# %%
def inside(stops: pd.DataFrame) -> pd.Series:
    """The stops in the centre, by the segment that gets them, without pick-ups"""
    if "pickup" in stops:  # the trips, whose segment is that of the vehicle
        stops = stops[~stops.pickup].rename(columns={"destination_id": "zone_id", "segment": "of", "demand": "segment"})
    return stops[stops.zone_id.isin(centre) & (stops.customer_id >= 0)].groupby("segment", observed=False).weight.sum()


before = inside(model.trips)
model.settings.bans = bans
model.run()
pd.DataFrame({"before": before, "made": inside(model.trips), "undone": inside(model.undone)}).round(1)

# %% [markdown]
# Trades that may not go in find customers elsewhere, and leave some of the visits in the centre to electric vans.
# Deliveries find a supplier with an electric truck. Parcels come from their depots, both in the centre. What nobody can
# bring would be in `model.undone`.
#
# ## Who serves the centre
#
# A firm in the centre can't keep a combustion vehicle there, so the model gives these firms [electric
# ones](../concepts/policies.qmd#own). With few electric vehicles elsewhere, they make most of the stops:


# %%
def by_base() -> pd.Series:
    """The stops in the centre of the vehicles of firms, by where the firm is"""
    trips = model.trips.query("segment not in ['parcels', 'gig', 'riders'] and customer_id >= 0")
    trips = trips[trips.destination_id.isin(centre)]
    inside = trips.tour_id.map(model.tours.set_index("tour_id").base_zone_id).isin(centre)
    return trips.weight.groupby(inside.map({True: "Firms in the centre", False: "Firms elsewhere"})).sum()


model.settings.bans = {}
model.run()
stops = {"no ban": by_base()}
model.settings.bans = bans
for share in (0.1, 0.25, 0.5, 0.75, 0.9):
    for name, section in model.settings.classes.items():
        if name != "ebike":  # these are electric
            section["electric"] = share
    model.run()
    stops[f"{share:.0%}"] = by_base()

fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
pd.DataFrame(stops).T.plot.bar(ax=ax, stacked=True, color=["#257de0", "#f47230"], width=0.7, edgecolor="white")
ax.set(xlabel="Electric vehicles of the firms elsewhere, with the ban", ylabel="Stops in the centre")
ax.tick_params(axis="x", rotation=0)
ax.legend(frameon=False, title="", loc="upper left", bbox_to_anchor=(1, 1))
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# So a ban does more than its zones suggest if many suppliers are there. If you think that they would keep their
# combustion vehicles at another place instead, put these firms in the list at that place.
#
# ## When they charge
#
# With half of the vehicles electric, and all e-bikes, the energy by the hour, if each vehicle plugs in when its day
# ends:

# %%
for name, section in model.settings.classes.items():
    if name != "ebike":
        section["electric"] = 0.5
model.run()
kwh = model.charging().pivot_table(index="hour", columns="assignment_class", values="kwh", aggfunc="sum", observed=True)
kwh = kwh.reindex(range(24), fill_value=0).fillna(0)
fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
kwh[list(model.settings.classes)].plot.bar(
    ax=ax, stacked=True, color=["#257de0", "#f47230", "#00b894", "#8a5a00", "#e87ba4"], width=0.85, edgecolor="white"
)
ax.set(xlabel="Hour", ylabel="kWh")
ax.tick_params(axis="x", rotation=0)
ax.legend(frameon=False, title="")
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# And the zones where it is needed most. Vans that end the day at the driver's home charge there:

# %%
model.charging().groupby(["zone_id", "assignment_class"], observed=True).kwh.sum().unstack(fill_value=0).nlargest(
    5, "lcv"
).round(0)
