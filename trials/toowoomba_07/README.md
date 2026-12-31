# Truck and road changes on Toowoomba 0.7

**The model copies of this trial, `project/`, `deploy/`, `notebooks/`, `development/`, `reports/`, `data/` and `runs/`, were deleted on 31 December 2026.** The model is `Models/toowoomba_07`; a script that reads a copy
needs a new one. Small results of its runs are in `work/run_results`.

The four changes found in `../toowoomba`, tried on a copy of `Models/toowoomba_07` and **installed there on 29 December
2026**, with `runs/final` as its final run.

1. **Outside trucks by type.** `heavy` becomes `external_rigid` and `external_articulated`, by the mix counted at each
   station, each with the values of the trucks inside the study area.
2. **Outside articulated trucks go to goods jobs**: manufacturing, transport and wholesale.
3. **Rigid trucks make three times the manual's trips in sparse zones**: 23 zones with at most 100 people and 100 jobs per
   km². The factor is the column `rigid_truck_factor` of the zones layer, which `commercial.yml` names.
4. **Fast highways get the delay of motorways**: trunk and primary roads of 90 km/h and more, 239 links and 138 km, at the
   same free-flow time.

Each truck type is scaled to its own counts: rigid 1.109, articulated 0.195. Light commercial vehicles keep 0.94.

## Files

| | |
| --- | --- |
| `changes.py` | makes the changes in a model folder |
| `check.py` | compares runs with the 34 count sites by type of vehicle |
| `project/`, `deploy/`, `notebooks/`, `development/`, `reports/` | the changed copy; `development/` has only what the reports need |
| `runs/control` | today's model, run again on this PC |
| `runs/first` | the changed model at gap 1e-3, which set the two scales |
| `runs/final` | the changed model at gap 1e-5, 3 feedback iterations; every assignment reached the gap |

`runs/control` repeats the model's own final run: daily volumes 1.064 against 1.065 times the counts, RMSE 26.6% in both.

## Result

| 34 count sites that set no input | today | changed | change of the RMSE, 90% range over sites |
| --- | --- | --- | --- |
| articulated trucks, model / count | 1.55 | 1.00 | |
| articulated trucks, R² and RMSE a day | 0.47, 257 | 0.81, 120 | -64% to -40% |
| rigid trucks, model / count | 0.83 | 1.00 | |
| rigid trucks, R² and RMSE a day | 0.58, 339 | 0.62, 317 | -18% to +8% |
| cars and vans, model / count | 1.08 | 1.09 | |
| cars and vans, R² and RMSE a day | 0.89, 2,410 | 0.89, 2,471 | 0% to +5% |

| validation tables | observed | today | changed |
| --- | --- | --- | --- |
| daily volumes, model / count | 1.00 | 1.064 | 1.082 |
| daily volumes, percent RMSE | | 26.6% | 26.8% |
| sites with a daily GEH under 5 (of 34) | | 23 | 24 |
| screenlines within 10% (of 4) | | 2 | 3 |
| 3-6 h, model / count, by hour of departure | 1.00 | 1.36 | 1.33 |
| car minutes of the surveyed trips (reported times include parking) | 13.7 | 11.3 | 11.1 |
| trips a person | 2.90 | 2.88 | 2.88 |
| car driver km to car cost, elasticity | | -0.10 | -0.10 |
| bus tours to fare, elasticity | | -0.19 | -0.19 |

- The ratios of 1.00 are fitted, so they show nothing. The R² and RMSE of the articulated trucks are the evidence.
- The factor 3 of the sparse zones was chosen on these same counts, and the gain for rigid trucks is within what chance
  gives over 34 sites.
- One direction of link 11850, 1.6 km of the Warrego Highway, took 15.6 minutes at midday and now takes 1.2.
- James Street gets worse for rigid trucks (1.32 to 1.60 times the count); Carrington Road stays at a third of its count.
- All 219 calibration targets are within 2% on the changed run (mean 0.2%), so the residents need no new calibration.

## Rehearsal of the install

In this copy, with `runs/final` in place: `model.py check` passes with the 4 warnings of today, the three HTML reports and the
Word report are made, and 20 of 21 tests pass. The other one, `test_the_reports_describe_the_model_as_it_is`, objects to the
word "earlier" in a sentence of the calibration report that today's model has too. `changes.py` on a fresh copy gives exactly
the settings, code and tables tested here.

Installed in `Models/toowoomba_07` with these steps:

1. check that the model has not changed since 29 December 2026, 08:20;
2. copy `project`, `deploy`, `notebooks`, `reports` and `README.md` to `development/before_truck_changes` (55 MB);
3. `python changes.py D:/OL/AequilibraE/Models/toowoomba_07`, then delete `project/aequilibrae.log` and the empty `project/matrices`;
4. rename `runs/final` to `runs/final_before_trucks` and copy this `runs/final` there;
5. make the three HTML reports, and update the fit table of `README.md` and `development/upgrade_0.7.md`.

## Not covered

- **The Word report in `reports/`** was finished by hand. The changed text goes to `development/model_report/` only.
- **A new calibration of the demand** needs the two truck scales set again: `python check.py scale RUN`.
- **The example in the simpletour repository** has the older model.
