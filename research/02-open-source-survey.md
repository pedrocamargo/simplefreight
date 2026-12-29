# Open-source and source-available models of urban freight and commercial vehicle demand

Checked 2026-12-28. ActivitySim-family and MATSim tools are left to other notes; POLARIS/CRISTAL gets one row only.
**[read]** = the source was opened and says so; **[snippet]** = search result only; **[memory]** = from memory.
Code was read through the GitHub API; nothing was installed or run, so every behaviour below is a reading of code.

## Findings

1. **No maintained, installable, general-purpose urban commercial vehicle demand package was found.** Every candidate
   fails at least one of: covers vans, service vehicles and trucks; installable; usable outside its home region;
   licensed for reuse; still maintained.
2. **The closest design is CMAP's Commercial Services Vehicle Model (CSVM)**, Chicago's agency model. It synthesises
   firms, generates goods and service stops, chooses light/medium/heavy vehicle, builds tours, adds intermediate stops
   and times them. But it has no licence file, is an R 4.1.2 application rather than a package, carries Chicago data
   and estimates, needs 32 GB of RAM at minimum, and was last committed 2023-03-31
   ([repo](https://github.com/CMAP-REPOS/cmap_csvm) [read]).
3. **The closest living code is MASS-GT (TU Delft)**, in Python. It has separable van modules (service/construction
   trips; parcel demand and delivery tours), but its truck tours need a commodity matrix, its inputs are Dutch and
   supplied on request, and it is GPL-2.0 ([repo](https://github.com/mass-gt/tfs-harmony) [read]).
4. **What can be installed is narrow**: parcels only (logiTopp, parcelsim), a statewide commercial transport module
   without a licence (Oregon SWIM CT), or a commodity model (SynthFirm, FRISM's upstream).
5. **Low noise and speed are open ground.** No tool read was seen to combine keyed per-agent random numbers or
   explicit error terms with a tour-based model of all commercial vehicles.

Evidence against finding 1, weighed: logiTopp released 0.2.311 on 2026-11-05 and mobiTopp is active; SWIM CT installs
with `install_github`; TAREEK (new in 2026) builds US truck demand from open data. All three are real and maintained,
but none models urban service and delivery tours for an arbitrary city from a few inputs.

## Ranked table: fit to the brief and to the design principles

M = micro-simulated, T = tour-based, R = reproducible, N = low noise between scenarios, D = works with data common in
Australia (AU), the US and Brazil (BR), F = fast and light on memory. Y yes, P partly, N no, ? not established.
Judged from code; R and F were not run.

| # | Tool | Vehicle or commodity | M | T | R | N | D | F | What is missing |
|---|------|----------------------|---|---|---|---|---|---|-----------------|
| 1 | CMAP CSVM | Vehicle (goods + service; L/M/H) | Y | Y | Y | N | US only | N | Licence, packaging, transferability, Python, upkeep, parcels as such |
| 2 | MASS-GT / HARMONY TFS | Mixed: vans vehicle-based, trucks from commodity | Y | P | P | P | N (NL) | ? | Vehicle-based trucks, service tours, packaging, tests, portable data |
| 3 | Oregon SWIM CT (`swimctr`) | Local trucks vehicle-based; long haul commodity | Y | N | P | N | US only | ? | Tours, vans/service, licence, decoupling from PECAS and FAF |
| 4 | TAREEK truck layer | Vehicle (single unit, combination) | Y | N | Y | N | US only | ? | Tours, vans, parcels, standalone use (feeds MATSim) |
| 5 | logiTopp | Vehicle (parcels only) | Y | Y | ? | ? | N (needs mobiTopp) | ? | Everything except parcels; Java; bound to mobiTopp |
| 6 | FRISM (NREL) | Vehicle tours from commodity shipments + e-commerce | Y | Y | N | N | US only | N | Service vehicles, repeatability, packaging |
| 7 | parcelsim | Vehicle (parcels only) | P | P | P | N | P (AU, US, BR rates) | ? | Trucks, service, time of day not established, depots outside FR/US |
| 8 | TRMG2 CV module | Vehicle (CV, SUT, MUT), trip-based | N | N | Y | Y | US only | ? | Tours, micro-simulation; runs in TransCAD |
| 9 | GTAModel freight (XTMF) | Vehicle (L/M/H), trip-based | N | N | Y | Y | N (Toronto) | ? | Tours; Toronto regressions; C#, GPL-3.0 |
| 10 | CMAP freight model | Commodity; has truck tour steps | Y | Y | ? | N | US only | N | Vehicle-based demand; national supply chain dependency |
| 11 | SynthFirm (LBNL) | Commodity | Y | N | ? | ? | US only | N | No vehicle tours |
| 12 | POLARIS/CRISTAL (see note 11) | Commodity/supply chain with vehicle movements | Y | Y | ? | ? | US only | ? | Licence is requested from Argonne [snippet] |
| 13 | SimMobility Freight | Commodity | Y | Y | ? | ? | N | ? | No freight source found in the public repo; non-commercial licence |

N for TRMG2 and GTAModel is "Y" only because aggregate models have no sampling noise. R = "Y" for CSVM means fixed
seeds in code (one constant, reset before each draw); N is still "no" because draws go by row position, so adding or
removing a firm or zone shifts later draws
([tours code](https://github.com/CMAP-REPOS/cmap_csvm/blob/master/lib/scripts/cv_sim_tours.R) [read]).

## Repository facts

| Tool | Language | Licence | Last commit | Contributors | Stars | Package? |
|------|----------|---------|-------------|--------------|-------|----------|
| [cmap_csvm](https://github.com/CMAP-REPOS/cmap_csvm) | R | none | 2023-03-31 | 2 | 1 | No; batch file, v1.0.0 zip |
| [tfs-harmony](https://github.com/mass-gt/tfs-harmony) | Python | GPL-2.0 | 2026-03-10 | 2 | 0 | No; GUI script, pinned 2020 libraries, no tests |
| [swimctr](https://github.com/tlumip/swimctr) | R | "None" | 2026-02-13 | 3 | 3 | R package, documented |
| [pcvmodr](https://github.com/RSGInc/pcvmodr) (predecessor) | R | "None" | 2021-09-21 | 3 | 1 | R package, dormant |
| [TAREEK](https://github.com/jalal1/TAREEK) | Python | GPL-3.0-or-later | pushed 2026-12-24 | 2 + bot | 5 | Application, has tests |
| [logitopp](https://github.com/kit-ifv/logitopp) | Java | GPL-3.0 | 2026-11-20 | 1 | 3 | Releases, tests |
| [FRISM](https://github.com/NREL/FRISM) | Python | BSD-3-Clause | 2025-03-28 | 2 | 1 | No; conda scripts |
| [parcelsim](https://github.com/rhermosilla-codes/parcelsim) | Python | MIT on PyPI, no file | 2026-05-15 | 1 | 0 | PyPI 0.1.2, one test file |
| [TRMG2](https://github.com/Triangle-Modeling-and-Analytics/TRMG2) | GISDK | MIT | pushed 2026-10-29 | 9 | 14 | No; regional model |
| [XTMF](https://github.com/TravelModellingGroup/XTMF) | C# | GPL-3.0 | pushed 2026-11-16 | not counted | 24 | Framework |
| [cmap_freight_model](https://github.com/CMAP-REPOS/cmap_freight_model) | R | none | 2026-11-13 (dev branch) | 2 | 7 | No |
| [SynthFirm](https://github.com/LBNL-UCB-STI/SynthFirm) | Python | BSD-style (LBNL) | 2025-12-03 | 4 | 1 | No; config scripts |
| [simmobility-prod](https://github.com/smart-fm/simmobility-prod) | C++ | non-commercial (MIT) | pushed 2022-06-29 | not counted | 84 | No |

All [read] (repository metadata, 2026-12-28).

## The closest candidates in detail

### CMAP CSVM

- Pipeline: firm synthesis, firm activity (goods, service, both), scheduled stops (hurdle models over sampled zones),
  vehicle choice, stop duration, tour clustering and TSP sequencing, arrival time, intermediate stops, trip tables
  ([cv_sim.R](https://github.com/CMAP-REPOS/cmap_csvm/blob/master/lib/scripts/cv_sim.R) [read]).
- Inputs: TAZ employment and households, three truck-class skim files by period, County Business Patterns
  establishments, and estimated models shipped as R objects
  ([README](https://github.com/CMAP-REPOS/cmap_csvm) [read]). Eight time periods
  ([variables](https://github.com/CMAP-REPOS/cmap_csvm/blob/master/lib/scripts/_BASE_VARIABLES.R) [read]).
- Depends on `rFreight`, vendored as a zip; its source in the sister repo says GPL-3
  ([DESCRIPTION](https://github.com/CMAP-REPOS/cmap_freight_model/blob/master/rFreight/DESCRIPTION) [read]). It is not
  in CRAN's package index [read].
- CMAP presents the code as publicly available ([modelling page](https://cmap.illinois.gov/data/transportation/modeling/)
  [read]), but public is not licensed: without permission it can inform a design, not be copied.

### MASS-GT

- Modules: firm synthesis, shipments from a commodity matrix, truck tour formation, parcel demand and schedules,
  service vans, assignment and indicators ([README](https://github.com/mass-gt/tfs-harmony) [read]).
- Service vans: trip ends regressed on jobs by sector, residents and depot floor area, then a doubly constrained
  gravity model on generalised cost; deterministic, trips only
  ([module](https://github.com/mass-gt/tfs-harmony/blob/main/src/calculation/service/module_service.py) [read]).
- Seeds come from a file, per step; shipments are seeded by sector/commodity group, parcel tours by depot and cluster.
  Choices are Monte Carlo on cumulative probabilities; an explicit-error-term function exists but the modules checked
  do not call it ([vrt.py](https://github.com/mass-gt/tfs-harmony/blob/main/src/calculation/common/vrt.py) [read]).
- "To obtain the input files" for Zuid-Holland one must contact an author [read].

### Oregon SWIM CT and its ancestors

Local trucks: trips per employee sampled by firm, resampled until totals match; destinations drawn from trip length
targets and attractors; departure hour sampled
([generation](https://github.com/tlumip/swimctr/blob/master/R/local_truck_generation.R),
[destinations](https://github.com/tlumip/swimctr/blob/master/R/sample_local_truck_destinations.R) [read]). Each trip
starts at the firm's zone; no chaining was seen in these functions. `pcvmodr` is the earlier "portable" version, whose
author describes installation as giving the parts but no default model
([README](https://github.com/RSGInc/pcvmodr) [read]). RSG's [rFirm](https://github.com/RSGInc/rFirm) firm
synthesiser has had no commit since 2019 [read].

### TAREEK truck layer

The nearest thing to a data-light method: boundary trucks from US highway monitoring counts (HPMS), internal trucks
from 1996 QRFM rates and gravity friction, with the level scaled to HPMS truck-km
([trucks.py](https://github.com/jalal1/TAREEK/blob/main/models/freight/trucks.py) [read]). This is the team's present
QRFM step with a better anchor. Its authors report that rates alone gave 1.6 times the HPMS trucks on Twin Cities
count links (same file, [read]). Light commercial vehicles are excluded from the layer. Its README still says internal
freight is not generated, so the documentation lags the code [read].

### Parcels

- logiTopp generates parcel orders per person and business and simulates delivery tours inside mobiTopp
  ([README](https://github.com/kit-ifv/logitopp) [read]). mobiTopp itself has no file named for commercial, freight or
  truck modelling [read].
- parcelsim: daily parcels from households (country rates, including AU 35, US 57, BR 8 parcels per household per
  year, sources cited in the file), then continuous approximation or OR-Tools routing
  ([parameters](https://github.com/rhermosilla-codes/parcelsim/blob/main/parcelsim/demand/builtin/country_params.yaml)
  [read]). About a week of commits (May 2026), one author; carrier and depot presets only for France and the US.

### Commodity-linked models

- FRISM turns SynthFirm business-to-business flows and household e-commerce into carrier tours
  ([README](https://github.com/NREL/FRISM/tree/open-source) [read]). Its routing is time-limited OR-Tools and its
  shipment matching samples without a seed, so two runs need not agree
  ([VRP](https://github.com/NREL/FRISM/blob/open-source/src/Simulation/VRP_OR-tools.py),
  [matching](https://github.com/NREL/FRISM/blob/open-source/src/Simulation/Shipment2Fleet.py) [read]).
- CMAP's freight model is a national supply chain model with a regional truck tour stage
  ([README](https://github.com/CMAP-REPOS/cmap_freight_model) [read]).
- SimMobility's public tree holds freight test data but no freight source was found by file name
  ([repo](https://github.com/smart-fm/simmobility-prod),
  [licence](https://github.com/smart-fm/simmobility-prod/blob/master/license.txt) [read]).

## Looked for and not found as open code

- **Freturb / SILOGUES** (LAET, France): widely used delivery-generation tool; no code or licence found
  ([project site](http://tmv.laet.science/modele/index.html) [snippet]).
- **FAME** (University of Illinois Chicago): no public code found
  ([report](https://rosap.ntl.bts.gov/view/dot/28205/dot_28205_DS1.pdf) [snippet]).
- **Rensselaer freight and service trip generation software**: described as a tool built on NCFRP 37 models; no source
  or licence found ([RPI](https://cite.rpi.edu/freight-trip-generation-and-land-use/) [snippet]). The NCHRP 739 rate
  database is offered without support ([report](https://nap.nationalacademies.org/read/24602) [snippet]).
- **Calgary/Alberta tour-based commercial model** (Hunt and Stefan): published, run in Java; no public repository found
  ([thesis record](https://prism.ucalgary.ca/handle/1880/105794) [snippet]).
- **TASHA/XTMF**: freight is trip-based linear regression by industry plus household rates
  ([TMG documentation](https://github.com/TravelModellingGroup/Documentation/blob/master/tmg-documentation/1.6/gtamodel/model_design/freight.md)
  [read]).
- **eqasim**: no freight or commercial module by file name in eqasim-france [read]; LEAD-project couplings of MASS-GT
  date from 2021 to 2023 ([LEADVersion](https://github.com/mass-gt/LEADVersion) [read]).
- **GPS truck tour generators, tour-flow entropy maximisation, establishment synthesisers**: GitHub searches returned
  nothing reusable.

## Search coverage and limits

About 75 GitHub repository searches in English, German, French, Dutch, Spanish, Portuguese, Italian, Japanese and
Chinese (the non-English ones returned essentially nothing), a few code searches, organisation listings, GitLab,
Zenodo and web search. PyPI was probed by likely names only (it has no keyword search API); of those, only parcelsim
was relevant. CRAN was searched by name and through r-universe: nothing relevant. Code hosted by universities or
agencies outside these sites would be missed.

## What to take from this

- Build, do not adopt. Extending CSVM needs CMAP's permission and a rewrite; extending MASS-GT imports GPL-2.0 and a
  commodity core.
- Reuse as design references: CSVM's sequence (establishments, stops, vehicle, tours, timing), MASS-GT's service-van
  regression, SWIM CT's trip length targets, TAREEK's count anchoring as the low-data fallback.
- Check licences before copying any coefficient or code; several repositories have none.

## Sources

- CMAP: https://github.com/CMAP-REPOS/cmap_csvm , https://github.com/CMAP-REPOS/cmap_freight_model ,
  https://cmap.illinois.gov/data/transportation/modeling/
- MASS-GT: https://github.com/mass-gt/tfs-harmony , https://github.com/mass-gt/LEADVersion
- Oregon and RSG: https://github.com/tlumip/swimctr , https://github.com/RSGInc/pcvmodr ,
  https://github.com/RSGInc/rFirm
- https://github.com/jalal1/TAREEK
- KIT: https://github.com/kit-ifv/logitopp , https://github.com/kit-ifv/mobitopp
- https://github.com/rhermosilla-codes/parcelsim , https://pypi.org/project/parcelsim/
- https://github.com/NREL/FRISM , https://github.com/LBNL-UCB-STI/SynthFirm ,
  https://github.com/LBNL-UCB-STI/frism-light
- https://github.com/Triangle-Modeling-and-Analytics/TRMG2 (TransCAD requirement: [memory])
- https://github.com/TravelModellingGroup/XTMF , https://github.com/TravelModellingGroup/Documentation
- https://github.com/smart-fm/simmobility-prod
- POLARIS: https://vms.taps.anl.gov/tools/polaris [snippet; page refused a direct fetch]
- http://tmv.laet.science/modele/index.html , https://cite.rpi.edu/freight-trip-generation-and-land-use/ ,
  https://nap.nationalacademies.org/read/24602 , https://prism.ucalgary.ca/handle/1880/105794 ,
  https://rosap.ntl.bts.gov/view/dot/28205/dot_28205_DS1.pdf
