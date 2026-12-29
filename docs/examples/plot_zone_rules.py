# %% [raw]
# ---
# title: "A truck ban and a daily charge in the centre"
# description: "Two policies by zone, who reacts to them, and what it does to km, hours and revenue."
# categories: [Full example]
# order: 2
# ---

# %% [markdown]
# Two scenarios for the town's centre: rigid trucks may not stop there from 6:00 to 9:00, and light commercial vehicles
# pay a charge once a day. The [zone rules](../files/zone-rules.qmd) hold both, and
# [policies by zone](../concepts/policies.qmd) says how vehicles react.
#
# The values of the model are made up, so the size of the effects means nothing. Who reacts is what to look at.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()
    zones = project.tables.zones.data.set_index("zone_id")
base = {"totals": model.totals(), "tours": model.tours, "trips": model.trips}

# %% [markdown]
# The centre is the three zones with most retail jobs:

# %%
centre = zones.emp_retail.nlargest(3).index.to_numpy()
centre

# %% [markdown]
# ## A truck ban in the morning

# %%
ban = pd.DataFrame(
    [
        {"zone_id": zone, "class": "rigid", "period": period, "closed": 1}
        for zone in centre
        for period in ("am1", "am2", "am3")
    ]
)
model.set_zone_rules(ban)
model.run()
banned = {"totals": model.totals(), "tours": model.tours, "trips": model.trips}
columns = ["vehicle_days", "stops", "km", "hours"]
pd.concat({"base": base["totals"][columns], "ban": banned["totals"][columns]}, axis=1).loc["deliveries"].unstack(
    0
).round(1)

# %% [markdown]
# The deliveries keep their stops and tours, and leave at other hours. A trip takes the rule of the period that it
# starts in, so none sets out for a stop in the centre from 6:00 to 9:00:


# %%
def arrivals(result: dict) -> pd.Series:
    """Rigid trucks' trips to a stop in the centre, by hour of departure"""
    tours, trips = result["tours"].set_index("tour_id"), result["trips"]
    is_stop = trips.trip_id <= trips.tour_id.map(tours.stops)  # not the way back to the depot
    chosen = trips[(trips.assignment_class == "rigid") & is_stop & trips.destination_id.isin(centre)]
    return chosen.groupby("hour").weight.sum().reindex(range(24), fill_value=0)


fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
ax.axvspan(5.5, 8.5, color="#eae9e4", zorder=0)
for shift, (name, result) in zip((-0.2, 0.2), {"base": base, "with the ban": banned}.items(), strict=True):
    ax.bar(
        arrivals(result).index + shift, arrivals(result), 0.4, label=name, color="#939faa" if shift < 0 else "#f47230"
    )
ax.set(xlabel="Hour of departure", ylabel="Truck trips to a stop in the centre", xlim=(2, 18))
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# The light vehicles have no rule, and not one of their tours changed:

# %%
light = [result["tours"].query("assignment_class == 'lcv'").reset_index(drop=True) for result in (base, banned)]
light[0].drop(columns="tour_id").equals(light[1].drop(columns="tour_id"))

# %% [markdown]
# ## A daily charge
#
# Light vehicles pay 15 for a day in the centre. The `charge` coefficient of `trades` is −0.1, so for a vehicle that
# hasn't paid, a centre zone has $e^{-1.5}$, 22%, of its odds. Parcel tours are planned, and pay without reacting.

# %%
charge = pd.DataFrame({"zone_id": centre, "class": "lcv", "period": "all", "daily_charge": 15})
model.set_zone_rules(charge)
model.run()
charged = {"totals": model.totals(), "tours": model.tours, "trips": model.trips}
columns = ["stops_per_tour", "km", "trip_km", "daily_charges"]
pd.concat({"base": base["totals"][columns], "charge": charged["totals"][columns]}, axis=1).drop("deliveries").round(1).T

# %% [markdown]
# Trades vehicles are the same ones in both runs, by `base_zone_id` and `number`. By what they did in the
# base:

# %%
key = ["base_zone_id", "number"]


def trades(result: dict) -> pd.DataFrame:
    """The trades vehicles of a run: their km, and if they stop in the centre"""
    tours = result["tours"].query("segment == 'trades'").set_index("tour_id")
    trips = result["trips"][result["trips"].tour_id.isin(tours.index)]
    stops = trips[trips.trip_id <= trips.tour_id.map(tours.stops)]  # all but the trip to the end of the day
    inside = stops.destination_id.isin(centre).groupby(stops.tour_id).any()
    return tours.assign(inside=inside).set_index(key)


before, after = trades(base), trades(charged)
ends_inside = before.origin_id.isin(centre) | before.end_zone_id.isin(centre)
group = (
    pd.Series("no stop there", before.index)
    .mask(before.inside, "stopped there")
    .mask(ends_inside, "starts or ends there")
)
result = pd.DataFrame(
    {
        "vehicles": group.value_counts(),
        "changed": (before.km != after.km).groupby(group).sum(),
        "stop there with the charge": after.inside.groupby(group).sum(),
    }
)
result

# %% [markdown]
# Only vehicles that stopped in the centre changed their day. Those that start or end there pay anyway, and those that
# never went there have nothing to avoid.
