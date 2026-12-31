# %% [raw]
# ---
# title: "Meals on demand"
# description: "A meal from order to door, a rider on an e-bike, e-bikes beside motorcycles, and how many riders."
# categories: [Step by step]
# order: 2
# ---

# %% [markdown]
# A meal goes directly from a restaurant to a home, with a gig worker who waits for orders. This example follows the
# orders of the segment `meals` of the example model, [on-demand deliveries](../concepts/on_demand.qmd), and the
# [gig workers](../concepts/gig.qmd) of its segment `riders`, on motorcycles and e-bikes, who bring them. Its values are
# made up. Then it tries other numbers of riders.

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
# The trips for a meal have a customer each: for those with `pickup`, who sends the order, and for the others, who gets
# it:

# %%
trips = model.trips[model.trips.demand == "meals"]
picked, brought = trips[trips.pickup], trips[~trips.pickup]
print(f"{len(brought)} meals brought; {(model.undone.segment == 'meals').sum()} find nobody in time")
brought.customer.value_counts()

# %% [markdown]
# The households with more persons order more:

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
# Each is a person of the list, with a motorcycle or an e-bike. They start where there is most to bring, and more of
# them live near there:

# %%
theirs = model.tours[model.tours.segment == "riders"]
workers = model.vehicles[model.vehicles.vehicle_id.isin(theirs.vehicle_id)]
who = workers[["person_id", "assignment_class", "base_zone_id", "stops", "km"]].join(persons, on="person_id")
who.head().round(1)

# %% [markdown]
# ## The day of a rider on an e-bike
#
# Orders come first, and parcels of a depot, if the rider has some, fill the time in between. `waited` has the minutes
# from when an order was asked for to the door. Trips without a `demand` go to where the rider starts, to a depot, or
# home. This rider, with the median number of stops of those on e-bikes, brings parcels in a quiet spell between meals:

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
# The settings have more orders in the evening, and more riders who start then:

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
# All riders are one pool: each order goes to the one who can be at the pick-up first. An e-bike takes the times of its
# `speed`, the same at all hours, and a motorcycle those of the skims. To compare them, give all riders one vehicle,
# then the other. The share of 0 keeps motorcycles first in the list, whose times customers use to choose senders, so
# the orders are the same in all runs:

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
# On e-bikes alone, meals take longer to arrive, and the riders are out longer and bring fewer parcels. With one vehicle
# for all, some of the riders are other people, and then a few meals find nobody.

# %% [markdown]
# ## How many riders?
#
# Their `number` is an input, and the shares of the two vehicles stay. With few, orders wait or find nobody. With many,
# meals arrive sooner, each rider brings fewer of them, and parcels fill more of the time that is left:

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
# Say that the orders are known, and the riders aren't. With a `max_growth` in one of their classes, more people work
# until every order has a worker. The log says how many, and `added` marks them. They are added in steps that grow, so
# there can be more than needed: in the table above, 40 riders were enough.

# %%
riders["workers"]["number"] = 15
model.settings.classes["motorcycle"]["max_growth"] = 3
model.run()
now = model.vehicles[model.vehicles.assignment_class.isin(["motorcycle", "ebike"])]
undone = (model.undone.segment == "meals").sum()
print(f"{len(now)} riders, {now.added.sum():.0f} of them added; {undone} orders undone")
