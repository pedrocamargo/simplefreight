# %% [raw]
# ---
# title: "Parcel depots"
# description: "Where the depots of two parcel carriers may be, the zones that each serves, and their vans' tours."
# categories: [Lists]
# order: 2
# ---

# %% [markdown]
# [`synthesise_depots`](`simplefreight.synthesis.synthesise_depots`) gives each zone the
# [depot](../synthesis/depots.qmd) of a carrier that serves it, from the number of depots. A town like Mount Isa has one
# or two of each carrier. Here, to show how it works, the post has four and an express carrier two.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project
from maps import base_map

from simplefreight.synthesis import synthesise_depots

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
project = Project.open(root)
zones = project.tables.zones.data.set_index("zone_id").sort_index()

ids, time = zones.index.to_numpy(), "free_flow_time"
free_flow = AequilibraeMatrix(index=ids)
free_flow["time"] = (
    project.road.build_graph("c", time, centroids=ids, skimming=[time]).compute_skims().results.skims[time]
)

# %% [markdown]
# ## Depots and territories
#
# The parcels of each zone are made up, from its households and jobs. The depots may be in the quarter of the zones with
# most industrial jobs.

# %%
jobs = zones.emp_retail + zones.emp_service + zones.emp_office
parcels = pd.DataFrame(
    {"depot_post": 0.5 * zones.households + 0.1 * jobs, "depot_express": 0.1 * zones.households + 0.3 * jobs}
)
sites = zones.index[zones.emp_industrial >= zones.emp_industrial.quantile(0.75)]
territories = synthesise_depots(parcels, free_flow, number={"depot_post": 4, "depot_express": 2}, sites=sites)
territories.head()

# %% [markdown]
# Each colour is a depot, the square, and the zones that it serves:

# %%
fig, axes = plt.subplots(1, 2, figsize=(9, 4.8), layout="constrained")
for ax, (carrier, title) in zip(axes, {"depot_post": "Post", "depot_express": "Express"}.items(), strict=True):
    xy = base_map(ax, root, ids, title)
    for depot, color in zip(territories[carrier].unique(), ("#257de0", "#f47230", "#00b894", "#8a5a00"), strict=False):
        mine = territories[carrier] == depot
        ax.scatter(*xy[mine].T, s=22, color=color)
        ax.scatter(*xy[ids == depot].T, s=90, color=color, marker="s", edgecolor="#16191d")

# %% [markdown]
# Say that one depot of the post is known, in the zone with most retail jobs. It stays there, and the others go where
# they serve the rest best:

# %%
known = pd.DataFrame({"carrier": ["depot_post"], "zone_id": [zones.emp_retail.idxmax()]})
territories = synthesise_depots(
    parcels, free_flow, number={"depot_post": 4, "depot_express": 2}, known=known, sites=sites
)
{carrier: sorted(territories[carrier].unique().tolist()) for carrier in territories}

# %% [markdown]
# ## In the model
#
# The example already has a depot of each carrier, in the columns `depot_post` and `depot_express` of the `zones` table.
# The new ones take their place:

# %%
with project.db_connection as connection:
    for carrier in territories:
        rows = [(int(depot), int(zone)) for zone, depot in territories[carrier].items()]
        connection.executemany(f"UPDATE zones SET {carrier} = ? WHERE zone_id = ?", rows)

# %% [markdown]
# The segment of parcels names the columns as its `carriers`, with the share of each:

# %%
settings = yaml.safe_load((root / "freight" / "settings.yml").read_text(encoding="utf-8"))
settings["segments"]["parcels"]

# %%
model = project.run["freight_model"]()
project.close()
model.totals().round(1)

# %% [markdown]
# The vans of each depot, and what they do:

# %%
vehicles = model.vehicles
vans = vehicles[(vehicles.firm_id < 0) & (vehicles.household_id < 0)]  # not those of firms or gig workers
by_depot = vans.groupby(["carrier", "base_zone_id"], observed=True)
by_depot.agg(vans=("vehicle_id", "size"), stops=("stops", "sum"), km=("km", "sum"), electric=("electric", "sum")).round(
    1
)

# %% [markdown]
# Every stop is at a household or a firm:

# %%
stops = model.trips[(model.trips.segment == "parcels") & (model.trips.customer_id >= 0)]
stops.customer.value_counts()
