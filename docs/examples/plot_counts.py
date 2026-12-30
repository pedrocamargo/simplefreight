# %% [raw]
# ---
# title: "Fitting the rates to traffic counts"
# description: "Volumes by segment at the count sites, a factor with its error for each, and sites kept out as a check."
# categories: [Calibration]
# order: 2
# ---

# %% [markdown]
# [`fit_to_counts`](`simplefreight.FreightModel.fit_to_counts`) scales the rates of each segment to classified counts
# ([counts](../concepts/calibration.qmd#counts)). To see if it works, this example makes its own counts from a town
# whose true rates it knows, and then tries to find them.

# %%
import shutil
import sys
import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from aequilibrae.matrix import AequilibraeMatrix
from aequilibrae.project.project import Project

temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # removed when the example ends
root = Path(shutil.copytree("mount_isa", Path(temporary.name) / "mount_isa"))
sys.path.insert(0, str(root))
from run.simplefreight_aequilibrae import link_volumes  # noqa: E402 # ty: ignore[import-not-found], the example's run module

project = Project.open(root)
model = project.run["freight_model"]()
# Counts don't tell the vehicles of gig workers from those of residents, so their number and the orders stay
segments = {
    name: section for name, section in model.settings.segments.items() if section["chain"] not in ("gig", "on_demand")
}


# %%
def volumes() -> pd.DataFrame:
    """The vehicles of the last run on each link in a day, by segment"""
    day = AequilibraeMatrix(index=model.zone_ids)
    periods = [model.trip_matrices(period.name, by="segment") for period in model.periods]
    day.update({name: sum(np.array(matrix[name]) for matrix in periods) for name in segments})
    flows = link_volumes(project, day)
    return pd.DataFrame({name: flows[f"{name}_tot"] for name in segments})


def scale(factors: dict[str, float]) -> None:
    """Multiply the rates of some segments"""
    for name, factor in factors.items():
        rates = {"trades": "goes_out", "care": "goes_out", "deliveries": "receives", "parcels": "parcels"}[name]
        section = segments[name][rates]
        for part in (
            [section] if rates == "goes_out" else [section[key] for key in ("firms", "households") if key in section]
        ):
            for key in part:
                part[key] *= factor


# %% [markdown]
# ## Counts of a known town
#
# In the true town, there are 30% more vans of trades out, 30% fewer parcels and 80% more deliveries than the model has.
# Forty sites count light vehicles and trucks, each with an error of about 10%.
#
# The town has only 74 rigid trucks, and where they drive on a single day is mostly chance. So the counts are the mean
# of 20 days, and the model's volumes of 20 others, with `replications` and another seed.

# %%
model.settings.replications = 20
truth = {"trades": 1.3, "parcels": 0.7, "deliveries": 1.8}
scale(truth)
model.settings.seed = 99
model.run()
true_volumes = volumes()

scale({name: 1 / factor for name, factor in truth.items()})
model.settings.seed = 1
model.run()
modelled = volumes()

draws = np.random.default_rng(1)
busy = true_volumes.index[true_volumes.sum(axis=1) > 50]
sites = draws.choice(busy, 40, replace=False)
classes = {"lcv": ["trades", "care", "parcels"], "rigid": ["deliveries"]}
rows = []
for vehicle_class, names in classes.items():
    count = true_volumes.loc[sites, names].sum(axis=1) * draws.normal(1, 0.1, len(sites))
    rows.append(modelled.loc[sites, names].assign(site=sites, vehicle_class=vehicle_class, count=count.round()))
counts = pd.concat(rows, ignore_index=True)
counts.groupby("vehicle_class").head(3)

# %% [markdown]
# A row is a site and a vehicle class. The columns of the segments that the count doesn't include are empty.
#
# ## The fit
#
# A quarter of the sites stay out, to check the result.

# %%
kept_out = counts.site.isin(sites[:10])
report = model.fit_to_counts(counts[~kept_out])
report.assign(truth=truth).round(2)

# %% [markdown]
# `error` is the standard error of the factor, and `from_counts` how much of it the counts decide. Trades, care
# and parcels are in the same counts of light vehicles, and few of these are parcels. So the counts say least about
# the parcels.
#
# ## Run and fit again
#
# The factor of the deliveries is too low. A firm with more of them fills its trucks better and drives less between
# them, so the traffic grows less than the rates. The model has to run again with the new rates, and then the fit too,
# until the factors stay near 1. `applied` keeps the first rates as the reference, which holds segments of which the
# counts say little:

# %%
found = report.factor.copy()
for _ in range(3):
    model.run()
    fitted = volumes()
    for name in segments:
        counts[name] = counts[name].mask(counts[name].notna(), fitted.loc[counts.site, name].to_numpy())
    report = model.fit_to_counts(counts[~kept_out], applied=found)
    found *= report.factor
pd.DataFrame({"last factor": report.factor, "all of them": found, "truth": truth}).round(2)

# %% [markdown]
# ## The sites kept out
#
# The volumes of the model at the sites that no fit has seen, with the first rates and the last:

# %%
model.run()
fitted = volumes()
project.close()

fig, axes = plt.subplots(1, 2, figsize=(9, 4.5), layout="constrained")
for ax, (vehicle_class, names) in zip(axes, classes.items(), strict=True):
    chosen = counts[kept_out & (counts.vehicle_class == vehicle_class)]
    top = 1.1 * max(chosen["count"].max(), fitted.loc[chosen.site, names].sum(axis=1).max())
    ax.axline((0, 0), slope=1, color="#ddddd8", zorder=0)
    for result, color, label in ((modelled, "#939faa", "before"), (fitted, "#f47230", "after")):
        ax.scatter(
            chosen["count"],
            result.loc[chosen.site, names].sum(axis=1),
            color=color,
            edgecolor="white",
            s=50,
            label=label,
        )
    ax.set(title=vehicle_class, xlabel="Counted", ylabel="Modelled", xlim=(0, top), ylim=(0, top))
    ax.spines[["top", "right"]].set_visible(False)
_ = axes[0].legend(frameon=False)

# %% [markdown]
# With real counts, first take the vehicles that the model doesn't have out of them, in the column `other`: buses,
# external trucks and through trucks.
