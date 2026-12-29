# Methods and evidence: vehicle-based urban commercial vehicle demand models

Research notes, 2026-12-28. Marks: **[read]** means the source was opened and says it; **[snippet]** means only a
search result or abstract says it; **[estimate]** is my own arithmetic.

## Findings

1. **The evidence that tour-based beats trip-based is thin.** I found no like-for-like test, backcast or
   before-and-after study showing that a tour-based commercial vehicle model forecasts or responds to policy better than
   a trip-based model or a count-fitted matrix. The count-fit comparisons that favour tour-based are confounded
   (different data, years, or a trip-based strawman). The one study designed as a head-to-head (Seoul, 2017) reports
   comparable accuracy and much wider applicability for the tour-based model, at far higher data cost
   ([snippet][seoul]).
2. **The case for a tour-based model rests on what it can represent**: stop chaining, service work, vans, time of day,
   residents' deliveries, and levers that act on a tour. That is a sound argument, but not a demonstrated accuracy gain.
3. **Nearly every applied model I inspected is pulled to counts or survey targets by factors.** Micro-simulation does
   not remove that step. A new package needs count calibration as a first-class feature.
4. **A public, tour-based micro-simulator already exists**: SANDAG's commercial vehicle model, an ActivitySim
   extension that runs on its own ([read][cvmrun]). GitHub detects no licence for the repository and it has no licence
   file ([read][sandagrepo]), so reuse needs checking. Its specification is rich and needs an establishment survey.
5. **Low noise is achievable and matters.** Common random numbers cut the runs needed by about 99% in a passenger
   activity model ([read][crn]). Commercial vehicle code has not always been careful about this.
6. **The flow-level (no sampling) alternative is real but restricted.** It has been proposed for a Swiss van model
   ([read][swiss]). At 4,000 zones an exact version with base-dependent returns looks dearer than micro-simulation
   **[estimate]**.

## Method families

| Family | Steps | Data needed | Reported cost | Policies it can answer | Evidence |
|---|---|---|---|---|---|
| Trip-based, gravity | Generation, distribution, time-of-day factors, assignment | Borrowed rates, employment, counts | Trivial | Land use, networks | Main Australian practice ([read][atap]) |
| Next-stop tour micro-simulation (Calgary and descendants) | Tour generation, vehicle and purpose, start time, loop of next purpose, location, dwell | Establishment survey with diaries | SANDAG: 40 min on 12 processes ([read][pr443]) | Pricing, truck routes, time of day, by vehicle and industry | Survey and count fit after calibration ([read][alberta]) |
| Stops first, then tours | Stops per firm, vehicle, cluster into tours, sequence by travelling salesman | Establishment and driver surveys, GPS | Not found | Similar, weaker on cost | CMAP 2023 ([read][cmap]) |
| Entropy maximisation of tour flows | Candidate tour set, fit flows to productions, impedance, counts | Observed tour set; counts | 0.6 s static, 250 s time-dependent, 483 zones ([read][td]) | Limited: re-weights known tours | In-sample only |
| GPS activity chains | Resample observed chains | Large GPS sample | Not found | Few behavioural levers | Spatial and temporal replication ([snippet][joubert]) |
| Logistics decisions, vehicle output (MASS-GT, Nuzzolo-Comi) | Shipments, carriers, "add another or end tour", sequencing | Shipment-level diaries | Not found | Consolidation centres, zero-emission zones | Truck counts ([read][massgt]) |
| Routing optimisation | Generate customers, solve vehicle routing per carrier | Rates, geodata | Not found | Depots, fleet rules | Aggregate plausibility only ([read][berlin]) |
| Machine-learned generators | Trees or neural nets for timing, tour type, stops | Large tour records | Not found | Weak | Descriptive ([read][nadi]) |

## Does tour-based beat trip-based or a count-fitted matrix?

| Study | Result | Why it does not settle the question |
|---|---|---|
| Atlanta, Georgia DOT report ([read][gdot]) | Truck %RMSE 27.8 (118 links), against 49 for the agency's trip-based truck model | Trip model calibrated to 2005 counts, tour model to 2010; GPS data; area-type factors added. Arterials 106%, collectors 215% |
| Birmingham, same programme ([read][bham]) | %RMSE 31.8 against 100 (54 stations) | The trip-based "model" was a factor on vehicle trips, not a freight model. The report gives arterials 229% ([read][gdot]) |
| Atlanta 2040 forecast ([read][gdot]) | Tour model: 21% less truck volume, 18% less truck VMT | Authors cannot separate structure from calibration year; no truth to test against |
| Seoul 2017 ([snippet][seoul]) | Accuracy comparable | Full text not read |
| Denver, tour entropy ([read][td]) | Origin-destination MAPE: gravity 112.6%, static tour entropy 44.3%; 1-43% when counts are added, by weight on counts | "Counts" were observed tours assigned to the network, and the candidate tours were observed: replication, not prediction |
| Denver, Wang thesis ([read][wang]) | Tour flow MAPE 6.7% | In-sample; rises to 72% when the total tour time input is wrong |
| Count calibration, synthetic, passenger, Nov 2026 ([read][cal]) | Adjusting matrix cells fitted counts best in 65 of 66 cases and recovered demand worst in 45 | Not freight; synthetic truth |

A 2020 study says trip-based conversion underperforms where many tours have several stops ([snippet][repro]). Note the
pattern in the headline %RMSE values: they are dominated by freeways, and lower-volume roads remain very poor.

### Calibration to counts in practice

- Calgary/Edmonton: matched five survey target sets within 5%, then screenline K-factors, applied to the fleet-allocator
  trips, closed the gap to counts ([read][alberta]).
- SANDAG found its survey had likely overstated commercial travel, re-weighted, recalibrated, then found volumes below
  counts and adjusted again ([read][rn]). The survey had 2,697 establishments and 1,751 vehicle diaries
  ([read][sdsurvey]).
- SimMobility Freight: cloning and removing simulated tours plus parameter updates cut screenline mean absolute error
  from 55% to 23% of the mean count (56 screenlines, Singapore) ([read][screen]). This is a usable calibration idea.
- MASS-GT, without matrix estimation: no summary statistic; a low emission zone cordon shows 10,177 simulated, 10,803
  camera and 18,292 loop-detector trucks a day ([read][massgt]). Counts themselves can be badly wrong.

### Transferability and sample size

- Calgary's framework was moved to Toronto-Hamilton with some new sub-models; fit is described as favourable, numbers
  not obtained ([snippet][ferguson]).
- Chicago (CMAP) updated the transferred Detroit-area model using 207 local employer surveys (about 2% response); VMT
  within 11% by class and 6.9% high overall; stops per tour 2.44 against 2.23 in GPS; trip length 87% of GPS
  ([read][cmap]). The GPS comparison is not clearly independent of calibration.
- Phoenix (MAG): surveys large enough for trip generation were too small for distribution ([snippet][mag]).
- Denver: 4,903 businesses sampled, only 502 diary vehicles made a trip ([read][wang]).

## Choice modelling details that matter for design

- **Next stop, Calgary** ([read][alberta]): purpose (goods, service, other, return) is a logit using stops so far,
  elapsed time and distance to base; location is a logit over all 1,447 zones; start time and dwell are sampled from
  fitted curves. Segments: five industries, three vehicle classes. A separate "fleet allocator" model covers about a
  third of movements (waste, post, police, taxis and similar).
- **Next stop, SANDAG** ([read][cvmdoc], [read][cvmconf]): seven purposes including base, home and terminate; location
  type first, then zone; size term is the log of a weighted sum of employment, households and predicted attractions;
  utility uses generalised time current-stop-terminal, its interaction with elapsed time, and distance by vehicle class.
- **Open tours**: about a third of vehicle-days did not end where they started, so SANDAG chooses start and end
  locations separately ([read][cvmdoc]). A strict return-to-depot tour would be wrong for many vans.
- **Establishments, not zonal employment**: small firms make more trips per employee, so SANDAG synthesises
  establishments ([read][cvmdoc]).
- **Residents' deliveries**: SANDAG reads the resident model's synthetic households and tours to create package, food
  and service attractions ([read][cvmdoc]). This is the natural link to a person model.
- **Size terms, Swiss vans** ([read][swiss]): log(population + g x employment), g about 6.9 for goods and 1.2 for
  service, preliminary and weakly significant.
- **End tour, MASS-GT**: binary logit on time, capacity, proximity and stop count, rho-square 0.44 (first shipment) and
  0.29 (later) ([read][massgt]).
- **Vehicle type** is hard to predict: a Toronto logit scored about 42% on validation data ([snippet][vtype]). SANDAG
  chooses vehicle, purpose and customer type jointly (21 alternatives) ([read][cvmest]).

| Statistic | Value | Source |
|---|---|---|
| Stops per tour, San Diego survey (firms) | 4.0; 28% single-stop; dwell 37.9 min | [read][sdsurvey] |
| Stops per tour, app-based drivers, same survey | 10.4; 2% single-stop | [read][sdsurvey] |
| Stops per tour, Chicago GPS | 2.2; 41% single-stop; dwell 56 min | [read][cmap] |
| Denver | 3.6 zones per tour; 47% freight, 13% service, 24% return trips | [read][td] |
| Alberta | Half of commercial trips in light vehicles; two-thirds for service | [read][alberta] |
| San Diego model output by time | Midday 64%, AM 17%, PM 12% | [read][pr443] |
| Empty cargo trips, Texas cities | About 10-33%, one outlier near 0; definitions differ | [snippet][tx1], [snippet][tx2], [snippet][tx3] |

## Simulation noise, choice sets, run time

- Calgary/Edmonton generated every tour ten times and divided by ten. Two runs differing only in seed then matched on
  most links, largest difference under 20 vehicles ([read][alberta]). The run was overnight: about 1.3 million tours.
- SANDAG's earlier code drew from a global random stream and was not reproducible; multiprocessing (merged 1 Sep 2026)
  moved it to reproducible draws. Against the old code, totals differed by 0.1-0.3% but 86.5% of routes had a different
  trip count ([read][pr443]). Stable totals can hide complete re-draws.
- Same source: about 170,000 routes and 1.15 million trips took 2 h 38 min on one process, 40 min on 12 and 38 min on
  20-30 (64-process, 512 GB machine) ([read][pr443]). This is slow for what it does; there is room for a fast kernel.
- Common random numbers: 2,042 runs needed became 23 for one indicator; for a small subgroup 698,551 became 11,487,
  still impractical ([read][crn]). Keyed draws reduce noise, they do not remove it for small effects.
- In a MATSim study, parcel vehicles' travel times changed in every seed ([read][hann]). General microsimulation
  practice is about 7-30 runs ([snippet][runs]). I found no run-count rule for commercial vehicle models.
- Choice sets: all 1,447 zones in Calgary ([read][alberta]); 80 sampled of 3,186 for Swiss estimation ([read][swiss]);
  SANDAG samples zones and then micro-zones, with no sample size set in the model's own config ([read][cvmconf]).

## Flow-level tours: the alternative to beat

- The Swiss proposal keeps vehicles by (base, current zone, stops made), with end-tour and next-zone probabilities that
  may depend on those but not on the path, caps the stops, and iterates matrices. Output is deterministic
  ([read][swiss]). No finished application found.
- Absorbing Markov chains for linked trips date to the 1970s ([snippet][sasaki]), and Kitamura's 1983 work later
  rejected their history-independence assumption ([snippet][nishii]). Tour entropy methods are also flow-level and
  noise-free.
- Cost: with base-dependent probabilities each stop step is about bases x zones squared, 6.4e10 at 4,000 zones per
  segment and period; 200,000 simulated tours x 5 stops x 4,000 alternatives is 4e9 **[estimate]**. Flows win only if
  bases are aggregated or return behaviour ignores the base. Elapsed time, capacity and visit history cannot be carried
  cheaply. It remains a good expected-value check on a micro-simulator.

## Reviews and the gaps they name

- Australian guidance (T9, August 2021): no tour-based heavy vehicle model in use; Hobart borrows parameters for lack of
  local data; targets are screenline r-squared above 0.85 and GEH below 5 on 85% of major-road counts ([read][atap]).
- MASS-GT (2025): empirical implementation still leaves many open questions before validated tools exist
  ([read][massgt]).
- Validation is mostly nominal comparison with counts ([snippet][process]).
- A 2026 agent-based review: freight models are disconnected from passenger simulation, and counts classify vehicles too
  coarsely ([snippet][mahmud]).
- Light commercial service vehicles are largely neglected ([snippet][sydney]).

## What this means for design [judgement]

Claim policy representation, reproducibility, speed and data frugality, not proven accuracy. Ship a validation report by
vehicle class and road type, keep a trip-gravity baseline to compare against, make tour ends open, allow borrowed
parameters, and build count calibration in from the start.

## Not established

Validation numbers in Hunt and Stefan 2007, Ferguson 2012 and Kim 2017 (paywalled); any backcast or ex-post test; any
direct tour-model against count-estimated matrix comparison for trucks; run times for MASS-GT, CMAP and Nuzzolo-Comi;
transformer-type tour generators. POLARIS/CRISTAL tour formation was only searched once, with nothing found.

## Sources

[seoul]: https://pure.uos.ac.kr/en/publications/empirical-comparison-of-tour-and-trip-based-truck-travel-demand-m/
[cvmrun]: https://github.com/SANDAG/ABM/blob/main/src/asim-cvm/CVM.md
[sandagrepo]: https://github.com/SANDAG/ABM
[cvmdoc]: https://github.com/SANDAG/ABM/blob/main/docs/design/demand/cvm.md
[cvmconf]: https://github.com/SANDAG/ABM/tree/main/src/asim-cvm/configs
[pr443]: https://github.com/SANDAG/ABM/pull/443
[rn]: https://github.com/SANDAG/ABM/blob/main/docs/release-notes.md
[cvmest]: https://sandag.github.io/ABM/pdf_reports/202412_CVM_EstimationCalibration.pdf
[sdsurvey]: https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/commercial-vehicle-survey-report-2022.pdf
[crn]: https://publications.tno.nl/publication/34640790/QBQ2S9/zhou-2023-on.pdf
[swiss]: https://www.strc.ch/2022/Ancel_EtAl.pdf
[atap]: https://www.atap.gov.au/sites/default/files/documents/t9-urban-freight-modelling.pdf
[alberta]: http://conf.tac-atc.ca/english/resourcecentre/readingroom/conference/conf2004/docs/s15/hunt.pdf
[cmap]: https://cmap.illinois.gov/wp-content/uploads/CMAP_CSVM_Final-Report.pdf
[td]: https://publications.lib.chalmers.se/records/fulltext/217196/local_217196.pdf
[wang]: https://dspace.rpi.edu/server/api/core/bitstreams/ef122dc2-00e7-4688-893a-3b3c47ae2914/content
[joubert]: https://repository.up.ac.za/handle/2263/16537
[massgt]: https://repository.tudelft.nl/file/File_a8d7a8c7-6b65-4f42-b501-3541833d7325
[berlin]: https://www.frontiersin.org/journals/future-transportation/articles/10.3389/ffutr.2026.1917572/full
[nadi]: https://arxiv.org/pdf/2311.15287
[gdot]: https://rosap.ntl.bts.gov/view/dot/31153/dot_31153_DS1.pdf
[bham]: https://www.scirp.org/journal/paperinformation?paperid=71356
[cal]: https://arxiv.org/pdf/2611.09678
[repro]: https://www.sciencedirect.com/science/article/abs/pii/S1569190X20301465
[screen]: https://arxiv.org/pdf/2108.05995
[ferguson]: https://www.sciencedirect.com/science/article/abs/pii/S0966692312001251
[mag]: https://azmag.gov/Portals/0/Documents/TRANS_2015-02-17_MAG-Truck-Travel-Model-Update.pdf
[vtype]: https://journals.sagepub.com/doi/10.1177/03611981211044462
[tx1]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/corpus-christi-2010-commercial.pdf
[tx2]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/el-paso-2010-commercial.pdf
[tx3]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/austin-2017-commercial-vehicle.pdf
[hann]: https://repo.uni-hannover.de/server/api/core/bitstreams/1b7ce9e1-bbbc-41a1-824f-6ea972f0a26b/content
[runs]: https://ops.fhwa.dot.gov/publications/fhwahop13015/sec9.htm
[sasaki]: https://repository.kulib.kyoto-u.ac.jp/dspace/bitstream/2433/281300/1/mfeku_47_3_186.pdf
[nishii]: https://its.ucdavis.edu/files/general/pdf/2013-02-15_Nishii.pdf
[process]: https://www.nntw.org/resources/process-validation-of-urban-freight-and-logistics-models/
[mahmud]: https://journals.sagepub.com/doi/10.1177/03611981261451187
[sydney]: https://www.sciencedirect.com/science/article/abs/pii/S0965856416303081
