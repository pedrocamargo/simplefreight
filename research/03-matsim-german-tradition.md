# MATSim commercial traffic and the German modelling tradition

Research notes, 2026-12-28. **[read]** means I opened the source and it says so, **[snippet]** means only a search
result or abstract says so, **[memory]** is not checked. "My estimate" and "my inference" are mine.

## Findings

1. **A Python package for tour-based commercial trip matrices already exists.** `wiver` implements the Berlin WIVER
   method: skims and zone potentials in, trip matrices by sector, vehicle type and time slice out, Cython with OpenMP,
   version 1.14.0 of 2025-10-23 ([read][wiver-gh], [read][wiver-pypi]). It is aggregate (not micro-simulated), GPL-3.0,
   has one listed maintainer, 0 stars, and I found no rates or parameters shipped with it ([read][wiver-gh]).
2. **MATSim's small-scale commercial generator is real, active and open, but it is not a matrix model and it is slow.**
   It builds one vehicle routing problem (VRP) per zone, purpose and (for goods) vehicle class, and solves each with
   jsprit ([read][gen-java]). One Berlin-Brandenburg build at 25 % took about 5 days, 95 h of it in the loop that
   repairs unserved jobs ([read][issue217]).
3. **Its behaviour is German and old**: generation and vehicle-class rates from IVV 2005, tour start, duration and stop
   duration distributions from KiD 2002, all hard-coded in Java ([read][rates-java], [read][kid-java]).
4. **Validation is very weak.** The December 2026 journal paper compares only total vehicle-km with a forecast made in
   2009, and calls the model not fully calibrated ([read][frontiers]). A count check inside TU Berlin's own Berlin
   scenario found goods vehicles in mode `truck` at 1.35 times the truck counts ([read][issue217]).
5. **TU Berlin's current Berlin pipeline does not use the newest generator output.** It reuses the commercial traffic
   generated for v7.0 until the newer contrib's behaviour is understood ([read][mk-berlin]).
6. **The method can be borrowed, the code should not be.** MATSim is GPL-2.0-or-later ([read][matsim-lic]) and Wiver is
   GPL-3.0-or-later ([read][wiver-pypi]).

## What MATSim ships

| Piece | What it does | Demand model? |
|---|---|---|
| `freight` contrib | Carriers, vehicles, services, shipments, jsprit coupling, logistics providers ([read][libs]) | No |
| `commercialDemandGenerationBasic` | Spreads user-given CSV demand over carriers ([read][readme]) | No |
| `smallScaleCommercialTrafficGeneration` | Person and goods commercial traffic from zone data ([read][readme]) | Yes |
| Long-distance freight tool (application contrib) | Cuts trips out of a German-wide freight file ([read][mk-berlin-old]) | Out of scope |

jsprit is Apache-2.0, last pushed 2026-11-19, last release 1.9.0-beta.12 of 2024-11-19 ([read][jsprit]).

**Maintenance and use.** Ricardo Ewert (TU Berlin) wrote 73 of the contrib's last 100 commits, the latest on 2026-12-18
([read][commits]). Calls to the generator are in the Berlin, Lausitz, Leipzig, Dresden and Hannover scenario
repositories, the last two commented out ([read][mk-berlin], [read][mk-lausitz], [read][mk-leipzig],
[read][mk-dresden], [read][mk-hannover]). The Ruhr scenario uses it next to a commodity-derived long-haul part
([read][mum25]). A GitHub code search on a parameter name found only TU Berlin / MATSim repositories. I found no use
outside Germany.

## The small-scale generator, from the code

**Steps** ([read][gen-java], [read][gen-vol], [read][gen-tdm], [read][readme])

1. Split regional totals to zones by floor area of OSM buildings by use.
2. Origin and destination potentials per zone = attribute x generation rate, times a vehicle-class share for goods.
3. Gravity model with `exp(-factor x cost)` on routed network costs, constrained at destinations only; integer rounding
   with carried remainders and shuffled order.
4. One carrier per zone x purpose (x vehicle class for goods); each matrix entry becomes jobs (person trips divided by
   an occupancy of 1.2 to 1.7); job building and duration are drawn; vehicles get KiD start times and tour durations.
5. jsprit per carrier, then a repair loop (more time, more vehicles, redrawn durations) for unserved jobs.
6. Write MATSim plans.

**Purposes** (goods 1-6, persons 1-5), by producing side: 1 production to production, 2 production to consumers and
trade, 3 trade and services, 4 transport and communications, 5 construction, 6 households (goods only)
([read][heureka]).
**Goods classes**: two van classes, two "8 t" classes, one "18 t" class ([read][vehsel]). Long-haul is excluded
([read][readme]).

**Inputs**: a zone layer; per region inhabitants, total employees and employees in six sectors (primary, construction,
other secondary, retail, transport/parcels, other tertiary); region, land use and building layers; a network and vehicle
types with costs ([read][readme], [read][areadata]).

**Outputs**: carrier files with tours, a MATSim population, per-zone potentials and daily OD matrices by class and
purpose ([read][gen-java], [read][gen-tdm]). Those matrices are **depot-to-job relations, not vehicle trips**: the
linking and return legs exist only after the VRP (my inference from the code).

| Parameter | Source | Outside Germany |
|---|---|---|
| Origin and destination rates by sector and purpose | IVV 2005 ([read][rates-java]) | Re-estimate or scale |
| Vehicle-class shares ("commitment rates") | IVV 2005 ([read][rates-java]) | Re-estimate; fleets differ |
| Tour start x duration; stop duration by sector and class | KiD 2002 ([read][kid-java]) | Re-estimate |
| Gravity factor | User, no default ([read][gen-java]) | Calibrate |
| Vehicle types, occupancy | Hard-coded defaults, replaceable ([read][vehsel]) | Configure |
| Travel buffer 1.2, 100 services per carrier, jsprit iterations | Tuning ([read][gen-java], [read][jsopt]) | Check |

No Berlin Senate rates appear in the code; all rates are attributed to IVV ([read][rates-java]).

**The gravity factor is unsettled.** The Berlin scenario uses 0.005 ([read][mk-berlin]); the journal paper uses 0.2 for
Berlin, not calibrated there ([read][frontiers]); Dresden and Hannover templates carry 0.2 and 0.1
([read][mk-dresden], [read][mk-hannover]). Going from 0.005 to 0.2/0.1 makes trips a third to half as long and halves
vehicle-km at 25 % ([read][pr214]).

## Against the owner's design principles

| Principle | Verdict | Evidence |
|---|---|---|
| Micro-simulated | Yes | Individual vehicles, jobs and timed tours ([read][gen-java]) |
| Tour-based | Yes, but optimised not observed | Stop order is jsprit's cost minimum ([read][jsopt]) |
| Reproducible | Partly | Seeded; a test compares event files to a reference ([read][it-test]) |
| Low scenario noise | No | Shared sequential random streams (below) |
| Data in AU, US, BR | Inputs yes, behaviour no | German rates and KiD tables ([read][rates-java]) |
| Fast, light on memory | No | About 5 days for one build ([read][issue217]) |

- **Reproducibility.** Java seeds come from the MATSim config ([read][gen-java]); each jsprit builder starts from a
  fresh seeded generator by default ([read][jsprit-b]); carriers are solved on all cores ([read][carriers]). I did not
  verify that results are identical across thread counts.
- **Noise.** One `Random` and one Mersenne Twister are consumed in loop order for rounding, job durations, buildings,
  start times and tour lengths, and there are no explicit error terms or keyed draws ([read][gen-java],
  [read][gen-tdm]). My inference: adding one job in one zone shifts later draws elsewhere, so a scenario differs from
  its base far from the policy. The repair loop adds to this.
- **Stability across versions.** A fleet-sizing change in March 2026 gave 31 % more tours and 19 % more vehicle-km from
  1.2 % more jobs ([read][issue217]).
- **Data.** Zone inhabitants and jobs by industry can be had from census and business registers in Australia, the US and
  Brazil **[memory]**. Splitting regional totals by OSM floor area is a useful low-data fallback, but depends on building
  use tags, whose coverage I expect to vary a lot **[memory]**. The paper lists this as a limitation
  ([read][frontiers]).
- **Run time.** Published: about 5 days in total, 95 h in the repair loop, 8,709 of 13,307 carriers needing it, 24 still
  unsolved after 100 rounds, 10 jsprit iterations, Berlin-Brandenburg at 25 % ([read][issue217], [read][mk-berlin]).
  Hardware is not given. Neither paper reports run times ([read][frontiers], [read][heureka]).
- **Memory.** The Berlin Makefile defaults to a 20 GB Java heap ([read][mk-berlin]). The matrix is a hash map holding
  every zone pair, zeros included, for 36 class-purpose combinations ([read][gen-tdm]). My estimate for 4,000 zones is
  about 580 million entries, tens of GB, plus single-threaded routing of up to 8 million zone pairs. Not measured.

`issue217` is a draft written with an AI tool by a TU Berlin scenario developer, closed 2026-10-19; I did not reproduce
its numbers.

## Method lineage

| Method | Needs | Does well | Status |
|---|---|---|---|
| WIVER (Berlin; IVU, Sonntag) | Potentials, tour rates, stops per tour, skims | Matrices by time slice, no VRP | Open code |
| VISEVA-W (Dresden; TU Dresden, PTV) | Sector x class groups, tours, trips per tour | Own decay per tour leg | PTV product |
| Visum tour-based freight | Order rates, orders per tour, skims | WIVER logic inside Visum | Visum add-on |
| IVV 2005 small-area model | Jobs by sector, inhabitants | Published rate tables | Used by MATSim |
| KiD 2002 and 2010 | (survey) | One-day vehicle diaries | Free microdata |

- WIVER dates from 1985 in West Berlin and was later built into VISEVA ([snippet][mdpi]); its data came from premises
  surveys in Berlin, Munich and Hamburg ([snippet][mdpi]).
- Visum's procedure distributes *orders*, sets tours = productions / orders per tour, distributes start trips, then
  connection trips by a Clarke-Wright savings term, then returns. No explicit tours are built ([read][visum-calc],
  [read][visum-model]).
- VISEVA-W uses separate weighting functions for first, connecting and last trips; DLR took trips per tour from KiD
  ([read][dlr]).
- KiD: over 50,000 vehicles per wave ([snippet][kid-dlr]); public use files for 2002 and 2010 were published
  2025-02-24 ([read][kba]). I found no newer wave. These allow tour start, duration and stop tables to be rebuilt, though
  they stay German.

**Wiver in detail** ([read][wiver-gh], [read][wiver-pyx]). Tours = zone potential x tour rate; first stop by
`potential x exp(b x time)`; next stops weighted by both zones' probabilities x `1/(s - savings)`; optional balancing to
destination potentials; separate time series for start, linking and return trips. A Visum add-in uses it. Cost grows
with groups x zones³; my estimate is minutes to about an hour at 4,000 zones on a workstation. Arrays are dense per
group. Being expected values, it has no random noise.

## Validation, with numbers

| Study | Comparison | Result | Limits |
|---|---|---|---|
| Ewert and Nagel 2024, Berlin ([read][heureka]) | Total vkm vs 2009 forecast for 2025 | 6.8 vs 8.5 M, -20 % | Forecast |
| Ewert and Nagel 2026, Berlin ([read][frontiers]) | Same forecast, private cars included | 11.6 vs 12.5 M, -7 % | Forecast |
| Berlin v7.1 scenario ([read][issue217]) | 254 truck count stations | `truck` goods 1.35x, with long-haul 1.58x | Draft issue |
| Ruhr ([read][frontiers]) | Mean tour distance vs KiD 2002 | "close", no numbers | Unpublished |
| DLR, VISEVA-W, Germany 2007 ([read][dlr]) | Truck vkm vs statistics | -2.6 % total | National, top-down |
| Hensel et al. 2025, Munich ([snippet][hensel]) | Simulated vs counted vehicles | 1.17 % deviation | Abstract only |

- The two Berlin papers differ in reference total because the 2026 one adds 4.0 M vkm of private cars in commercial use
  ([read][frontiers]).
- The Berlin scenario has 37 to 46 M beeline commercial vkm/day for Berlin and Brandenburg ([read][issue217]), about
  three times the paper's figure. Versions and settings differ, so this shows sensitivity, not a like-for-like error.
- Commercial traffic there is about half of the simulated volume at car count stations ([read][issue217]).
- The Ruhr authors listed calibration and validation as future work in June 2025 ([read][mum25]).
- DLR's total trips came from official statistics, so its vkm match is not an independent test ([read][dlr]).
- I found no city-level count validation of WIVER or VISEVA-W.

## Could it serve a package that gives matrices to a static assignment?

**Use as it is: no.** One could turn the MATSim plans into matrices by period, but that means Java, hours to days, and
scenario noise.

**How much depends on the VRP.** Potentials and the gravity model do not. The number of tours, stop order, linking and
return legs, vehicle-km and much of the time-of-day profile do. That is also where the run time and the version
sensitivity are.

**What to borrow** (my recommendation)

1. The structure: a few employment sectors plus households, rates for both ends, vehicle-class shares, purposes by
   producing sector. IVV values only as last-resort defaults, always with calibration.
2. Replace the VRP with WIVER's savings-weighted next-stop choice, simulated vehicle by vehicle with keyed random
   numbers. This is micro-simulated, tour-based and fast. My estimate: about 1.3 million stops x 4,000 candidate zones
   is about 5 billion evaluations, seconds to a minute in C++ on a workstation.
3. Use KiD microdata to test that stop-choice form against observed tours, then re-estimate on local GPS or vehicle
   survey data where there is any.
4. Use `wiver` as the aggregate benchmark in tests.

**What this argues about building.** The German work shows the gap is not a tour algorithm. It is transferable,
validated parameters, which none of these sources provides for Australia, the US or Brazil. A new package is justified by
low noise, speed, estimation and calibration against counts, not by the method itself. If aggregate matrices were
acceptable and GPL is no obstacle, adopting or extending `wiver` should be considered first.

## Not established

- The IVV 2005 report itself (its host refused the fetch): how rates were derived, and its data year.
- Full text of Hensel et al. (site returned 503), Meimbresse and Sonntag, and the 1995 WIVER documentation.
- Current PTV status and price of VISEVA-W and the Visum add-on.
- Any run-time figure other than the one above; any validation of Wiver.

## Sources

[libs]: https://github.com/matsim-org/matsim-libs
[readme]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/README.md
[commits]: https://github.com/matsim-org/matsim-libs/commits/main/contribs/small-scale-traffic-generation
[gen-java]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/GenerateSmallScaleCommercialTrafficDemand.java
[gen-vol]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/TrafficVolumesGenerator.java
[gen-tdm]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/TripDistributionMatrix.java
[jsopt]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/JspritOptimization.java
[vehsel]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/DefaultVehicleTypeSelection.java
[rates-java]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/data/GetGenerationRates.java
[kid-java]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/data/DefaultTourSpecificationsByUsingKID2002.java
[it-test]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/test/java/org/matsim/smallScaleCommercialTrafficGeneration/CommercialTrafficIT.java
[carriers]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/freight/src/main/java/org/matsim/freight/carriers/CarriersUtils.java
[matsim-lic]: https://github.com/matsim-org/matsim-libs/blob/main/matsim/LICENSE
[jsprit]: https://github.com/graphhopper/jsprit
[jsprit-b]: https://github.com/graphhopper/jsprit/blob/master/jsprit-core/src/main/java/com/graphhopper/jsprit/core/algorithm/box/Jsprit.java
[issue217]: https://github.com/matsim-scenarios/matsim-berlin/issues/217
[pr214]: https://github.com/matsim-scenarios/matsim-berlin/pull/214
[mk-berlin]: https://github.com/matsim-scenarios/matsim-berlin/blob/dev/v7/Makefile
[mk-berlin-old]: https://github.com/matsim-scenarios/matsim-berlin/blob/release/v6/Makefile
[areadata]: https://github.com/matsim-scenarios/matsim-berlin/blob/dev/v7/input/commercialTrafficAreaData.csv
[mk-lausitz]: https://github.com/matsim-scenarios/matsim-lausitz/blob/HEAD/Makefile
[mk-leipzig]: https://github.com/matsim-scenarios/matsim-leipzig/blob/HEAD/Makefile
[mk-dresden]: https://github.com/matsim-scenarios/matsim-dresden/blob/HEAD/Makefile
[mk-hannover]: https://github.com/matsim-scenarios/matsim-hannover/blob/HEAD/Makefile
[frontiers]: https://www.frontiersin.org/journals/future-transportation/articles/10.3389/ffutr.2026.1917572/full
[heureka]: https://svn.vsp.tu-berlin.de/repos/public-svn/publications/vspwp/2023/23-15/EwertNagel2023_Heureka_kleinraemigerWV.pdf
[mum25]: https://matsim.org/conferences/mum2025/abstracts/MUM25_paper_3.pdf
[wiver-gh]: https://github.com/MaxBo/Wiver
[wiver-pyx]: https://github.com/MaxBo/Wiver/blob/master/wiver/src/wiver/wiver_cython.pyx
[wiver-pypi]: https://pypi.org/project/wiver/
[visum-model]: https://cgi.ptvgroup.com/vision-help/VISUM_2025_ENG/Content/1_Nachfragemodell/1_3_Wirtschaftsverkehrsmodell.htm
[visum-calc]: https://cgi.ptvgroup.com/vision-help/VISUM_2025_ENG/Content/1_Nachfragemodell/1_3_Wirtschaftsverkehr%20Berechnungsverfahren.htm
[dlr]: https://elib.dlr.de/66323/1/modelling_goods_transportation_with_viseva-w_mueller_schneider.pdf
[mdpi]: https://mdpi.com/2071-1050/11/6/1535/htm
[kid-dlr]: https://www.dlr.de/vf/desktopdefault.aspx/tabid-958/4508_read-36424/4508_page-4
[kba]: https://www.kba.de/DE/Statistik/Forschungsdatenzentrum/Datenangebot/Kraftfahrzeugverkehr_in_Deutschland/kraftfahrzeugverkehr_in_deutschland_node.html
[hensel]: https://doi.org/10.1186/s12544-025-00717-w
