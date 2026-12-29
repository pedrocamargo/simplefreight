# %% [raw]
# ---
# title: "A vehicle's day, by kind of tour"
# description: "A sequential tour, a stop at a time, and planned tours of a depot, on a map and by the clock."
# categories: [Step by step]
# order: 1
# ---

# %% [markdown]
# The two [kinds of tour](../concepts/index.qmd), one vehicle at a time.

# %%
import shutil
import tempfile
from pathlib import Path

import maps
import matplotlib.pyplot as plt
import numpy as np
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
with Project.open(root) as project:
    model = project.run["freight_model"]()
tours, trips = model.tours, model.trips

# %% [markdown]
# ## A sequential tour
#
# A trades vehicle with six stops that starts at the driver's home. At each one it [chooses the
# next](../concepts/sequential-tours.qmd#next-stop) from where it is, and
# [whether to go on](../concepts/sequential-tours.qmd#go-on).

# %%
trades = tours[(tours.segment == "trades") & (tours.stops == 6) & (tours.origin_id != tours.base_zone_id)]
vehicle = trades.iloc[0]
vehicle

# %%
trips.loc[
    trips.tour_id == vehicle.tour_id, ["trip_id", "origin_id", "destination_id", "departure_time", "minutes", "km"]
].round(2)


# %%
def draw(ax, xy: np.ndarray, tour_id: int, color: str) -> None:
    """Draw the trips of a tour as arrows between the zones, with the numbers of the stops in each"""
    mine = trips[trips.tour_id == tour_id]
    position = np.searchsorted(model.zone_ids, mine[["origin_id", "destination_id"]])
    for number, (start, end) in enumerate(position, 1):
        style = {"arrowstyle": "-|>", "color": color, "linewidth": 1.6, "shrinkA": 4, "shrinkB": 4}
        ax.annotate("", xy[end], xy[start], arrowprops=style | {"linestyle": ":" if number == len(position) else "-"})
    ax.scatter(*xy[position[0, 0]], s=70, color=color, marker="s", zorder=3)
    for zone, stops in mine.iloc[:-1].groupby("destination_id").trip_id:
        label = ", ".join(map(str, stops)) if len(stops) < 4 else f"{stops.min()}–{stops.max()}"
        place = xy[np.searchsorted(model.zone_ids, zone)]
        ax.annotate(label, place, xytext=(5, 5), textcoords="offset points", fontsize=8, annotation_clip=True)


fig, ax = plt.subplots(figsize=(8, 8), layout="constrained")
xy = maps.base_map(ax, root, model.zone_ids, "A trades vehicle: square, its start; dotted, the way back")
draw(ax, xy, vehicle.tour_id, "#257de0")

# %% [markdown]
# ## The planned tours of a depot
#
# The parcel depot with most stops. Its stops were chosen first and then [joined into
# tours](../concepts/planned-tours.qmd#savings). A zone with many stops has them one after the other.

# %%
parcels = tours[tours.segment == "parcels"]
depot = parcels.groupby("base_zone_id").stops.sum().idxmax()
parcels[parcels.base_zone_id == depot][["tour_id", "stops", "km", "start_time", "end_time"]].round(2)

# %%
fig, ax = plt.subplots(figsize=(8, 8), layout="constrained")
maps.base_map(ax, root, model.zone_ids, f"Three parcel tours of the depot in zone {depot}")
in_town = trips[trips.tour_id.isin(parcels[parcels.base_zone_id == depot].tour_id)]
in_town = in_town.groupby("tour_id").minutes.max().nsmallest(3).index  # without those to the outskirts
for tour_id, color in zip(in_town, ("#257de0", "#f47230", "#00b894"), strict=True):
    draw(ax, xy, tour_id, color)

# %% [markdown]
# ## On the clock
#
# Each bar is a stop, and each gap a trip: the trades vehicle first, and below it the parcel tours.

# %%
stop_hours = {name: segment["stop_minutes"] / 60 for name, segment in model.settings.segments.items()}
shown = [vehicle.tour_id, *in_town]
fig, ax = plt.subplots(figsize=(8, 2.4), layout="constrained")
for row, (tour_id, color) in enumerate(zip(shown, ("#16191d", "#257de0", "#f47230", "#00b894"), strict=False)):
    mine = trips[trips.tour_id == tour_id].iloc[:-1]  # without the way back, which ends in no stop
    arrival = mine.departure_time + mine.minutes / 60
    ax.barh(row, stop_hours[tours.segment[tour_id]], left=arrival, color=color, edgecolor="white", height=0.6)
ax.set(xlabel="Clock hour", yticks=range(len(shown)), yticklabels=[f"tour {tour_id}" for tour_id in shown])
ax.invert_yaxis()
ax.spines[["top", "right", "left"]].set_visible(False)
