# %% [raw]
# ---
# title: "A full run on an AequilibraE project"
# description: "The model in its project: settings, run module, a simulated day and the vehicles on each road."
# categories: [Full example]
# order: 1
# ---

# %% [markdown]
# The whole model on its AequilibraE project: skims, the tours of every commercial vehicle, and the assignment of their
# trips. The project holds the model, with its code in the run module and its settings in `freight/`
# ([setting up a model](../setup.qmd)).
#
# All the values of the example are made up, and it has no other traffic.

# %%
import shutil
import tempfile
from pathlib import Path

import geopandas as gpd
import maps
import matplotlib.pyplot as plt
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))  # a copy of the example's project

# %% [markdown]
# ## Settings
#
# One [settings file](../files/settings.qmd) has it all: periods, vehicle classes and segments.

# %%
print((root / "freight" / "settings.yml").read_text(encoding="utf-8"))

# %% [markdown]
# The rates and sizes name columns of the project's `zones` table:

# %%
project = Project.open(root)
zones = project.tables.zones.data.set_index("zone_id")
zones[["households", "emp_industrial", "emp_retail", "emp_service", "emp_office", "emp_other"]].describe().round(1)

# %% [markdown]
# ## Run
#
# `project.run` has the functions that `parameters.yml` lists. `freight_model` makes the skims, simulates the day,
# assigns the trips and returns the model.

# %%
model = project.run["freight_model"]()
model.totals().round(1)

# %% [markdown]
# ## Tours and trips
#
# A row per vehicle:

# %%
model.tours.head().T

# %% [markdown]
# And a row per trip:

# %%
model.trips.head(8)

# %% [markdown]
# ## The day
#
# Trips by the hour that they start in:

# %%
colors = {"trades": "#257de0", "parcels": "#00b894", "deliveries": "#f47230"}
hourly = model.trips.groupby(["hour", "segment"], observed=True).weight.sum().unstack(fill_value=0)
fig, ax = plt.subplots(figsize=(8, 3.5), layout="constrained")
hourly.reindex(range(24), fill_value=0).plot.bar(ax=ax, stacked=True, color=colors, width=0.85, edgecolor="white")
ax.set(xlabel="Hour of departure", ylabel="Trips")
ax.tick_params(axis="x", rotation=0)
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)

# %% [markdown]
# ## Outputs
#
# The run wrote the tours, trips and [summary](../files/outputs.qmd), and a matrix per period:

# %%
sorted(path.name for folder in ("demand_results", "matrices") for path in (root / folder).iterdir())

# %% [markdown]
# ## Vehicles on each road
#
# The vehicles by link, class and direction are in the project's results database, as `freight_<period>`.

# %%
flows = [project.results.get_results(f"freight_{period.name}").set_index("link_id") for period in model.periods]
daily = sum(frame["lcv_tot"] + frame["rigid_tot"] for frame in flows)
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
