# Synthetic business establishments: methods and evidence

Research notes, 2026-12-29. **[read]** = the source's text or code was opened; **[snippet]** = search result or abstract
only; **[estimate]** = my arithmetic; **[judgement]** = my view. Does not repeat notes 07, 13 and 01.

## Findings

1. **I found no study showing that synthetic firms, instead of zonal jobs, improve truck counts, trip generation or
   tours.** Search was broad but not exhaustive.
2. **Size matters because trips grow much less than in proportion to jobs**: elasticities mostly 0.35-0.7 for
   deliveries, with many sectors flat (a constant per establishment).
3. **For linear "constant + rate x jobs" models no synthesis is needed**: establishment counts plus jobs by zone give
   the same trip ends. Synthesis matters for curved forms and for giving each tour a firm, place and vehicle.
4. **Reported fits are mostly against the controls used to build the population.** With small samples, detail in the cross-tables
   matters more than sample size.
5. **Size within a class is usually handled crudely** (midpoint, average or uniform). I found no freight model using a
   fitted lognormal or Pareto.

## 1. Methods

| Model or study | Method | Size within class | Zone allocation | Reported check |
|---|---|---|---|---|
| Hamilton test against all 11,499 firms ([read][ryan], conference version) | IPF reconstruction and combinatorial optimisation (CO) | Classes only | Census tract | See below |
| SANDAG ([read][syn], [read][est]) | Knapsack per land use zone and sector, against size-class shares | Split evenly, remainder random | Micro-zone jobs matched exactly | Size-share overlap (1 = identical): 0.91-0.99 by sector region-wide, 0.86-0.96 zone average |
| Ohio ([read][ohio]) | Multiple knapsack from seed pools of state employment records | Fitted truncated exponential, kernel or beta density | TAZ job targets | One sector shown: jobs 99.9%, size-share RMSE 0.009 |
| SynthFirm, US ([read][synf]) | Expand County Business Patterns (CBP) counts | Average per class, rescaled to CBP jobs | ZIP to zone, weighted by LEHD jobs; random point | Not examined |
| CMAP, Chicago ([read][cmap]) | Expand CBP counts | Class midpoint; guide notes the resulting lumpiness | County to mesozone | None found |
| SimMobility, Boston prototype ([read][simb]) | Expand ZIP-code patterns | Uniform | Integer programmes into buildings | None found for establishments |
| Bay Area thesis ([read][gard]) | Bayesian networks trained on a commercial establishment database (NETS) | Classes only | Tract node or ZIP totals | See below |
| SimMobility Singapore ([snippet][simsg]) | IPF, firms with floor area | Not obtained | Not obtained | Not obtained |
| Phoenix (MAG) ([snippet][mag]) | Firm synthesiser | Not obtained | TAZ | County totals |
| Karlsruhe, logiTopp ([read][kit]) | OpenStreetMap objects, up-sampled to a register; floor area | None | Direct | None for establishments |
| Freturb, France ([snippet][fret]) | No synthesis: uses the SIRENE register | Observed | Observed | Model, not population |
| Flanders ([snippet][abed]) | IPU | Not obtained | Not obtained | Not obtained |

[Windsor](https://ageconsearch.umn.edu/record/319307/files/agecon-trf-1425.pdf) is in note 13.

### What matches the margins, and with what error

- **Hamilton** (Freeman-Tukey distance from the true size-by-industry-by-tract table; lower is better). At a 5% sample
  with the usual public tables, CO averaged 21,500 and IPF 27,300 over 50 runs. With those tables CO won at every sample
  size except 50% and 100%. For CO, the best run with coarse tables (100% sample, 19,300) was worse than the worst run
  with the full joint table (1% sample, 9,400) ([read][ryan]).
- **Bay Area** (standardised RMSE on county x sector x size). With controls from the training data: pooled network about
  0.11, one per sector 0.064, one per county and sector 0.025. Against public CBP plus non-employer counts, with size not
  controlled, about 0.5; the author attributes much of this to the two sources disagreeing. Most error was in the three
  smallest size classes ([read][gard]).
- **IPF/IPU and knapsack** reproduce whatever they control, so margin fit says nothing about joint cells, spatial
  detail or traffic.

### Drawing sizes within a class

- US establishment sizes fit **lognormal better than Pareto**: whole distribution, mu about 1.37, sigma 1.61 (2012)
  ([read][kls]). Pareto fitted to the whole range is implausibly heavy; a lognormal-Pareto convolution fits better
  still. Retail has thinner tails than average.
- Using those parameters (rounded to integers), the class midpoint overstates the class mean by 21% (1-4 jobs), 5%
  (5-9), 13% (20-49) and 18% (100-249). With trips proportional to the square root of jobs, the overstatement is 3-14%
  **[estimate]**.

## 2. How trips grow with establishment size

Units differ between studies; do not mix them.

### Freight attraction (deliveries received)

| Sector | New York, weekly ([read][sd14], adapting Holguín-Veras 2012) | New York power model, exponent ([read][sd14]) | Gothenburg, weekly ([read][sd17]) |
|---|---|---|---|
| Construction | 10.8, flat | 0.41-0.45 | - |
| Manufacturing | 14.2, flat | 0.36 (FTA = 3.67 E^0.36) | - |
| Wholesale | 11.36 + 0.345 E | 0.57 | - |
| Accommodation and food | 6.54 + 0.40 E | 0.35-0.40 | 2.85 + 0.46 E (food) |
| Retail | 15.35 + 0.31 E | 0.37; 0.65-0.69 with spatial lag | 6.90 + 1.42 E (perishable); 1.70 E (other) |

- Fit is weak: R² of the New York linear models is 0.00-0.22 ([read][sd14]).
- NCFRP 25: the trip model is flat in 51% of industry segments, constant plus rate in 31%, and proportional to jobs in
  18% ([snippet][ncfrp]).
- **Brazil**, 860 establishments in nine municipalities, sectors pooled, log-log weekly deliveries on employees:
  elasticity 0.39 (all), 0.41 (capitals), 0.26 (medium cities), 0.56 (larger), 1.06 (small); R² 0.40-0.52
  ([read][br]).
- **Addis Ababa**: trip attraction exponents below 1 in all four sectors studied; tonnage exponents from 0.47
  (wholesale) to 1.77 (construction) ([read][addis]). Tonnage and trips scale differently.
- **Medellín**: freight-intensive sectors about 2.3 daily trips per establishment, service sectors 1.0
  ([snippet][med]).
- **San Diego** stated deliveries per establishment per weekday, by industry, not split by size: 2.8 (health) to 5.5 (retail), all
  3.6 ([read][sds]). The model uses 0.705 x sqrt(E) x industry factor (0.82-1.63) ([read][est]).

### Freight production (shipments sent)

- Gothenburg first predicts whether a firm makes its own freight trips (it depends on sector and jobs), then how many
  per week: retail non-perishable 1.07 E; retail perishable 3.91 + 0.35 E; food 3.35 flat (16-40 observations each)
  ([read][sd17]).
- San Diego stated shipments per weekday: all 4.6; industrial and utilities 9.6; transport 14.4 ([read][sds]).
- San Diego routes, given at least one: 0.958 x sqrt(E) x industry and accessibility factor ([read][est]).

### Service trips

| Measure | Value | Source |
|---|---|---|
| Visits received per establishment per day, models applied to eight US cities | 0.36-0.52 | [read][sta] |
| Visits received per job per day, same | 0.017-0.025 | [read][sta] |
| Service share of freight plus service attraction | 8.5-17% | [read][sta] |
| Surveyed establishments receiving under 1 a day (277, New York State) | over 90%; vans most common | [read][sta] |
| Trips made per service firm per day, Medellín (107 firms, about 10 jobs) | 4.9 | [read][stp] |

No open text gave service-trip coefficients by industry.

### What this implies for zones [estimate]

Weekly retail deliveries, 100 jobs: one establishment gives 46.6; twenty of five jobs give 338 (7 times) with
15.35 + 0.31 E. Rates fitted per job on an average size mix are not biased on average; they err where a zone's mix
differs. The New York power-model sample (and apparently the linear one) excluded firms with five or fewer
employees ([read][sd14]), so those fits are extrapolated for the smallest class, which holds about half of establishments (lognormal above, **[estimate]**).

## 3. Does a firm own a vehicle, or send one out?

- **San Diego survey** (2,697 establishments, unweighted): 39% own or lease a business vehicle, 23% use employees' own
  cars, 23% use other non-owned vehicles; 55% use vehicles commercially ([read][sds]).

| Vehicles per establishment | Light | Single-unit truck | Multi-unit truck |
|---|---|---|---|
| Agriculture, mining | 1.29 | 0.33 | 0.32 |
| Manufacturing | 1.16 | 0.54 | 0.29 |
| Industrial, utilities | 6.98 | 1.69 | 1.36 |
| Retail | 0.65 | 0.56 | 0.32 |
| Wholesale | 1.83 | 0.62 | 0.57 |
| Construction | 2.92 | 0.98 | 2.23 |
| Transport | 4.23 | 1.35 | 2.36 |
| Information, finance, professional | 1.71 | 0.96 | 0.26 |
| Education, public, other services | 4.03 | 2.11 | 0.84 |
| Health | 1.69 | 0.29 | 0.01 |
| Accommodation, food, leisure | 0.95 | 0.15 | 0.02 |

- **Any route today** (binary logit on sector group and employees, before calibration, [read][est]). Probability at 1,
  10 and 100 jobs **[estimate]**: agriculture, manufacturing, wholesale 0.56, 0.58, 0.78; construction, utilities,
  retail, transport 0.50, 0.52, 0.65; information, professional, leisure, food 0.44, 0.44, 0.45; education, public,
  health 0.30, 0.32, 0.45. Size hardly matters below tens of employees.
- **Peel, Canada**: joint model of cars, vans and trucks per business; ownership rises with employees, construction
  favours vans, and vehicle types substitute ([snippet][peel]).

## 4. Synthetic firms versus zonal jobs

**No direct comparison found.** Nearest evidence:

- Gothenburg applied establishment models to 171 real establishments in one district: 239 trips against 195 vehicles
  counted at the cordon (+22.5%), with differing coverage and years and no zonal alternative ([read][sd17]).
- NCFRP 25 warns that aggregating a constant-plus-rate model must multiply the constant by the number of
  establishments ([snippet][ncfrp]). That needs counts, not a synthetic population.
- SANDAG justifies synthesis by small firms making more trips per job (note 07); not tested against a zonal version.

## 5. Pitfalls

| Pitfall | Evidence | Handling **[judgement]** |
|---|---|---|
| Registered or head-office address | Australian business counts place a multi-site business in one area only ([snippet][abs]) | Prefer site-level sources; flag large office records in operating sectors |
| Multi-site firms | CBP counts establishments, but firms under 10 employees may not be split into sites ([read][cbp]). Depot and fleet may sit at another site | Allow a parent ID and depot site |
| Non-employers | US: 29.8 million non-employer businesses against about 8.3 million employers ([snippet][nes]). CBP excludes them, and farms, most government, rail and post ([read][cbp]) | Separate, optional population with its own rates |
| CBP cells | Cells under three establishments are dropped; noise added (page marked no longer current) ([read][cbp]) | Control to higher-level totals |
| Sources disagree | Synthetic San Diego has about 5% more establishments than the state employment department's count; CBP under-represents small firms ([read][est]) | Declare one controlling source |
| Stated trip counts | San Diego calibrated routes to driver diaries, which matched traffic targets better than establishment answers ([read][est]) | Do not treat stated rates as observed |
| Mobile workers | Jobs counted at a base they do not work at; no share obtained | User-set factors for construction, cleaning, labour hire |
| Big generators | New York: the port is 2.6% of city truck trips. In Manhattan, 56 large buildings have about 4% of freight trips and 146 large parcels about 37% of attraction (modelled) ([read][ltg]) | User list of special generators that replaces the synthetic firm; group firms by building |

## Design recommendation [judgement]

1. Take a real establishment list if the user has one. Otherwise expand zone-or-county counts by industry and size,
   then allocate to zones in proportion to jobs by sector. A knapsack solver is not justified by any evidence found.
2. Where only marginals exist, IPF then integerise; where a sample exists, CO is the better-supported choice.
3. Within class, draw from a lognormal truncated to the class (integer, keyed by establishment), then rescale to job
   totals.
4. Make generation forms selectable: constant, constant plus rate, power. Test each against a zonal-jobs baseline on
   counts; that comparison would be new.

## Not verified or not obtained

- NCFRP 25/37 coefficient tables (TRB, RPI and National Academies servers refused or timed out); New York linear values
  are a second author's adaptation.
- São Paulo sector models and any Australian establishment generation rates.
- Maryland or Baltimore synthesis method, Phoenix validation, Singapore validation, Flanders errors (pages refused or
  unavailable). No Toronto synthesis validation found.
- Germany beyond logiTopp and note 13; Freturb's own-account share; any backcast of a synthetic firm population.

## Sources

[ryan]: https://ctrf.ca/wp-content/uploads/2014/08/Population-Synthesis-Comparing-the-Major-Techniques.pdf
[syn]: https://github.com/SANDAG/ABM/blob/main/src/main/python/MGRAEmpByEstSize2.py
[est]: https://sandag.github.io/ABM/pdf_reports/202412_CVM_EstimationCalibration.pdf
[sds]: https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/commercial-vehicle-survey-report-2022.pdf
[ohio]: https://www.otdmug.org/wp-content/uploads/2022/11/OMUG-EstablishmentSyn_18Nov22.pdf
[synf]: https://github.com/LBNL-UCB-STI/SynthFirm/blob/main/utils/Step1_Firm_Generation.py
[cmap]: https://cmap.illinois.gov/wp-content/uploads/CMAP_FreightModel_UsersGuide_FinalDraft.pdf
[simb]: https://arxiv.org/pdf/2305.07318
[gard]: https://escholarship.org/content/qt3qj7k9w0/qt3qj7k9w0_noSplash_7b87d4422511031d70de0f221025add7.pdf
[simsg]: https://dspace.mit.edu/entities/publication/3afa5fca-399b-4769-b937-9a0fcb12562b
[mag]: https://azmag.gov/Portals/0/Documents/MagContent/2017-11-15_TMIP-Webinar-MAG-Behavioral-Freight-Model-and-Regional-Microsimulation-Model.pdf
[kit]: https://publikationen.bibliothek.kit.edu/1000181302/159363292
[fret]: https://halshs.archives-ouvertes.fr/halshs-02130945
[abed]: https://www.researchgate.net/publication/275532543
[kls]: https://ltlewis.net/KLS.pdf
[sd14]: https://publications.lib.chalmers.se/records/fulltext/213671/local_213671.pdf
[sd17]: https://publications.lib.chalmers.se/records/fulltext/240062/local_240062.pdf
[ncfrp]: https://www.nap.edu/read/22659/chapter/10
[br]: https://mdpi.com/2071-1050/14/16/10300
[addis]: https://research.slu.se/ws/portalfiles/portal/19351620/fulltext.pdf
[med]: https://etrr.springeropen.com/articles/10.1186/s12544-018-0290-z
[sta]: https://www.metrans.org/assets/upload/1-4%20ramirez-rios%20ppt-0.pdf
[stp]: https://www.metrans.org/assets/upload/4-3%20moreno%20palacio%20ppt-0.pdf
[peel]: https://link.springer.com/article/10.1007/s11116-017-9758-2
[abs]: https://www.abs.gov.au/methodologies/counts-australian-businesses-including-entries-and-exits-methodology/jul2021-jun2025
[cbp]: https://www.census.gov/programs-surveys/cbp/technical-documentation/methodology.html
[nes]: https://census.gov/newsroom/press-releases/2024/2022-nonemployer-statistics.html
[ltg]: https://jtlu.org/index.php/jtlu/article/download/406/526
