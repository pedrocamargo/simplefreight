# %% [raw]
# ---
# title: "A full run on an AequilibraE project"
# description: "From the lists of firms and households to a simulated day and the vehicles on each road."
# categories: [Full example]
# order: 1
# ---

# %% [markdown]
# The whole model on its AequilibraE project: the firms and households that it starts from, the vehicles of each firm,
# their tours, and the assignment of their trips. The project holds the model, with its code in the run module and its
# files in `freight/` ([setting up a model](../setup.qmd)).
#
# All the values of the example are made up, and it has no other traffic.

# %%
import shutil
import tempfile
from pathlib import Path

import geopandas as gpd
import maps
import matplotlib.pyplot as plt
import pandas as pd
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))  # a copy of the example's project

# %% [markdown]
# ## What it starts from
#
# A [list of firms](../files/firms.qmd), with a row for each workplace of the town:

# %%
firms = pd.read_csv(root / "freight" / "firms.csv", index_col="firm_id")
firms.head()

# %%
firms.groupby("industry").jobs.agg(firms="size", jobs="sum", largest="max")

# %% [markdown]
# And a [list of households](../files/households.qmd), from simpletour's population synthesizer:

# %%
households = pd.read_csv(root / "freight" / "households.csv", index_col="household_id")
households.head()

# %% [markdown]
# ## Settings
#
# One [settings file](../files/settings.qmd) has the values of every decision: the vehicles that firms have, by class,
# and what each segment of work does with them.

# %%
print((root / "freight" / "settings.yml").read_text(encoding="utf-8"))

# %% [markdown]
# ## Run
#
# `project.run` has the functions that `parameters.yml` lists. `freight_model` makes the skims, simulates the day,
# assigns the trips and returns the model.

# %%
project = Project.open(root)
model = project.run["freight_model"]()
model.totals().round(1)

# %% [markdown]
# ## Vehicles, tours and trips
#
# A row per vehicle, with the firm that has it. Vans of parcel depots have no firm, but a carrier, and the vehicles of
# gig workers have the person and household too:

# %%
vehicles = model.vehicles
vehicles.head()

# %%
vehicles.groupby(["assignment_class", "carrier"], observed=True, dropna=False)[
    ["electric", "tours", "stops", "km"]
].sum()

# %% [markdown]
# A row per tour:

# %%
model.tours.head().T

# %% [markdown]
# And a row per trip, with the firm or household that is the customer:

# %%
model.trips.head(8)

# %% [markdown]
# ## Who makes the trips
#
# As these tours have a firm, any result can be by industry or size of firm. The km of the day by industry:

# %%
tours = model.tours[model.tours.firm_id >= 0]
tours.groupby([tours.firm_id.map(firms.industry), "segment"], observed=True).km.sum().unstack().round(0)

# %% [markdown]
# ## The day
#
# Trips by the hour that they start in:

# %%
colors = {
    "trades": "#257de0",
    "deliveries": "#f47230",
    "parcels": "#00b894",
    "care": "#8a5a00",
    "gig": "#7c4dbd",
    "riders": "#e87ba4",
}
hourly = model.trips.groupby(["hour", "segment"], observed=True).weight.sum().unstack(fill_value=0)
fig, ax = plt.subplots(figsize=(8, 3.5), layout="constrained")
hourly = hourly.reindex(index=range(24), columns=list(colors), fill_value=0)
hourly.plot.bar(ax=ax, stacked=True, color=colors, width=0.85, edgecolor="white")
ax.set(xlabel="Hour of departure", ylabel="Trips")
ax.tick_params(axis="x", rotation=0)
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## Outputs
#
# The run wrote the vehicles, tours, trips and [summary](../files/outputs.qmd), and a matrix per period:

# %%
sorted(path.name for folder in ("demand_results", "matrices") for path in (root / folder).iterdir())

# %% [markdown]
# ## Vehicles on each road
#
# The vehicles by link, class and direction are in the project's results database, as `freight_<period>`. E-bikes aren't
# on this map, as they take no room of the cars.

# %%
flows = [project.results.get_results(f"freight_{period.name}").set_index("link_id") for period in model.periods]
motor = [name for name, section in model.settings.classes.items() if "speed" not in section]  # those assigned
daily = sum(frame[[f"{name}_tot" for name in motor]].sum(axis=1) for frame in flows)
links = project.tables.links.data.set_index("link_id")
project.close()

# %%
# thumbnail: 2
roads = gpd.GeoDataFrame(links.assign(vehicles=daily)).dropna(subset="vehicles")
roads = roads[roads.link_type != "centroid_connector"].sort_values("vehicles")
fig, ax = plt.subplots(figsize=(9, 9), layout="constrained")
_ = maps.base_map(ax, root, model.zone_ids, "Commercial vehicles per day, made-up values")
width = 0.3 + 4 * roads.vehicles / roads.vehicles.max()
_ = roads.plot(ax=ax, column="vehicles", linewidth=width, cmap="viridis_r", legend=True, legend_kwds={"shrink": 0.6})
