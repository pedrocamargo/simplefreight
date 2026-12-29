# Commercial vehicle models built on or beside ActivitySim

Research date: 2026-12-28. Claims are marked [read] (source opened), [snippet] (search result only), [inference]
(my reading of the code or numbers, not tested) or [memory]. Nothing was installed or run.

## Findings

1. **A real, maintained, tour-based, micro-simulated CV model on ActivitySim exists: SANDAG's CVM** (San Diego),
   in `src/asim-cvm` of SANDAG/ABM [read][repo]. It is the best reference design found. It is not a library.
2. **It cannot safely be reused as published.** SANDAG/ABM has no licence file and GitHub reports none [read][meta].
   Some CVM files say to see `LICENSE.txt`, which is not in the repository [read][code]. The BSD-3 fork
   `SANDAG/activitysim-cvm` is a framework fork and holds no CVM code [read][fork].
3. **It is tied to San Diego and to the resident ABM**: it reads resident households, persons and tours, a two-level
   zone system, 12 US industry groups, hard-coded dollar/mile costs and a San Diego establishment file [read][code].
4. **The ActivitySim consortium has not adopted it and has not decided to.** The freight issue has been open and
   unassigned since 2023-09 [read][i709]; on 2026-08-04 the question of taking on ancillary models (CV included)
   ended with no decision, deferred to roadmap and Phase 12 planning [read][n126].
5. **A second code base sits beside ActivitySim: SEMCOG's (Detroit) R model by RSG**, published June 2026 in the
   SEMCOG ActivitySim repository [read][semcog]. Its header reserves all rights and there is no licence [read][semrun].
6. Against the owner's principles the SANDAG CVM does well on structure, partly on reproducibility and noise, and
   badly on data portability and footprint.

The strongest case for *not* building: SANDAG's model is active (commit on 2026-12-18), documented, about 6,000
lines, runs in about 40 minutes, and ActivitySim 1.6.0 now has explicit error terms [read][commits][pr443][asim16].
If SANDAG licensed it openly, extending it would be a serious option. As it stands, I would borrow the design and
not the code.

## Repositories

| Repository | What | Who | Licence | First to last commit | Docs | Tests |
|---|---|---|---|---|---|---|
| [SANDAG/ABM `src/asim-cvm`][repo] | CVM, Python on ActivitySim | SANDAG; Cambridge Systematics/WSP | none | 2023-05-10 to 2026-12-18 | good | none found |
| [SANDAG/activitysim-cvm][fork] | ActivitySim fork used by ABM 15.0.0 | CamSys fork | BSD-3 | last push 2024-05 | ActivitySim's | ActivitySim's |
| [SEMCOG/SEMCOG_ActSim `CVM`][semcog] | CV tour and long-distance truck, R | RSG | none, all rights reserved | 2026-06-11 to 06-15 (published) | stub README | none seen |
| [CMAP-REPOS/cmap_csvm][csvm] | Commercial services vehicles, R | Malatest and RSG | none | last push 2023-03 | report | none seen |
| [CMAP-REPOS/cmap_freight_model][cmapf] | Commodity supply chain plus truck tours, R | CMAP, RSG | none | last push 2026-11-30 | README | none seen |
| [RSGInc/pcvmodr][pcv] | "Portable" CV model from Oregon SWIM, R | RSG | none | last push 2021-09 | README | none seen |

All rows [read] from repository metadata and file trees. SANDAG CVM history: 179 commits under 14 author names;
since 2025-12-28 only three names (Yue Shuai, JiaXu1024, anneku) [read][commits]. The model was re-estimated by
Cambridge Systematics with WSP [read][n71]. It is about 4,000 lines of Python and 1,900 lines of YAML/CSV, plus the
start-time table and a separate establishment synthesiser of about 700 lines [read][code][synth].

## Model structure (SANDAG CVM)

Step order from `settings.yaml`, details from the extensions and specs [read][code][design].

| Step | Method |
|---|---|
| Establishment synthesis (separate script) | Mixed-integer knapsack (OR-tools, SCIP) per large zone and sector |
| Household attraction | Binary logits for food, package and service visits, from resident households and tours |
| Establishment attraction | Binary logit on employees, then `sqrt(employees) x beta x industry factor` |
| Accessibility | ActivitySim aggregate accessibility to households and establishments |
| Route generation | Binary logit (any route?), then `sqrt(emp) x beta x factor x accessibility`, rounded, capped |
| TNC (app delivery) routes | Rate per job, by large zone |
| Purpose, customer, vehicle | One MNL, 21 alternatives; LCV, single-unit, multi-unit; then mapped to car/LHDT/MHDT/HHDT |
| Start time | Empirical half-hour distribution by purpose, vehicle and industry |
| Origin and termination | Location type MNL, then zone choice; routes may end away from where they start |
| Stop loop | Next purpose MNL (7, including terminate), location type MNL, zone choice, dwell (Beta draw) |
| Outputs | Routes, trips, establishments, attractors, OMX matrices by time of day |

Worth borrowing:

- The stop's zone utility uses both the leg to the stop and the leg from it to the pre-chosen end point, with
  elapsed-time interactions [read][code].
- Open-ended routes: the survey showed about a third of vehicle-days not returning to their start [read][design].
  About 80% of routes start at the base and 55% end there [read][estrep].

Weak points seen in the code:

- Route count is multiplied by a sum of two logsums [read][code]. Its level depends on region size and units, so
  borrowed factors may behave badly in another city [inference].
- The zone choice is one draw from the traffic-zone probabilities (`SAMPLE_SIZE` defaults to 1); the small zone
  inside it is then picked in proportion to a single eligibility variable, such as households [read][code].

## Inputs and ties to the agency

Inputs [read][design][code]: resident `final_households`, `final_persons`, `final_tours`; a small-zone (MGRA) land
use table with sector employment, households and large-zone id; synthetic establishments; truck time, distance and
toll skims for three classes and five periods.

Hard-coded or regional [read][code][master]:

- business types as a Python enum (12 sectors including military, plus 3 TNC types), repeated in specs;
- operating costs of 0.192, 0.733 and 1.170 dollars per mile written inside utility expressions;
- "noon" is time period 18; 13 port zone numbers and values of time in SANDAG's master settings;
- the CVM configs contain `{cvm-...}` placeholders that SANDAG's Emme settings manager fills, so the documented
  stand-alone run needs those filled by hand [inference];
- establishment synthesis needs a San Diego spreadsheet of size-by-industry shares for 245 large zones [read][estrep].

**Use as a library:** no. There is no package; `run_cvm.py` adds a folder to `sys.path` and carries a TODO asking
whether it should be installable. It subclasses ActivitySim's state, patches its file reader and imports internal
functions from the resident models [read][code]. A stand-alone run is documented (`uv add activitysim`) [read][code].

**For a city of 200,000 to 2 million outside the US** [inference]: replace the resident-model link or emit
ActivitySim-shaped tables; build an establishment synthesiser from local business counts; remap sectors in code and
specs; convert currency and units; re-derive parameters. With no CV survey, borrowing San Diego coefficients and
calibrating to counts is the only route. CMAP shows the realistic version: it transferred SEMCOG's estimated models
and recalibrated with new local surveys and commercial GPS data [read][csvmrep].

## Data, validation and run time

| Survey | Used by | Sample |
|---|---|---|
| SANDAG 2022 CV survey [report][cvs] | SANDAG CVM | 2,697 establishments; diaries for 1,751 vehicles at 467; 411 TNC drivers |
| SEMCOG 2017 CV survey [via CMAP][csvmrep] | SEMCOG, then CMAP | 2,848 establishments; 1,769 trucks, 10,456 stops; 500 GPS vehicles |
| CMAP 2021-22 survey [report][csvmrep] | CMAP CSVM | 207 employer and 35 driver surveys; plus INRIX GPS (101,000 trips used) |

All [read].

- SANDAG's calibration tables compare model with its own expanded survey (start-time shares within about 1 point;
  stop location-type shares within 1 point) [read][estrep]. The report notes a route-generation mismatch in two sectors.
- The survey was later judged to have probably overstated CV travel; weights were redone, the CVM recalibrated, and
  further adjustments made to bring volumes back up to counts (v15.1.0, 2024-09) [read][relnotes].
- **Count validation by truck class: not found.** The ABM3 calibration and validation report (2024-03) has no truck
  text [read][calval]; the 2025 plan appendix reports overall highway validation [read][appm].
- Run time: resident model about 4 h and CVM about 3 h single-process; full run 37-40 h needing 1 TB RAM; about
  5,000 zones, 24,000 small zones, 48 periods (2026-02) [read][n71].
- After multiprocessing (merged 2026-09-01), on a 512 GB, 64-processor machine: 2 h 38 min with 1 process, 40 min
  with 12, 38 min with 20 or 30 [read][pr443]. A test comparison counted about 171,000 routes and 1.17 million
  trips. **CVM memory use alone: not published.** CMAP's R model asks for 32 GB, recommends 64 GB [read][csvm].

## Against the design principles

| Principle | SANDAG CVM | SEMCOG R model |
|---|---|---|
| Micro-simulated, tour-based | yes | yes |
| Same seed, any thread count | yes since 2026-08, apart from synthesis risk | doubtful with chunked re-seeding |
| Low noise base vs scenario | partial | poor: positional draws |
| Common AU/US/BR data | no: US sectors, resident ABM, survey-based | no |
| Fast, light | 40 min on a large server; memory unknown | not found |

**How draws are made (SANDAG)** [read][random][code]:

- ActivitySim keeps one stream per table row: seed = base seed + hash(table) + hash(step) + row id, with an offset
  counting draws already used. Results do not depend on the number of processes.
- Route id is built from establishment id, business type and route number, so a route keeps its stream between runs
  as long as establishment ids are unchanged. A change to one route's path does not disturb other routes.
- Until August 2026 the stop loop used global draws that were not reproducible. Comparing old with new, total trips
  moved 0.19% but 86.6% of common routes had a different trip count [read][pr443]. It shows how far route-level
  noise can hide behind stable totals.

**What still breaks between base and scenario:**

- The synthesiser numbers establishments 1..N and SANDAG's run script calls it at the first iteration unless told
  to skip [read][synth][master]. A land-use change renumbers establishments and reshuffles their streams
  [inference]. TNC ids start after the largest establishment id, so they shift too [read][code].
- The synthesiser seeds Python's `random` but stops the solver on a 150 s wall-clock limit or 4.9% gap, so two
  machines could differ [inference] [read][synth].
- Choices are inverse-CDF draws (ABM 15.5.1 runs ActivitySim 1.5.1; explicit error terms arrived in 1.6.0 and the
  CVM settings do not switch them on) [read][relnotes][asim16][code]. A small skim change can move a given uniform
  to an unrelated zone [inference].
- Route numbers respond to accessibility through rounding, so routes appear or vanish with skim changes [read][code].

**SEMCOG** [read][semr]: `set.seed(5)` then `runif` over whole tables, so adding a firm shifts later draws
[inference]; the run is split across a set number of cores with re-seeding inside each chunk [inference, the
splitting helper was not read].

## Other US and Canadian agencies

| Agency | What was found |
|---|---|
| SEMCOG | Tour-based R model, above; its forecast page says the official model is still trip-based [snippet][sempage] |
| CMAP | Two R models, above; the commercial services one was transferred from SEMCOG [read][csvmrep] |
| MWCOG | Gen3 guide has separate truck and CV model sections [snippet][mwcog]; method not verified (site blocked fetch) |
| Oregon Metro | New freight model with firm synthesis and tours, transferred from Baltimore work [snippet][metro] |
| Oregon DOT | Planned move from CT-RAMP to ActivitySim; no ActivitySim CV code found [snippet][odot] |
| MTC | `tm2py` commercial component is truck trip generation and distribution, Apache-2.0 [read][tm2py] |
| PSRC | SoundCast truck model uses friction factors (trip-based); PSRC told ActivitySim a CV model was too costly [read][psrc][i709] |
| TransLink | Its Python orchestrator links ActivitySim to a CV model [read][n159]; no public CV code found |
| ARC | Not found |

The 2023 comments on issue 709 also point to the Hunt-style tour model of Calgary, later used in Ohio [read][i709].
SANDAG's external heavy truck model is separate, Emme-based and FAF commodity-driven, so out of scope here
[read][estrep][appm].

## Consortium outlook

Phase 12A (2026-12) funds general support and the 1.x backlog; technical prototyping comes in 12B, amid debate on a
2.x rewrite [read][n167][n159]. No Phase 12 CV issue was found by searching the ActivitySim repositories; 12B scope
is not yet public. Anything built on 1.x internals carries that rewrite risk [inference].

## Not established

CVM memory use; CVM behaviour under 1.6.0; SANDAG's intent about licensing; independent count validation; MWCOG,
Oregon and ARC methods; SEMCOG run time; whether any agency other than SANDAG runs the SANDAG CVM.

## Sources

[repo]: https://github.com/SANDAG/ABM/tree/main/src/asim-cvm
[meta]: https://api.github.com/repos/SANDAG/ABM
[code]: https://github.com/SANDAG/ABM/tree/main/src/asim-cvm/extensions
[commits]: https://github.com/SANDAG/ABM/commits/main/src/asim-cvm
[design]: https://github.com/SANDAG/ABM/blob/main/docs/design/demand/cvm.md
[fork]: https://github.com/SANDAG/activitysim-cvm
[synth]: https://github.com/SANDAG/ABM/blob/main/src/main/python/MGRAEmpByEstSize2.py
[master]: https://github.com/SANDAG/ABM/blob/main/src/main/emme/toolbox/master_run.py
[relnotes]: https://github.com/SANDAG/ABM/blob/main/docs/release-notes.md
[pr443]: https://github.com/SANDAG/ABM/pull/443
[estrep]: https://sandag.github.io/ABM/pdf_reports/202412_CVM_EstimationCalibration.pdf
[cvs]: https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/commercial-vehicle-survey-report-2022.pdf
[calval]: https://github.com/SANDAG/ABM/wiki/files/202403_ABM3_Calibration_And_Validation_Report.pdf
[appm]: https://www.sandag.org/-/media/SANDAG/Documents/PDF/planning/2025-regional-plan/chapters-and-appendices/2025-regional-plan-appendix-m.pdf
[random]: https://github.com/ActivitySim/activitysim/blob/main/activitysim/core/random.py
[asim16]: https://github.com/ActivitySim/activitysim/releases/tag/v1.6.0
[i709]: https://github.com/ActivitySim/activitysim/issues/709
[n71]: https://github.com/ActivitySim/meeting-notes/issues/71
[n126]: https://github.com/ActivitySim/meeting-notes/issues/126
[n159]: https://github.com/ActivitySim/meeting-notes/issues/159
[n167]: https://github.com/ActivitySim/meeting-notes/issues/167
[semcog]: https://github.com/SEMCOG/SEMCOG_ActSim/tree/main/CVM
[semrun]: https://github.com/SEMCOG/SEMCOG_ActSim/blob/main/CVM/run_semcog_cvtm.R
[semr]: https://github.com/SEMCOG/SEMCOG_ActSim/tree/main/CVM/scripts
[sempage]: https://semcog.org/regional-planning-and-projects/transportation-mobility/travel-forecast/
[csvm]: https://github.com/CMAP-REPOS/cmap_csvm
[csvmrep]: https://cmap.illinois.gov/wp-content/uploads/CMAP_CSVM_Final-Report.pdf
[cmapf]: https://github.com/CMAP-REPOS/cmap_freight_model
[pcv]: https://github.com/RSGInc/pcvmodr
[mwcog]: https://www.mwcog.org/assets/1/6/Gen3_Model_V1.1.0_Model_User_Guide_TPB_final.pdf
[metro]: https://www.oregonmetro.gov/sites/default/files/2025-11/2025-regional-frieght-strategy.pdf
[odot]: https://www.oregon.gov/odot/Planning/Documents/TM4_Model_Document_Review.pdf
[tm2py]: https://github.com/BayAreaMetro/tm2py/blob/main/tm2py/components/demand/commercial.py
[psrc]: https://github.com/psrc/soundcast/blob/master/scripts/trucks/truck_model.py
