# %% [raw]
# ---
# title: "A truck ban and a daily charge in the centre"
# description: "Bans and a charge by zone in the settings, who reacts to them, and what that does to km and hours."
# categories: [Full example]
# order: 2
# ---

# %% [markdown]
# Three scenarios for the town's centre: rigid trucks may not stop there from 6:00 to 9:00, they may not at any hour,
# and light commercial vehicles pay a charge once a day. The [settings](../files/settings.qmd#bans) hold the bans and
# charges, and [policies and electric fleets](../concepts/policies.qmd) says how vehicles react.
#
# The values of the model are made up, so the size of the effects means nothing. Who reacts is what to look at.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from aequilibrae.project.project import Project

from simplefreight import FreightModel

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()
firms = pd.read_csv(root / "freight" / "firms.csv")
base = {"totals": model.totals(), "tours": model.tours, "trips": model.trips}

# %% [markdown]
# The centre is the three zones with most retail jobs:

# %%
centre = firms[firms.industry == "retail"].groupby("zone_id").jobs.sum().nlargest(3).index.tolist()
centre

# %% [markdown]
# ## A truck ban in the morning

# This is what a ban looks like in `settings.yml`:

# %%
ban = {"centre": {"zones": centre, "vehicles": ["rigid"], "periods": ["am1", "am2", "am3"]}}
print(yaml.safe_dump({"bans": ban}, sort_keys=False))

# %% [markdown]
# Between runs, it can be set in Python too:

# %%
model.settings.bans = ban
model.run()
banned = {"totals": model.totals(), "tours": model.tours, "trips": model.trips}
columns = ["vehicle_days", "tours", "stops", "km", "undone"]
pd.concat({"base": base["totals"][columns], "ban": banned["totals"][columns]}, axis=1).loc["deliveries"].unstack(
    0
).round(1)

# %% [markdown]
# The same customers get their deliveries, at other hours. The period in which a trip starts is what counts, so none
# sets out for a stop in the centre from 6:00 to 9:00:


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
# The light vehicles have no ban, and not one of their tours changed:

# %%
light = [result["tours"].query("assignment_class == 'lcv'").reset_index(drop=True) for result in (base, banned)]
light[0].drop(columns="tour_id").equals(light[1].drop(columns="tour_id"))

# %% [markdown]
# ## A ban for the whole day
#
# Now no rigid truck may stop in the centre at any hour. A firm there can't have one either. If the list of firms says
# that it does, the model stops before it runs and names the firm:

# %%
listed = firms.copy()
shop = listed.index[(listed.industry == "retail") & listed.zone_id.isin(centre)][0]
listed.loc[shop, "rigid"] = 2  # the trucks that this firm is known to have, and empty for all others
listed.to_csv(root / "freight" / "firms_listed.csv", index=False)
settings = yaml.safe_load((root / "freight" / "settings.yml").read_text(encoding="utf-8"))
settings |= {"firms": "firms_listed.csv", "bans": {"centre": {"zones": centre, "vehicles": ["rigid"]}}}
_ = (root / "freight" / "banned.yml").write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")
try:
    FreightModel(root / "freight" / "banned.yml")
except ValueError as error:
    print(error)

# %% [markdown]
# The list of the example says nothing of the trucks of its firms, so the model draws them, and none in the centre. No
# firm may then deliver there with a rigid truck, and the deliveries of the centre are in `model.undone`. With vans as
# the second choice of the segment, firms that have vans bring them:

# %%
model.settings.bans = settings["bans"]
goods = model.settings.segments["deliveries"]
rows = {}
for vehicles in (["rigid"], ["rigid", "lcv"]):
    goods["vehicles"] = vehicles
    model.run()
    stops = model.trips.query("segment == 'deliveries' and customer_id >= 0")
    inside = stops[stops.destination_id.isin(centre)].groupby("assignment_class", observed=False).weight.sum()
    rows[", ".join(vehicles)] = {
        "by truck, in the centre": inside["rigid"],
        "by van, in the centre": inside["lcv"],
        "not done": len(model.undone),
    }
goods["vehicles"] = ["rigid"]
model.settings.bans = {}
pd.DataFrame(rows).astype(int)

# %% [markdown]
# ## A daily charge
#
# Light vehicles pay 15 for a day in the centre. The `charge` coefficient of `trades` is −0.1, so for a vehicle that
# hasn't paid, a customer in the centre has $e^{-1.5}$, 22%, of its odds. `care` has the same. Parcel tours are planned,
# and pay without reacting.

# %%
model.settings.charges = {"centre": {"zones": centre, "vehicles": ["lcv"], "price": 15}}
model.run()
charged = {"totals": model.totals(), "tours": model.tours, "trips": model.trips}
columns = ["stops_per_tour", "km", "trip_km", "daily_charges"]
pd.concat({"base": base["totals"][columns], "charge": charged["totals"][columns]}, axis=1).drop("deliveries").round(1).T

# %% [markdown]
# The firms have the same vans in both runs, so `vehicle_id` names the same one. By what the vans of trades did in the
# base:


# %%
def trades(result: dict) -> pd.DataFrame:
    """The trades vehicles of a run: their km, and if they stop in the centre"""
    tours = result["tours"].query("segment == 'trades'").set_index("tour_id")
    trips = result["trips"][result["trips"].tour_id.isin(tours.index)]
    stops = trips[trips.trip_id <= trips.tour_id.map(tours.stops)]  # all but the trip to the end of the day
    inside = stops.destination_id.isin(centre).groupby(stops.tour_id).any()
    return tours.assign(inside=inside).set_index("vehicle_id")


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
