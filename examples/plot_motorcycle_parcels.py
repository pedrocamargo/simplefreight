# %% [raw]
# ---
# title: "Parcels by motorcycle, from door to door"
# description: "Door-to-door motorcycle deliveries with dedicated skims, compared with depot-based rounds."
# categories: [Step by step]
# order: 3
# ---

# %% [markdown]
# In cities such as São Paulo and Rio de Janeiro, motorcycles carry documents, parts and parcels door to door within an
# hour. This example adds those orders to Mount Isa, gives motorcycles dedicated congested skims, and compares
# door-to-door riders against depot-based motorcycle rounds.
#
# All values are made up for a much smaller town; only the settings structure transfers.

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
# Orders use [on-demand deliveries](../concepts/on_demand.qmd) and riders use [gig deliveries](../concepts/gig.qmd).
# Firms receive most orders, sent by offices, shops and workshops, alongside smaller household-to-household volumes
# (e.g. second-hand goods) across the workday with a 60-minute cap:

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
# Senders and recipients by industry:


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
# Motorcycles filter past car queues, so assign them [dedicated skims](../files/skims.qmd#classes). Because the example
# network has no congestion, we scale 7:00–19:00 travel times by +80% for cars and +20% for motorcycles, comparing
# car-speed versus lane-filtering skims:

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
# Carriers can also consolidate parcels at a depot and dispatch multi-stop motorcycle rounds using
# [`chain: parcels`](../concepts/parcels.qmd). Below, the same customers receive the same volume from `depot_express`:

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
# Depot rounds use several times fewer km per parcel, excluding inbound trunking to the depot and same-hour delivery.
# Both services can coexist as separate segments; see
# [which chain for which motorcycle](../concepts/on_demand.qmd#motorcycles).
