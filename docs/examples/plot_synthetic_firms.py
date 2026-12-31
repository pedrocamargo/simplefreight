# %% [raw]
# ---
# title: "Synthetic firms"
# description: "Synthesising firms from zone employment and size bands, adding floor area, and running the model."
# categories: [Lists]
# order: 1
# ---

# %% [markdown]
# [`synthesise_firms`](`simplefreight.synthesis.synthesise_firms`) generates a region's
# [firms](../synthesis/index.qmd) from available tables: here, Mount Isa's zone employment and made-up firm-size bands
# by industry.

# %%
import shutil
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from aequilibrae.project.project import Project

from simplefreight.synthesis import synthesise_firms, synthesise_variable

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
# Without a firm-count target, total firms follow from zone jobs and the mean band size.

# %%
firms = synthesise_firms(jobs, sizes=sizes)
firms.sort_values("jobs", ascending=False).head()

# %%
firms.groupby("industry").jobs.agg(["size", "sum", "mean", "max"]).round(1)

# %% [markdown]
# Zone employment totals match exactly:

# %%
made = firms.pivot_table(index="zone_id", columns="industry", values="jobs", aggfunc="sum", fill_value=0)
(made.reindex(index=jobs.index, columns=jobs.columns, fill_value=0) == jobs).all().all()

# %% [markdown]
# ## With what you know
#
# Suppose a register lists 110 industrial firms, including a known 2,000-job mine in the top industrial zone (made-up
# figures). Synthetic firms fill the remaining jobs:

# %%
mine = pd.DataFrame({"zone_id": [jobs.industrial.idxmax()], "industry": "industrial", "jobs": 2000})
number = pd.Series({"industrial": 110})
firms = synthesise_firms(jobs, sizes=sizes, firms=number, known=mine)
firms.groupby("industry").jobs.agg(["size", "sum", "mean", "max"]).round(1)

# %% [markdown]
# ## Their floor area
#
# [`synthesise_variable`](`simplefreight.synthesis.synthesise_variable`) attaches
# [another size variable](../synthesis/variables.qmd): here, floor area from m² per job, constrained to a made-up
# 60,000 m² total in the top retail zone:

# %%
per_job = {"retail": 35, "service": 20, "industrial": 90}
centre = jobs.retail.idxmax()
area = pd.Series({centre: 60_000}).rename_axis("zone_id")
firms = synthesise_variable(firms, "floor_area", per_job=per_job, totals=area, power=0.9, spread=0.4)
firms[firms.zone_id == centre].floor_area.sum().round()

# %%
firms.groupby("industry")[["jobs", "floor_area"]].agg(["sum", "median"]).round()

# %% [markdown]
# ## In the model
#
# Save the synthetic list beside `settings.yml`, drop the two unused industries, and switch `deliveries` to scale with
# `floor_area` (`jobs_power: 0`, rates per m²):

# %%
firms.to_csv(root / "freight" / "firms.csv", index=False)
path = root / "freight" / "settings.yml"
settings = yaml.safe_load(path.read_text(encoding="utf-8"))


def without(section: dict) -> None:
    """Leave out the industries that no firm has, at any depth"""
    for key in [key for key in section if key in ("office", "other")]:
        del section[key]
    for part in section.values():
        if isinstance(part, dict):
            without(part)


without(settings["classes"])
without(settings["segments"])
settings["segments"]["deliveries"]["receives"] = {
    "firms": {"retail": 0.05, "service": 0.02, "industrial": 0.02},
    "jobs_power": 0,
    "powers": {"floor_area": 0.5},
}
path.write_text(yaml.safe_dump(settings, sort_keys=False), encoding="utf-8")

model = project.run["freight_model"]()
project.close()
model.totals().round(1)

# %% [markdown]
# ## Vehicles by size of firm
#
# Because firm fleets scale with the square root of jobs, small firms own a larger share of vehicles than of jobs:

# %%
bands = pd.cut(
    firms.jobs, [0, 4, 9, 19, 49, 99, float("inf")], labels=["1–4", "5–9", "10–19", "20–49", "50–99", "100+"]
)
vehicles = model.vehicles[model.vehicles.firm_id >= 0]
owner = bands.set_axis(firms.firm_id)
shares = pd.DataFrame(
    {
        "firms": firms.groupby(bands, observed=False).size(),
        "jobs": firms.groupby(bands, observed=False).jobs.sum(),
        "vehicles": vehicles.groupby(vehicles.firm_id.map(owner), observed=False).size(),
    }
)
shares = 100 * shares / shares.sum()
fig, ax = plt.subplots(figsize=(8, 3.2), layout="constrained")
shares.plot.bar(ax=ax, color=["#939faa", "#257de0", "#f47230"], width=0.75, edgecolor="white")
ax.set(xlabel="Jobs of the firm", ylabel="% of the town")
ax.tick_params(axis="x", rotation=0)
ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)
