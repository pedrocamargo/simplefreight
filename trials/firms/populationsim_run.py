"""PopulationSim 0.10.0, unmodified: a firm is a household, and each of its jobs a person.
python populationsim_run.py abc|lyon free|sample SIZES_PER_BAND JOBS_IMPORTANCE [bump]"""

import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

here = Path(__file__).parent
sys.path.insert(0, str(here))
from prep import BANDS, published, truth  # noqa: E402
from score import score  # noqa: E402

area, seed_kind = sys.argv[1:3]
per_band, jobs_weight = (int(x) for x in (sys.argv[3:5] or (5, 1000)))
d = truth(area)
zones, bands = published(d)
bump = len(sys.argv) > 5
if bump:
    k = zones.loc["manufacturing"].jobs.idxmax()
    zones.loc[("manufacturing", k), "jobs"] = round(
        zones.loc[("manufacturing", k), "jobs"] * 1.2
    )  # 20% more jobs in one zone
industries = sorted(d.industry.unique())
code = {n: i for i, n in enumerate(industries)}
w = here / "work" / f"ps_{area}_{seed_kind}_{per_band}_{jobs_weight}{'_bump' * bump}"
shutil.rmtree(w, ignore_errors=True)
for x in ("configs", "data", "output"):
    (w / x).mkdir(parents=True)
if seed_kind == "free":  # no sample: sizes spread over each band, with whole weights that add up to about its firms
    rows, upper = [], dict(zip(BANDS, np.append(BANDS[1:], 0), strict=False))
    for (i, b), row in bands.iterrows():
        mean = row.jobs / row.firms
        top = upper[b] - 1 if upper[b] else max(2 * mean - b, b)
        k = int(min(row.firms, per_band, top - b + 1))
        sizes = np.unique(np.round(np.linspace(b, top, k) if k > 2 else np.full(k, mean)).astype(int))
        rows += [(i, x, b, max(int(row.firms / len(sizes)), 1)) for x in sizes]
    s = pd.DataFrame(rows, columns=["industry", "jobs", "band", "weight"])
else:  # 5% of the real firms, as a user with a register could have
    s = d.sample(frac=0.05, random_state=1)[["industry", "jobs", "band"]].assign(weight=20.0)
s = s.reset_index(drop=True)
s.insert(0, "firm", s.index + 1)
s["ind"] = s.industry.map(code)
s["PUMA"] = 1
s["weight"] = s.weight.astype(int)
have = set(zip(s.industry, s.band, strict=False))
s[["firm", "PUMA", "ind", "jobs", "band", "weight"]].to_csv(w / "data/firms.csv", index=False)
p0 = p = s.loc[s.index.repeat(s.jobs), ["firm", "ind"]]
p.assign(per_num=p.groupby("firm").cumcount() + 1, PUMA=1).to_csv(w / "data/persons.csv", index=False)
taz = zones.unstack("industry", fill_value=0)
control = [("num_firms", "TAZ", 10**9, "FIRMS", "firms.weight > 0")]
t = pd.DataFrame({"TAZ": taz.index, "FIRMS": taz.firms.sum(axis=1).to_numpy()})
for n in industries:
    c = code[n]
    t[f"F{c}"], t[f"J{c}"] = taz.firms[n].to_numpy(), taz.jobs[n].to_numpy()
    control += [
        (f"firms_{c}", "TAZ", 100000, f"F{c}", f"firms.ind == {c}"),
        (f"jobs_{c}", "TAZ", jobs_weight, f"J{c}", f"persons.ind == {c}"),
    ]
r = {"REGION": 1}
for (n, b), row in bands.iterrows():
    if (n, b) not in have:
        continue  # a size the sample lacks can't be asked for
    c = code[n]
    r[f"B{c}_{b}"] = row.firms
    control.append((f"band_{c}_{b}", "REGION", 1000, f"B{c}_{b}", f"(firms.ind == {c}) & (firms.band == {b})"))
t.to_csv(w / "data/taz.csv", index=False)
pd.DataFrame([r]).to_csv(w / "data/region.csv", index=False)
pd.DataFrame({"TAZ": t.TAZ, "PUMA": 1, "REGION": 1}).to_csv(w / "data/cross.csv", index=False)
pd.DataFrame(
    [
        (a, g, "persons" if a.startswith("jobs") else "households", i, f, e.replace("firms.", "households."))
        for a, g, i, f, e in control
    ],
    columns=["target", "geography", "seed_table", "importance", "control_field", "expression"],
).to_csv(w / "configs/controls.csv", index=False)
(w / "configs/settings.yaml").write_text("""
INTEGERIZE_WITH_BACKSTOPPED_CONTROLS: True
SUB_BALANCE_WITH_FLOAT_SEED_WEIGHTS: False
GROUP_BY_INCIDENCE_SIGNATURE: True
USE_NUMBA: True
NUMBA_PRECISION: 'float64'
USE_SIMUL_INTEGERIZER: False
USE_CVXPY: False
INTEGERIZER_TIMEOUT: 30
max_expansion_factor: 1000000
geographies: [REGION, PUMA, TAZ]
seed_geography: PUMA
data_dir: data
input_table_list:
  - {tablename: households, filename: firms.csv, index_col: hh_id, rename_columns: {firm: hh_id}}
  - {tablename: persons, filename: persons.csv, rename_columns: {firm: hh_id}}
  - {tablename: geo_cross_walk, filename: cross.csv}
  - {tablename: TAZ_control_data, filename: taz.csv}
  - {tablename: REGION_control_data, filename: region.csv}
household_weight_col: weight
household_id_col: hh_id
total_hh_control: num_firms
control_file_name: controls.csv
output_tables: {action: include, tables: [expanded_household_ids]}
output_synthetic_population:
  household_id: firm_id
  households: {filename: firms.csv, columns: [ind, jobs, band]}
  persons: {filename: persons.csv, columns: [per_num]}
models: [input_pre_processor, setup_data_structures, initial_seed_balancing, meta_control_factoring,
  final_seed_balancing,
  integerize_final_seed_weights, sub_balancing.geography=TAZ, expand_households, write_tables]
resume_after:
""")
start = time.time()
p = subprocess.run(
    [
        sys.executable,
        "-m",
        "populationsim",
        "-w",
        str(w),
        "-c",
        str(w / "configs"),
        "-d",
        str(w / "data"),
        "-o",
        str(w / "output"),
    ],
    capture_output=True,
    text=True,
    cwd=w,
)
print(
    "PopulationSim,",
    seed_kind,
    len(s),
    "records",
    len(p0),
    "jobs in them",
    len(control),
    "controls: exit",
    p.returncode,
    round(time.time() - start, 1),
    "s",
)
if p.returncode:
    print((p.stdout + p.stderr)[-2500:])
    sys.exit(1)
x = next(iter((w / "output").glob("*expanded_household_ids*")))
f = (
    pd.read_csv(x)
    .merge(s[["firm", "industry", "jobs"]], left_on="hh_id", right_on="firm")
    .rename(columns={"TAZ": "zone_id"})
)
out = pd.DataFrame([score(f"PopulationSim, {seed_kind}, {per_band} sizes a band, jobs {jobs_weight}", f, d)]).set_index(
    "case"
)
print(out.round(2).to_string())
