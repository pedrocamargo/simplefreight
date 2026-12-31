# %% [raw]
# ---
# title: "Meals on demand"
# description: "On-demand meal delivery: order generation, an e-bike rider's day, vehicle mix, and fleet sizing."
# categories: [Step by step]
# order: 2
# ---

# %% [markdown]
# Meals travel directly from restaurant to door via waiting gig workers. This example follows the `meals` segment
# ([on-demand deliveries](../concepts/on_demand.qmd)) and the `riders` segment ([gig workers](../concepts/gig.qmd) on
# motorcycles and e-bikes), then tests rider fleet sizes. All values are made up.

# %%
import shutil
import tempfile
from pathlib import Path

import maps
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()
households = pd.read_csv(root / "freight" / "households.csv", index_col="household_id")
persons = pd.read_csv(root / "freight" / "persons.csv", index_col="person_id")
meals, riders = (model.settings.segments[name] for name in ("meals", "riders"))
print(yaml.safe_dump({"meals": meals, "riders": riders}, sort_keys=False))

# %% [markdown]
# ## Who gets a meal, and who sends it
#
# Each meal generates two trips: `pickup` records the sender, and the drop-off records the recipient:

# %%
trips = model.trips[model.trips.demand == "meals"]
picked, brought = trips[trips.pickup], trips[~trips.pickup]
print(f"{len(brought)} meals brought; {(model.undone.segment == 'meals').sum()} find nobody in time")
brought.customer.value_counts()

# %% [markdown]
# Larger households place more orders:

# %%
homes = brought[brought.customer == "household"].groupby("customer_id").size()
by_size = pd.DataFrame({"households": households.groupby("persons").size()})
by_size["orders"] = homes.groupby(households.persons.reindex(homes.index)).sum()
by_size = by_size.fillna(0).astype(int)
by_size["for 100 households"] = (100 * by_size.orders / by_size.households).round(1)
by_size

# %% [markdown]
# ## The riders
#
# Riders are drawn from the person list with a motorcycle or e-bike, starting near peak demand and favouring workers who
# live nearby:

# %%
theirs = model.tours[model.tours.segment == "riders"]
workers = model.vehicles[model.vehicles.vehicle_id.isin(theirs.vehicle_id)]
who = workers[["person_id", "assignment_class", "base_zone_id", "stops", "km"]].join(persons, on="person_id")
who.head().round(1)

# %% [markdown]
# ## The day of a rider on an e-bike
#
# On-demand orders take priority, and depot parcels fill quiet spells. `waited` gives minutes from order to door; trips
# with no `demand` are positioning legs to the start zone, depot or home. Below is the median-stop e-bike rider:

# %%
on_bikes = theirs[theirs.assignment_class == "ebike"].sort_values("stops")
tour = on_bikes.iloc[len(on_bikes) // 2]
day = model.trips[model.trips.tour_id == tour.tour_id]
day[["trip_id", "origin_id", "destination_id", "demand", "pickup", "departure_time", "minutes", "waited"]].round(2)

# %%
fig, ax = plt.subplots(figsize=(8, 8), layout="constrained")
title = "Orange, to a pick-up; blue, to a door; green, to a parcel; dotted, the rest"
xy = maps.base_map(ax, root, model.zone_ids, title)
position = np.searchsorted(model.zone_ids, day[["origin_id", "destination_id"]])
colors = {"meals": "#257de0", "parcels": "#00b894"}
for (start, end), pickup, demand in zip(position, day.pickup, day.demand, strict=True):
    color, line = "#f47230" if pickup else colors.get(demand, "#16191d"), "-" if demand in colors else ":"
    bend = {"connectionstyle": "arc3,rad=0.15", "arrowstyle": "-|>", "linewidth": 1.6, "shrinkA": 4, "shrinkB": 4}
    ax.annotate("", xy[end], xy[start], arrowprops=bend | {"color": color, "linestyle": line})
ax.scatter(*xy[position[0, 0]], s=80, color="#16191d", marker="s", zorder=3)

# %% [markdown]
# ## Orders and riders by the hour
#
# Settings concentrate both meal orders and rider shift starts in the evening:

# %%
hours = np.arange(24)
asked = (brought.departure_time + (brought.minutes - brought.waited) / 60).floordiv(1).value_counts()
out = [((theirs.start_time < hour + 1) & (theirs.end_time > hour)).sum() for hour in hours]
fig, ax = plt.subplots(figsize=(8, 3.4), layout="constrained")
ax.bar(hours, asked.reindex(hours, fill_value=0), 0.8, color="#257de0", label="meals brought, by hour asked for")
ax.step(hours, out, where="mid", color="#f47230", linewidth=2, label="riders out")
ax.set(xlabel="Clock hour", xlim=(9.5, 23.6))
ax.legend(frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## E-bikes and motorcycles
#
# All riders share one dispatch pool; each order goes to whoever reaches pick-up first. E-bikes use a fixed `speed`
# across all hours, while motorcycles use period skims. Keeping `motorcycle` first with a `0` share preserves the
# sender-choice times so orders stay identical across runs:

# %%
as_set = riders["class"]
one_vehicle = {
    "motorcycles": {"motorcycle": {"share": 1}, "ebike": {"share": 0}},
    "e-bikes": {"motorcycle": {"share": 0}, "ebike": {"share": 1}},
}
rows = {}
for name, shares in {**one_vehicle, "as set": as_set}.items():
    riders["class"] = shares
    model.run()
    now = model.trips[model.trips.segment == "riders"]
    waited = now[now.demand == "meals"].waited.dropna()
    out_today = model.tours[model.tours.segment == "riders"]
    rows[name] = {
        "meals brought": len(waited),
        "find nobody": (model.undone.segment == "meals").sum(),
        "mean minutes to the door": waited.mean(),
        "parcels brought": (now.demand == "parcels").sum(),
        "km of all riders": (now.weight * now.km).sum(),
        "hours of a rider's day": (out_today.end_time - out_today.start_time).mean(),
    }
pd.DataFrame(rows).round(1)

# %% [markdown]
# With e-bikes only, waits and shift lengths increase and riders deliver fewer parcels. Switching vehicle shares also
# changes which people are drawn as riders, leaving a few meals unserved.

# %% [markdown]
# ## How many riders?
#
# Varying `workers.number` (with fixed vehicle shares) shows the trade-off: too few riders leaves orders waiting or
# unserved, while more riders cuts wait times and shifts spare capacity to parcels:

# %%
rows, waits = {}, {}
orders = len(brought) + (model.undone.segment == "meals").sum()
for number in (10, 15, 25, 40, 60):
    riders["workers"]["number"] = number
    model.run()
    now = model.trips[model.trips.segment == "riders"]
    waits[number] = now.waited.dropna()
    rows[number] = {
        "meals brought": len(waits[number]),
        "find nobody": (model.undone.segment == "meals").sum(),
        "mean minutes to the door": waits[number].mean(),
        "meals of a rider": len(waits[number]) / now.tour_id.nunique(),
        "parcels brought": (now.demand == "parcels").sum(),
        "km of all riders": (now.weight * now.km).sum(),
    }
pd.DataFrame(rows).T.rename_axis("riders").round(1)

# %%
fig, ax = plt.subplots(figsize=(8, 3.4), layout="constrained")
for (number, minutes), color in zip(
    waits.items(), ("#9ec5f4", "#5598e7", "#2a78d6", "#184f95", "#0d366b"), strict=True
):
    ax.plot(np.sort(minutes), np.arange(1, len(minutes) + 1) / orders, color=color, label=f"{number} riders")
ax.set(xlabel="Minutes to the door", ylabel="Share of all orders", xlim=(0, meals["max_minutes"]), ylim=(0, 1))
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## As many as it takes
#
# When order volume is known and rider count is unknown, setting `max_growth` on a rider class adds workers in
# increasing steps until all orders are served. The log reports the count and `added` flags the extra riders. Because
# steps grow, the total can overshoot the minimum (40 riders sufficed above):

# %%
riders["workers"]["number"] = 15
model.settings.classes["motorcycle"]["max_growth"] = 3
model.run()
now = model.vehicles[model.vehicles.assignment_class.isin(["motorcycle", "ebike"])]
undone = (model.undone.segment == "meals").sum()
print(f"{len(now)} riders, {now.added.sum():.0f} of them added; {undone} orders undone")
