# %% [raw]
# ---
# title: "Decision by decision"
# description: "The chains up close: a firm and its vans, a firm that delivers, who gets a parcel, and a gig worker."
# categories: [Step by step]
# order: 1
# aliases: [one_vehicle.html]
# ---

# %% [markdown]
# Each [chain](../concepts/index.qmd#chains) up close: one firm, depot or worker at a time. For on-demand orders, see
# [meals on demand](meals.ipynb).

# %%
import shutil
import tempfile
from pathlib import Path

import maps
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()
vehicles, tours, trips = model.vehicles, model.tours, model.trips
firms = pd.read_csv(root / "freight" / "firms.csv", index_col="firm_id")
households = pd.read_csv(root / "freight" / "households.csv", index_col="household_id")
persons = pd.read_csv(root / "freight" / "persons.csv", index_col="person_id")

# %% [markdown]
# ## A builder and its vans
#
# ### 1 and 2. Vans and fuel
#
# One firm whose vans visit customers:

# %%
trades = tours[(tours.segment == "trades") & (tours.stops == 6) & (tours.origin_id != tours.base_zone_id)]
tour = trades.iloc[0]
firms.loc[[tour.firm_id]]

# %%
vehicles.loc[vehicles.firm_id == tour.firm_id, ["vehicle_id", "assignment_class", "electric", "tours", "stops", "km"]]

# %% [markdown]
# ### 3. Which go out, when and from where
#
# Vans with a tour go out that day. This van starts from the driver's home in a different zone from the firm:

# %%
tour[["vehicle_id", "base_zone_id", "origin_id", "end_zone_id", "start_time"]]

# %% [markdown]
# ### 4 and 5. One customer after another
#
# At each stop the van chooses [the next customer](../concepts/services.qmd#next-stop) and
# [whether to continue](../concepts/services.qmd#go-on). Every customer is a listed household or firm:

# %%
stops = trips[trips.tour_id == tour.tour_id]
who = [
    f"{households.persons[i]} persons" if kind == "household" else f"{firms.industry[i]}, {firms.jobs[i]} jobs"
    for kind, i in zip(stops.customer[:-1], stops.customer_id[:-1], strict=True)
]
stops[["trip_id", "destination_id", "customer", "customer_id", "departure_time", "minutes"]].assign(
    who=[*who, "back to where the day ends"]
).round(2)


# %%
def draw(ax, xy: np.ndarray, tour_id: int, color: str) -> None:
    """Draw the trips of a tour as arrows between the zones, with the numbers of the stops in each"""
    mine = trips[trips.tour_id == tour_id]
    position = np.searchsorted(model.zone_ids, mine[["origin_id", "destination_id"]])
    for number, (start, end) in enumerate(position, 1):
        style = {"arrowstyle": "-|>", "color": color, "linewidth": 1.6, "shrinkA": 4, "shrinkB": 4}
        ax.annotate("", xy[end], xy[start], arrowprops=style | {"linestyle": ":" if number == len(position) else "-"})
    ax.scatter(*xy[position[0, 0]], s=70, color=color, marker="s", zorder=3)
    for zone, at in mine.iloc[:-1].groupby("destination_id").trip_id:
        label = ", ".join(map(str, at)) if len(at) < 4 else f"{at.min()}–{at.max()}"
        place = xy[np.searchsorted(model.zone_ids, zone)]
        ax.annotate(label, place, xytext=(5, 5), textcoords="offset points", fontsize=8, annotation_clip=True)


fig, ax = plt.subplots(figsize=(8, 8), layout="constrained")
xy = maps.base_map(ax, root, model.zone_ids, "A van of trades: square, its start; dotted, the way back")
draw(ax, xy, tour.tour_id, "#257de0")

# %% [markdown]
# ## A firm that delivers
#
# The firm making the most deliveries, its trucks and its tours:

# %%
goods = tours[tours.segment == "deliveries"]
wholesaler = goods.groupby("firm_id").stops.sum().idxmax()
mine = goods[goods.firm_id == wholesaler]
firms.loc[[wholesaler]].assign(
    trucks=((vehicles.firm_id == wholesaler) & (vehicles.assignment_class == "rigid")).sum(),
    deliveries=mine.stops.sum(),
    tours=len(mine),
)

# %% [markdown]
# Customers first draw [deliveries](../concepts/goods.qmd#deliveries) and pick a
# [supplier](../concepts/goods.qmd#suppliers); the supplier then [combines its orders](../concepts/goods.qmd#savings)
# into tours before dispatch. Customers by industry:

# %%
served = trips[trips.tour_id.isin(mine.tour_id) & (trips.customer_id >= 0)]
served.customer_id.map(firms.industry).value_counts()

# %%
mine[["tour_id", "vehicle_id", "stops", "km", "start_time", "end_time"]].round(2)

# %%
colors = ("#257de0", "#f47230", "#00b894")
fig, ax = plt.subplots(figsize=(8, 8), layout="constrained")
_ = maps.base_map(ax, root, model.zone_ids, f"Tours of the firm in zone {firms.zone_id[wholesaler]}")
rounds = mine.tour_id.head(3)
for tour_id, color in zip(rounds, colors, strict=False):
    draw(ax, xy, tour_id, color)

# %% [markdown]
# ## Who gets a parcel
#
# [Households and firms](../concepts/parcels.qmd) generate parcels first. Household deliveries by household size:

# %%
parcels = trips[(trips.demand == "parcels") & (trips.customer_id >= 0)]
homes = parcels[parcels.customer == "household"].groupby("customer_id").size()
table = pd.DataFrame({"households": households.groupby("persons").size()})
table["parcels"] = homes.groupby(households.persons.reindex(homes.index)).sum()
table["for 100 households"] = (100 * table.parcels / table.households).round(1)
table

# %% [markdown]
# Each zone's serving depot delivers them by van or gig worker (gig stops also include on-demand orders):

# %%
theirs = vehicles[vehicles.carrier.notna() & (vehicles.tours > 0)]
by_depot = theirs.groupby(["carrier", "assignment_class"], observed=True)
by_depot[["tours", "stops", "km"]].sum().round(1).join(by_depot.size().rename("vehicles"))

# %% [markdown]
# ## A gig worker
#
# [Gig workers](../concepts/gig.qmd) are drawn from the person list. Workers in `gig` deliver express parcels in their
# own cars; settings control headcount and eligibility:

# %%
model.settings.segments["gig"]["workers"]

# %% [markdown]
# One gig worker and their household:

# %%
worker = vehicles[(vehicles.person_id >= 0) & (vehicles.assignment_class == "car")].iloc[0]
persons.loc[[worker.person_id]].join(households, on="household_id")

# %% [markdown]
# The tour runs home to depot, through parcel stops, and back home. Gig workers pick parcels before depot vans:

# %%
own_car = tours[tours.vehicle_id == worker.vehicle_id].iloc[0]
drive = trips.loc[
    trips.tour_id == own_car.tour_id, ["trip_id", "origin_id", "destination_id", "customer_id", "minutes"]
]
pd.concat([drive.head(4), drive.tail(2)]).round(1)

# %% [markdown]
# ## On the clock
#
# Bars show stops and gaps show travel: the builder's van, the wholesaler's trucks, a parcel van and the gig car.

# %%
van = tours[tours.segment == "parcels"].iloc[0]
shown = {
    "trades": [tour.tour_id],
    "deliveries": list(rounds),
    "parcels": [van.tour_id],
    "gig": [own_car.tour_id],
}
stop_hours = {name: model.settings.segments[name]["stop_minutes"] / 60 for name in shown}
rows = [(name, tour_id) for name, ids in shown.items() for tour_id in ids]
fig, ax = plt.subplots(figsize=(8, 2.6), layout="constrained")
for row, (name, tour_id) in enumerate(rows):
    made = trips[(trips.tour_id == tour_id) & (trips.customer_id >= 0)]  # without the way back, which ends in no stop
    arrival = made.departure_time + made.minutes / 60
    color = dict(zip(shown, (*colors, "#8a5a00"), strict=True))[name]
    ax.barh(row, stop_hours[name], left=arrival, color=color, edgecolor="white", linewidth=0.5, height=0.6)
ax.set(xlabel="Clock hour", yticks=range(len(rows)), yticklabels=[f"{name}, tour {tour_id}" for name, tour_id in rows])
ax.invert_yaxis()
ax.spines[["top", "right", "left"]].set_visible(False)
