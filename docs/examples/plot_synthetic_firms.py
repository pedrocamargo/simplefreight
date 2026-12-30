# %% [raw]
# ---
# title: "Synthetic firms"
# description: "The firms of a town from its jobs and a table of sizes, and the zone columns that the model reads."
# categories: [Synthetic firms]
# order: 1
# ---

# %% [markdown]
# [`synthesise_firms`](`simplefreight.synthesis.synthesise_firms`) makes a region's [firms](../synthesis/index.qmd)
# from the tables that there are. Here they are the jobs of each zone of Mount Isa and, made up, the sizes of firms by
# industry.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from aequilibrae.project.project import Project
from maps import zone_map

from simplefreight.synthesis import synthesise_firms

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
project = Project.open(root)
zones = project.tables.zones.data.set_index("zone_id")
jobs = (
    zones[["emp_retail", "emp_service", "emp_industrial"]].round().set_axis(["retail", "service", "industrial"], axis=1)
)
sizes = pd.DataFrame(
    {1: [60, 65, 50], 5: [20, 18, 20], 10: [12, 10, 14], 20: [6, 5, 10], 50: [2, 2, 6]},
    index=["retail", "service", "industrial"],
)
sizes  # firms with 1 to 4 jobs, 5 to 9, and so on

# %% [markdown]
# ## From jobs by zone
#
# Without their number, there are as many firms as the jobs make at the mean size.

# %%
firms = synthesise_firms(jobs, sizes=sizes)
firms.sort_values("jobs", ascending=False).head()

# %%
firms.groupby("industry").jobs.agg(["size", "sum", "mean", "max"]).round(1)

# %% [markdown]
# Every zone has exactly its jobs:

# %%
made = firms.pivot_table(index="zone_id", columns="industry", values="jobs", aggfunc="sum", fill_value=0)
(made.reindex(index=jobs.index, columns=jobs.columns, fill_value=0) == jobs).all().all()

# %% [markdown]
# ## With what you know
#
# Say that the town's register counts 110 industrial firms, and that the mine and its 2,000 jobs, in the zone with the
# most industrial jobs, are known. The other firms make up the rest. The numbers are made up too.

# %%
mine = pd.DataFrame({"zone_id": [jobs.industrial.idxmax()], "industry": "industrial", "jobs": 2000})
number = pd.Series({"industrial": 110})
firms = synthesise_firms(jobs, sizes=sizes, firms=number, known=mine)
firms.groupby("industry").jobs.agg(["size", "sum", "mean", "max"]).round(1)

# %% [markdown]
# ## Columns for the model
#
# The model reads zone columns. Say that a shop's deliveries grow with the square root of its jobs: many small shops get
# more of them than a large one with as many jobs. The column goes into the `zones` table of the project, with its
# description.

# %%
shops = firms[firms.industry == "retail"]
zones["shop_size"] = (shops.jobs**0.5).groupby(shops.zone_id).sum().reindex(zones.index, fill_value=0)
project.tables.zones.fields.add("shop_size", "Sum of the square roots of the jobs of the shops", "REAL")
with project.db_connection as connection:
    connection.executemany(
        "UPDATE zones SET shop_size = ? WHERE zone_id = ?", [(size, zone) for zone, size in zones.shop_size.items()]
    )

# %% [markdown]
# The settings then name it. Here the deliveries choose their stops by it instead of by the retail jobs:

# %%
path = root / "freight" / "settings.yml"
settings = yaml.safe_load(path.read_text(encoding="utf-8"))
size = settings["segments"]["deliveries"]["next_stop"]["size"]
del size["emp_retail"]
size["shop_size"] = 3.4  # so that the shops of the town keep their part of the stops
path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")

model = project.run["freight_model"]()
project.close()
model.totals().round(1)

# %% [markdown]
# The two zones with most of the retail jobs have large shops, so their part of the size is smaller than of the jobs:

# %%
shares = 100 * zones[["emp_retail", "shop_size"]] / zones[["emp_retail", "shop_size"]].sum()
style = {"cmap": "Blues", "vmin": 0, "vmax": shares.max().max(), "edgecolor": "#939faa", "linewidth": 0.4}
fig, axes = plt.subplots(1, 2, figsize=(9, 4.5), layout="constrained")
for ax, column, title in zip(axes, shares, ("Retail jobs", "Size of the shops"), strict=True):
    zone_map(ax, root, zones.index.to_numpy(), shares[column].to_numpy(), f"{title}, % of the town", **style)
