# %% [raw]
# ---
# title: "Parcels by motorcycle, from door to door"
# description: "Documents, parts and parcels by motorcycle, with travel times of their own, beside rounds from a depot."
# categories: [Step by step]
# order: 3
# ---

# %% [markdown]
# In cities such as São Paulo and Rio de Janeiro, motorcycles take documents, parts and parcels from one door to another
# within the hour. This example adds these orders to the model of Mount Isa, with riders who bring them, gives
# motorcycles faster trips through queues, and compares these riders with motorcycles that load at a depot.
#
# Every value is made up, for a town far smaller than these cities. Only how the settings work carries over.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))

# %% [markdown]
# ## The segments
#
# The orders are a segment of [on-demand deliveries](../concepts/on_demand.qmd), and the riders who bring them one of
# [gig deliveries](../concepts/gig.qmd). Firms get most of these orders, and offices, shops and workshops send them.
# Some go between households, such as things sold second-hand. They come through the working day, and may take an hour:

# %%
segments = """
express:
  chain: on_demand
  orders:
    firms: {office: 0.15, service: 0.08, retail: 0.08, industrial: 0.05}
    households: {persons: 0.003}
    jobs_power: 0.5
  order_hours: {8: 0.1, 9: 0.15, 10: 0.15, 11: 0.1, 13: 0.1, 14: 0.15, 15: 0.15, 16: 0.1}
  pickups:
    firms: {office: 1, retail: 1, industrial: 0.5}
    households: {constant: 0.02}
    jobs_power: 0.5
    time: -0.05
  pickup_minutes: 5
  max_minutes: 60
  stop_minutes: 4
express_riders:
  chain: gig
  class: motorcycle
  works_for: express
  workers:
    number: 20
    time: -0.05
    where: {age: {min: 18, max: 64}, worker: [0, 2]}
  start_hours: {8: 0.6, 9: 0.2, 13: 0.2}
  max_hours: {4: 0.4, 8: 0.6}
"""
path = root / "freight" / "settings.yml"
settings = yaml.safe_load(path.read_text(encoding="utf-8"))
settings["segments"].update(yaml.safe_load(segments))
_ = path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")
with Project.open(root) as project:
    model = project.run["freight_model"]()
model.totals().loc[["parcels", "gig", "riders", "express_riders"], ["vehicle_days", "stops", "km", "trip_km"]].round(1)


# %% [markdown]
# Who sends and who gets the orders:


# %%
def kinds(trips: pd.DataFrame) -> pd.Series:
    """The industry of the firm of each trip, or household"""
    firms = pd.read_csv(root / "freight" / "firms.csv", index_col="firm_id")
    return trips.customer_id.map(firms.industry).where(trips.customer == "firm", "household").value_counts()


trips = model.trips[model.trips.demand == "express"]
pd.DataFrame({"pick-ups": kinds(trips[trips.pickup]), "orders": kinds(trips[~trips.pickup])}).fillna(0).astype(int)

# %% [markdown]
# ## Times of their own
#
# Motorcycles pass the queues that hold cars up, so give them [their own skims](../files/skims.qmd#classes). The example
# has no congestion. Say that all trips from 7:00 to 19:00 take 80% longer by car, and 20% longer by motorcycle. First,
# motorcycles ride at the speed of cars, and then at their own:

# %%
free_flow = model.skims.free_flow("motorcycle")


def slow_down(factor: float) -> None:
    """Make the motorcycles' trips from 7:00 to 19:00 longer by a factor"""
    for period in model.periods:
        busy = 7 <= period.start < 19
        skims = AequilibraeMatrix(index=model.zone_ids)
        skims["time"] = free_flow * (factor if busy else 1.0)
        skims["distance"] = model.skims.road("motorcycle", period.name)[1]
        model.skims.set_road(period.name, skims, ["motorcycle"])


def result() -> dict[str, float]:
    """What the express riders of the last run did"""
    waited = model.trips[model.trips.demand == "express"].waited.dropna()
    return {
        "orders brought": len(waited),
        "find nobody": (model.undone.segment == "express").sum(),
        "mean minutes to the door": waited.mean(),
        "km an order": model.trips[model.trips.segment == "express_riders"].km.sum() / len(waited),
    }


rows = {}
for name, factor in {"at the speed of cars": 1.8, "at their own": 1.2}.items():
    slow_down(factor)
    model.run()
    rows[name] = result()
pd.DataFrame(rows).round(2)

# %% [markdown]
# ## The same parcels through a depot
#
# Some carriers collect parcels first, and send motorcycles out from a depot with a round of many. That is the chain of
# [parcels](../concepts/parcels.qmd), with motorcycles as its class. Here the same customers get as many parcels, from
# the depot of the express carrier:

# %%
rounds = {
    "chain": "parcels",
    "class": "motorcycle",
    "parcels": settings["segments"]["express"]["orders"],
    "carriers": {"depot_express": 1},
    "start_hours": {8: 0.5, 13: 0.5},
    "max_stops": 25,
    "max_hours": 5,
    "stop_minutes": 4,
}
settings["segments"]["express"] = rounds
del settings["segments"]["express_riders"]
_ = path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")
slow_down(1.0)
model.run()
door_to_door = model.totals().loc["express_riders"]
with Project.open(root) as project:
    model = project.run["freight_model"]()
from_depot = model.totals().loc["express"]
both = pd.DataFrame({"from door to door": door_to_door, "from a depot": from_depot}).loc[
    ["vehicle_days", "stops", "km"]
]
both.loc["km a parcel"] = both.loc["km"] / both.loc["stops"]
both.round(1)

# %%
fig, ax = plt.subplots(figsize=(6, 2.2), layout="constrained")
ax.barh(both.columns, both.loc["km a parcel"], 0.5, color=["#257de0", "#f47230"])
for y, km in enumerate(both.loc["km a parcel"]):
    ax.text(km, y, f" {km:.1f}", va="center")
ax.set(xlabel="km by motorcycle for each parcel")
ax.invert_yaxis()
ax.spines[["top", "right", "left"]].set_visible(False)

# %% [markdown]
# A round has several times fewer km for each parcel. But these leave out how the parcels got to the depot, and no
# parcel arrives within the hour. A city can have both, each as a segment with its own orders: see [which chain for
# which motorcycle](../concepts/on_demand.qmd#motorcycles).
