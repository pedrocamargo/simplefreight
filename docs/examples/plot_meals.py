# %% [raw]
# ---
# title: "Meals on demand"
# description: "Who gets and who sends each meal, the day of a courier, the wait, and how many couriers it takes."
# categories: [Step by step]
# order: 2
# ---

# %% [markdown]
# A meal goes at once from a restaurant to a home, with a courier who waits for orders. This example follows the
# decisions of [on-demand deliveries](../concepts/on_demand.qmd) in the segment `meals` of the example model, whose
# values are made up. Then it tries other numbers of couriers.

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
firms = pd.read_csv(root / "freight" / "firms.csv", index_col="firm_id")
households = pd.read_csv(root / "freight" / "households.csv", index_col="household_id")
persons = pd.read_csv(root / "freight" / "persons.csv", index_col="person_id")
meals = model.settings.segments["meals"]
print(yaml.safe_dump({"meals": meals}, sort_keys=False))

# %% [markdown]
# ## 1 and 2. Who gets a meal, and who sends it
#
# Trips of couriers have a customer each: for those with `pickup`, who sends the order, and for the others, who gets it.
# Those without a customer are the way home:

# %%
trips = model.trips[model.trips.segment == "meals"]
picked, brought = trips[trips.pickup], trips[~trips.pickup & (trips.customer_id >= 0)]
print(f"{len(brought)} orders, picked up in {len(picked)} visits; {len(model.undone)} find no courier in time")
brought.customer.value_counts()

# %% [markdown]
# The households with more persons order more, and the shops with more jobs sell more:

# %%
homes = brought[brought.customer == "household"].groupby("customer_id").size()
by_size = pd.DataFrame({"households": households.groupby("persons").size()})
by_size["orders"] = homes.groupby(households.persons.reindex(homes.index)).sum()
by_size["for 100 households"] = (100 * by_size.orders / by_size.households).round(1)
by_size

# %% [markdown]
# ## 3 and 4. The couriers
#
# Each is a person of the list, with a vehicle of their own. They wait where most orders are picked up, and more of them
# live near there:

# %%
couriers = model.vehicles[(model.vehicles.assignment_class == "motorcycle") & (model.vehicles.tours > 0)]
who = couriers[["person_id", "base_zone_id", "electric", "stops", "km"]].join(persons, on="person_id")
who.head().round(1)

# %% [markdown]
# ## 5. The day of one courier
#
# The orders are given out one by one, each to the courier who can be there first. `waited` has the minutes from when an
# order asked for a courier to the door. Two deliveries after one pick-up are orders of one sender, taken together:

# %%
tours = model.tours[model.tours.segment == "meals"].set_index("tour_id")
visits = picked.groupby("tour_id").size()  # fewer than the stops of a tour with orders taken together
tour = tours[tours.stops.between(6, 9) & (visits.reindex(tours.index) < tours.stops)].iloc[0]
day = trips[trips.tour_id == tour.name]
day[["trip_id", "origin_id", "destination_id", "pickup", "departure_time", "minutes", "waited"]].round(2)

# %%
fig, ax = plt.subplots(figsize=(8, 8), layout="constrained")
xy = maps.base_map(ax, root, model.zone_ids, "Orange, to a pick-up; blue, to a door; dotted, from and to home")
position = np.searchsorted(model.zone_ids, day[["origin_id", "destination_id"]])
for (start, end), pickup, customer in zip(position, day.pickup, day.customer_id, strict=True):
    color, line = ("#f47230", "-") if pickup else ("#257de0", "-" if customer >= 0 else ":")
    bend = {"connectionstyle": "arc3,rad=0.15", "arrowstyle": "-|>", "linewidth": 1.6, "shrinkA": 4, "shrinkB": 4}
    ax.annotate("", xy[end], xy[start], arrowprops=bend | {"color": color, "linestyle": line})
ax.scatter(*xy[position[0, 0]], s=80, color="#16191d", marker="s", zorder=3)

# %% [markdown]
# ## Orders and couriers by the hour
#
# The settings have more orders in the evening, and more couriers who start then:

# %%
hours = np.arange(24)
asked = (brought.departure_time + (brought.minutes - brought.waited) / 60).floordiv(1).value_counts()
out = [((tours.start_time < hour + 1) & (tours.end_time > hour)).sum() for hour in hours]
fig, ax = plt.subplots(figsize=(8, 3.4), layout="constrained")
ax.bar(
    hours, asked.reindex(hours, fill_value=0), 0.8, color="#257de0", label="orders brought, by the hour they asked in"
)
ax.step(hours, out, where="mid", color="#f47230", linewidth=2, label="couriers out")
ax.set(xlabel="Clock hour", xlim=(9.5, 23.6))
ax.legend(frameon=False, loc="upper left")
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## How many couriers?
#
# Their `number` is an input. With few, orders wait or find nobody. With many, each courier has little to do. The orders
# are the same in all runs:

# %%
rows, waits = {}, {}
orders = len(brought) + len(model.undone)
for number in (10, 15, 25, 40, 60):
    meals["workers"]["number"] = number
    model.run()
    now = model.trips[model.trips.segment == "meals"]
    waits[number] = now.waited.dropna()
    km = now.weight * now.km
    rows[number] = {
        "orders brought": len(waits[number]),
        "find no courier": (model.undone.segment == "meals").sum(),
        "mean minutes to the door": waits[number].mean(),
        "orders of a courier": len(waits[number]) / now.tour_id.nunique(),
        "km an order": km.sum() / len(waits[number]),
        "km to pick-ups and home, %": 100 * km[now.waited.isna()].sum() / km.sum(),
    }
pd.DataFrame(rows).T.rename_axis("couriers").round(1)

# %%
fig, ax = plt.subplots(figsize=(8, 3.4), layout="constrained")
for (number, minutes), color in zip(
    waits.items(), ("#9ec5f4", "#5598e7", "#2a78d6", "#184f95", "#0d366b"), strict=True
):
    ax.plot(np.sort(minutes), np.arange(1, len(minutes) + 1) / orders, color=color, label=f"{number} couriers")
ax.set(xlabel="Minutes to the door", ylabel="Share of all orders", xlim=(0, meals["max_minutes"]), ylim=(0, 1))
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## As many as it takes
#
# Say that the orders are known, and the couriers aren't. With a `max_growth` in their class, more people work until
# every order has a courier. The log says how many it took, and `added` marks them:

# %%
meals["workers"]["number"] = 15
model.settings.classes["motorcycle"]["max_growth"] = 3
model.run()
now = model.vehicles[model.vehicles.assignment_class == "motorcycle"]
print(
    f"{len(now)} couriers, {now.added.sum():.0f} of them added; {(model.undone.segment == 'meals').sum()} orders undone"
)
