# %% [raw]
# ---
# title: "A full run on an AequilibraE project"
# description: "From firm and household lists to a simulated day and the vehicles on each road."
# categories: [Full example]
# order: 1
# ---

# %% [markdown]
# A complete run on an AequilibraE project: input firms and households, firm vehicles, simulated tours and link
# assignment. The project stores the run module and puts model files in `freight/`
# ([setting up a model](../setup.qmd)).
#
# All model values are made up, and there is no background traffic.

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
# A [list of firms](../files/firms.qmd), one row per workplace:

# %%
firms = pd.read_csv(root / "freight" / "firms.csv", index_col="firm_id")
firms.head()

# %%
firms.groupby("industry").jobs.agg(firms="size", jobs="sum", largest="max")

# %% [markdown]
# A [list of households](../files/households.qmd) from simpletour's population synthesiser:

# %%
households = pd.read_csv(root / "freight" / "households.csv", index_col="household_id")
households.head()

# %% [markdown]
# ## Settings
#
# One [settings file](../files/settings.qmd) holds every parameter: each firm's vehicle classes and what each segment
# does with them.

# %%
print((root / "freight" / "settings.yml").read_text(encoding="utf-8"))

# %% [markdown]
# ## Run
#
# `project.run` exposes the functions listed in `parameters.yml`. `freight_model` builds skims, simulates the day,
# assigns trips and returns the model.

# %%
project = Project.open(root)
model = project.run["freight_model"]()
model.totals().round(1)

# %% [markdown]
# ## Vehicles, tours and trips
#
# One row per vehicle, linked to its firm. Parcel depot vans list a `carrier`, and gig vehicles also record their
# person and household:

# %%
vehicles = model.vehicles
vehicles.head()

# %%
vehicles.groupby(["assignment_class", "carrier"], observed=True, dropna=False)[
    ["electric", "tours", "stops", "km"]
].sum()

# %% [markdown]
# One row per tour:

# %%
model.tours.head().T

# %% [markdown]
# One row per trip, with its customer firm or household:

# %%
model.trips.head(8)

# %% [markdown]
# ## Who makes the trips
#
# Firm-based tours can be grouped by industry or firm size. Daily km by industry:

# %%
tours = model.tours[model.tours.firm_id >= 0]
tours.groupby([tours.firm_id.map(firms.industry), "segment"], observed=True).km.sum().unstack().round(0)

# %% [markdown]
# ## The day
#
# Trips by departure hour:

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
# The run writes vehicles, tours, trips, a [summary](../files/outputs.qmd) and one matrix per period:

# %%
sorted(path.name for folder in ("demand_results", "matrices") for path in (root / folder).iterdir())

# %% [markdown]
# ## Vehicles on each road
#
# Link flows by class and direction live in the results database as `freight_<period>`. E-bikes are excluded from road
# assignment and do not appear on this map.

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
