# Methods for a micro-simulated, tour-based commercial vehicle model with little data

Research date 2026-12-28. Marks: **[read]** source opened (PDFs, code or a page fetch); **[snippet]** search result or
abstract only; **[memory]** not checked; **[inference]** my reasoning. Data sources and published parameter values are
left to the other notes.

## Findings

1. **The pieces exist; a validated low-data package was not found.** The closest is MATSim's small-scale commercial
   traffic generator: open data only, Java, GPL, rates from 2005 and tour timing from a 2002 German survey (section 2).
   It has been compared with a national forecast, not with counts.
2. **Evidence on accuracy is thin and mostly not out-of-sample.** No study found that moves a tour-based model to a new
   city and scores it against held-out counts, with and without a local sample.
3. **Counts can fix levels, not behaviour.** A few dozen counts against 10^5 distinct tours cannot separate trip
   generation from stops per tour from leg length. Those must come from priors, and the package should say so.
4. **Transfer without local data can fail badly** at industry-segment level (Edmonton to Calgary truck generation
   models: negative R² in 11 of 15 groups).
5. **Low noise is solvable and is a real differentiator.** Keyed draws and explicit error terms are proven in person
   models; I found no commercial vehicle or freight study that measures the effect.
6. **Fleet synthesis may be unnecessary.** San Diego's model generates day-routes directly from establishments.

## 1. Establishments and fleets

| Data | Method | Evidence |
|---|---|---|
| Business register with sizes | Use as is; place by zone | San Diego takes a synthetic establishment file as input [read S1] |
| Register, small fleet sample | Combinatorial optimisation or joint count model | Windsor, below |
| Jobs by zone and industry, size distribution | Draw sizes until jobs are used up, or IPF/IPU | MASS-GT [read S2], IPU [snippet S3] |
| No sample at all | Generation rates per job or resident; no firms, or notional carriers | MATSim [read S4] |

- **Windsor, Ontario**: a 171-establishment survey expanded to 3,478 synthetic establishments with owned vehicles by
  simulated annealing; zonal vehicle totals matched commercial registration data with R² 0.88 [read S5]. The cut-off
  giving that figure was chosen on the validation data itself.
- **Joint count model** of cars, pickups/vans and trucks per business, Peel region, Canada [snippet S6].
- **MASS-GT** synthesises firms per zone and sector from a sector-by-size-class table. Its code seeds the within-class
  size draw with the class number (`np.random.seed(firm_size)`), so all firms in a closed class get the same size
  [read S2]. A warning about hand-rolled seeding.
- **Route generation instead of fleets** (San Diego, 2022 survey): a binary logit says whether an establishment sends
  out any route, then the number is proportional to the square root of employees times industry and accessibility
  factors, rounded [read S1]. Small firms produce more trips per employee, which zonal totals lose [read S7].
- **POLARIS** synthesises firms and models truck fleet ownership, but uses proprietary inputs (Dun & Bradstreet,
  FleetSeek, CoStar) [snippet S8].

A fleet layer is needed only for fleet questions (electrification, depot charging). **[inference]** Registration totals
by vehicle class are then a control total, not a behavioural sample.

## 2. Tours

| Approach | What it needs | Evidence of quality |
|---|---|---|
| Next-stop simulation (Calgary, San Diego) | Local tour diaries | Best documented; see below |
| Borrowed rates + vehicle routing (MATSim) | Jobs by sector, land use, buildings | Berlin, vehicle-km only |
| Entropy tour synthesis | Trip ends and a candidate tour set; counts optional | Denver |
| Tours from GPS | Truck GPS, land use | Birmingham, Alabama |
| Resampling a small tour sample, or chains from another city | Sample or donor city | **No validation found** |

- **Next-stop simulation.** Calgary's model uses about 37,000 tours and 185,000 trips [snippet S9]. San Diego simulates
  stops one at a time until "terminate"; about one third of surveyed vehicle-days did not end where they started, so
  closed tours were dropped [read S7].
- **MATSim small-scale generator** [read S4]: rates per resident and per job by sector are hard-coded (from an IVV 2005
  report); start times, tour and stop durations come from the KiD 2002 survey; a gravity model distributes trips, with
  an impedance factor the user **must** supply; jsprit then routes synthetic carriers. So even the open-data route
  needs a borrowed trip length.
  - Berlin and Brandenburg: 6.8 million vehicle-km against 8.5 million in the national 2025 forecast, about 20% low
    [read S10].
  - Berlin, 2026 paper: 11.6 against 12.5 million, about 7% low, with offsetting errors by class; no count comparison,
    not calibrated, no run-to-run variation reported [read S11].
  - Both are agreement with another model, in the country the rates come from. They are not transfer tests.
  - An optimiser gives efficient tours; the authors note real service tours are not cost-optimal [read S10].
- **Entropy maximisation.** Denver, original static form: 6.7% MAPE on tour flows given observed trip ends
  [snippet S12]. A later test by the same group gave that static form 52.5%, gravity 112.6% (origin-destination
  flows), and the time-dependent form with counts 2.5% to 29% depending on the weight put on counts [read S13]. The
  "observed" counts were the true tours assigned without error, and candidate tours came mostly from the local survey.
  The 2.5% is a best case, not field accuracy. Aggregate tour flows, not micro-simulation.
- **GPS.** A truck tour model built from 2011 ATRI data reached 31.8% RMSE against counts at 54 high-volume locations,
  against 100% for the region's new trip-based model [read S14]. One study, trucks only. Penetration is partial (about
  10% of Florida heavy truck volume) [snippet S15]; van coverage was not established.
- **Trip matrices to tours.** An RPI method builds tours matching a known O-D matrix with next-stop and return-to-base
  choices [snippet S16]. PAM's freight example samples facility densities; only vans get multiple stops [snippet S17].
- **Borrowed stop counts.** Tour length depends strongly on tour type, depot distance and stop density [snippet S18], so
  borrow the next-stop or stop-rate structure, not mean trip length. Continuous approximations estimate tour length from
  stops and area [snippet S19]. **[inference]** Useful as a sanity check on borrowed parameters.

## 3. Calibration to classified counts and totals

### Methods found

- **Screenline two-step calibration** (SimMobility Freight) [read S20]. Parameters estimated in Tokyo, applied in
  Singapore, 56 daily screenlines. Step 1 clones or removes whole simulated tours by ridge regression (penalty chosen by
  leave-one-screenline-out). Step 2 re-estimates **commodity flow** parameters from the adjusted tours. Mean absolute
  error over mean count fell from 0.55 to 0.23 in 13 iterations. This is fit, not held-out accuracy, and vehicle
  operation parameters were not updated. Cloned tours are picked at random, which adds scenario noise.
- **Scale factors in a production model.** San Diego added calibration factors on truck tour termination; after its
  survey was found to overstate travel and reweighted, assigned volumes fell below counts and needed more adjustment
  [read S21]. Even a fresh local survey needs counts.
- **Cadyts** (Bayesian selection among alternative plans from counts) is established in MATSim for people [snippet S22];
  no freight use found. Bayesian optimisation is used on activity-based models [snippet S23]. No approximate Bayesian
  computation on a commercial vehicle model was found.

### What counts can and cannot identify

Matrix estimation from counts is underspecified in general [snippet S24]. In the screenline study there were 160,952
distinct screenline-sequence tours against 56 screenlines [read S20]. **[inference]** for a tour model:

| Parameter | From classified counts and totals |
|---|---|
| Overall level per observed truck class and period | Yes |
| Coarse time-of-day profile | Yes, with hourly counts; departure and duration effects overlap |
| A few spatial or land-use scalers | Weakly, if screenlines separate them |
| Generation rate vs stops per tour vs leg length | No: counts see mostly their product |
| Purpose and industry mix, service vs delivery | No |
| Depot location, tour closure, destination preferences | No |
| Vans and utes | Often not observable: Australian class 1 puts utes with cars [snippet S25]; US similar [memory] |

A UK review for the Department for Transport (2026) found van classification in counts inconsistent, and the 2003 van
survey gave 86% of the count-based van kilometres [read S26]. So a van level needs an outside anchor (registrations
times annual km, fuel, or a national van survey), and the calibration target itself is uncertain.

**Suggested design [inference]:** keep transferred values as priors; calibrate a short declared list (level by class and
period, one impedance scale, stop-rate constant) by penalised or Bayesian fitting; hold some counts out; report how far
each parameter moved. For residual fit, weight whole tours multiplicatively (list balancing with fractional,
deterministic weights) instead of random cloning, and keep that layer separate from behaviour so a scenario can reuse
it.

## 4. Transfer and Bayesian updating

| Situation | Evidence | Result |
|---|---|---|
| No local data, truck stop generation by industry | Edmonton to Calgary, GPS and points of interest [read S27] | Transferred R² negative in 11 of 15 groups |
| No local data, tour framework | Calgary to Toronto-Hamilton [snippet S28] | "Favourable" correlations; some sub-models newly built |
| No local data, freight generation rates | NCFRP 25 models [snippet S29] | Synthetic correction improves transfer |
| Local sample 432, freight generation | Urban and suburban Kerala [read S30] | Updating helps; asymmetric; some still poor |
| Small local sample, person mode choice | Helsinki to Turku, in FHWA guide [read S31] | See below |
| Counts only, freight agent model | Tokyo to Singapore [read S20] | Error ratio 0.55 to 0.23 |

- Helsinki to Turku: joint estimation on pooled data did best; the combined transfer estimator was highly sensitive to
  local sample size; naive scaling was poor; Bayesian updating was poor on coefficient ratios [read S31]. Updating, even
  of constants only, generally beats direct transfer [snippet S31].
- **[inference]** The practical form is a parameter file that carries a mean and a standard error (or covariance) per
  coefficient, so a local sample or counts can update it. Without published variances, Bayesian updating cannot be done
  properly; the package would need to re-estimate source models itself from open microdata.
- **Not found:** errors for a tour-based commercial vehicle model moved with none, a small and a large local sample.

## 5. Stopping random noise

- **The problem is real.** San Francisco: run-to-run error is minor in aggregates and large at fine detail
  [snippet S32]. MATSim Santiago, 100 seeds: up to 10% relative error even on busy links [snippet S33].
- **Common random numbers.** Rotterdam-The Hague activity model: runs needed for a set precision fell from 2,042 to 23;
  for a small subgroup from 698,551 to 11,487, still impractical [read S34]. Sharing uniforms is not enough for small
  effects.
- **Explicit error terms.** ActivitySim now supports them: a keyed Gumbel draw per chooser and alternative (zones keyed
  by zone ID), stable chooser IDs, identical sampling across scenarios; it documents a runtime penalty of a few percent
  and no extra memory [read S35]. An earlier consortium memo reported more than double [snippet S36]. MATSim
  destination choice used frozen error terms too; storing them would take terabytes [snippet S37].
- **In commercial vehicle models.** San Diego builds route IDs from the establishment ID, so keyed streams survive
  scenario changes, and route counts are deterministic rounding [read S1]. MATSim's generator draws from single shared
  seeded generators and rounds O-D cells [read S4]; **[inference]** a small input change can reshuffle later draws.
  MASS-GT seeds per step, some per entity [read S2].

**For the package [inference]:**
1. Counter-based generator keyed by (seed, establishment ID, route number, stop number, decision, alternative ID)
   [snippet S38]. No shared stream; thread count then cannot matter.
2. Explicit error terms for destination and next-purpose choices.
3. Route counts as `floor(x) + (u < frac(x))` with keyed `u`: unbiased and monotone, unlike plain rounding, which
   zeroes many small firms.
4. Stable synthetic establishments: growth adds or removes firms without renumbering the rest.
5. An expected-value mode (fractional route weights) for matrices. Tour chains still branch, so pure expected values
   work only for generation and first choices. I found no published use in commercial vehicle tour models.

## 6. Data level, method, quality and answerable questions

| Level | Workable method | Expected quality and evidence | Questions that remain answerable |
|---|---|---|---|
| 1. Own commercial vehicle survey | Estimate next-stop models locally; calibrate to counts | Best. Still needs count calibration (San Diego [read]) | Land use, depot siting, time-of-day restrictions, vehicle class shifts, access limits. Pricing only if cost terms are estimable |
| 2. GPS or telematics tours | Estimate truck tour and stop models from GPS; counts for expansion | Trucks: 31.8% RMSE vs 100% trip-based (one city) [read]. Purpose and industry unknown; vans weak; transfer of GPS generation models poor [read] | Truck routes and bans, facility relocation, truck VKT and time of day. Not van or service policy |
| 3. Classified counts, jobs by zone and industry, register | Synthetic establishments; transferred structure; penalised count calibration | Count error cut by more than half (0.55 to 0.23, in-sample) [read]. Held-out accuracy unknown | Network schemes, growth and new precincts, broad time-of-day shifts. Behavioural responses rest on the donor city |
| 4. Jobs by zone and a few counts | Borrowed rates and tour parameters; one factor per class and period | Little evidence. Berlin, same-country rates: 7% to 20% below a forecast in vehicle-km [read] | Order of magnitude of VKT, scenario differences from land use and network. Not link volumes without checks |
| 5. Population and points of interest only | Jobs proxied from buildings and POIs; borrowed everything; anchor level to national per-capita totals | **No evidence.** OSM completeness varies by place; building types up to 84% accurate in one study [snippet S39] | Illustration and relative spatial patterns only. No absolute volumes |

**Is it clearly better than rates plus gravity?** **[inference]** At levels 1 to 3, plausibly: tours, stop timing and
vehicle-class logic answer questions the trip-based method cannot. At levels 4 and 5 there is no evidence that a tour
model forecasts volumes better; its advantages would be behaviour that responds to distance and density, and low noise.
The package should ship a plain validation report and a count-scaled baseline to beat.

## Not established

- Accuracy of any transferred **tour-based** commercial vehicle model against local counts.
- Validation of tours resampled from a small sample or drawn from another city (Gauteng work checks chains within its
  own
  GPS data [snippet S40]).
- Accuracy of POI- or OSM-based employment proxies for commercial vehicle generation.
- Numbers from the Calgary and Toronto validations (paywalled).
- Gauteng, Cadyts, PAM and POLARIS points rest on snippets.

## Sources

- S1 SANDAG code: https://github.com/SANDAG/ABM/tree/main/src/asim-cvm
- S2 MASS-GT code: https://github.com/mass-gt/tfs-harmony/tree/HEAD/src/calculation
- S3 https://repository.tudelft.nl/record/uuid:ee1d81aa-9ac2-4aec-9439-59a5c0da90e0
- S4 https://github.com/matsim-org/matsim-libs/tree/master/contribs/small-scale-traffic-generation
- S5 https://ageconsearch.umn.edu/record/319307/files/agecon-trf-1425.pdf
- S6 https://ideas.repec.org/a/kap/transp/v45y2018i3d10.1007_s11116-017-9758-2.html
- S7 https://github.com/SANDAG/ABM/blob/main/docs/design/demand/cvm.md
- S8 https://polaris.taps.anl.gov/polaris/theory/freight_model/firm_synthesis.html
- S9 https://ideas.repec.org/a/eee/transb/v41y2007i9p981-1013.html
- S10 Ewert and Nagel, HEUREKA 2024:
  https://svn.vsp.tu-berlin.de/repos/public-svn/publications/vspwp/2023/23-15/EwertNagel2023_Heureka_kleinraemigerWV.pdf
- S11 https://www.frontiersin.org/journals/future-transportation/articles/10.3389/ffutr.2026.1917572/full
- S12 https://trid.trb.org/view.aspx?id=881020
- S13 Sanchez-Diaz et al. 2015: https://publications.lib.chalmers.se/records/fulltext/217196/local_217196.pdf
- S14 https://www.scirp.org/journal/PaperInformation.aspx?PaperID=71356
- S15 https://rosap.ntl.bts.gov/view/dot/27807
- S16 https://trid.trb.org/View/848233
- S17 https://arup-group.github.io/pam/stable/examples/13_Advanced_Freight_Synthesis
- S18 http://web.cecs.pdx.edu/~maf/Journals/Analysis%20of%20the%20Efficiency%20of%20Urban%20Commercial%20Vehicle%20Tours.pdf
- S19 https://rosap.ntl.bts.gov/view/dot/18171/dot_18171_DS1.pdf
- S20 Hara et al.: https://arxiv.org/pdf/2108.05995
- S21 https://sandag.github.io/ABM/latest/release-notes.html
- S22 https://people.kth.se/~gunnarfl/cadyts.html
- S23 https://arxiv.org/pdf/2302.03480
- S24 https://etheses.whiterose.ac.uk/id/eprint/12724/1/291799.pdf
- S25 https://dit.sa.gov.au/__data/assets/pdf_file/0008/526652/austroads_classes.pdf
- S26 https://assets.publishing.service.gov.uk/media/6a5e016aa2662d4563fe39d1/inclusion-of-light-goods-vehicles-in-a-national-freight-transport-model.pdf
- S27 Asgari 2025 thesis:
  https://ucalgary.scholaris.ca/server/api/core/bitstreams/769940bd-13c5-48e5-8ccc-2165cc80bc04/content
- S28 https://www.sciencedirect.com/science/article/abs/pii/S0966692312001251
- S29 https://itspubs.ucdavis.edu/publication_detail.php?id=2376
- S30 https://pmc.ncbi.nlm.nih.gov/articles/PMC8280570/ (read through the Europe PMC full-text service)
- S31 https://rosap.ntl.bts.gov/view/dot/55895/dot_55895_DS1.pdf
- S32 https://www.worldtransitresearch.info/research/792
- S33 https://www.bohrium.com/paper-details/output-variability-caused-by-random-seeds-in-a-multi-agent-transport-simulation-model/813040155056144384-22969
- S34 Zhou et al. 2023: https://publications.tno.nl/publication/34640790/QBQ2S9/zhou-2023-on.pdf
- S35 https://github.com/ActivitySim/activitysim/blob/main/docs/dev-guide/explicit-error-terms.md
- S36 https://docs.google.com/document/d/1g1RcT7Am6TMdnykOgJmrtZ__bCDS3aCl/export?format=pdf
- S37 https://svn.vsp.tu-berlin.de/repos/public-svn/publications/vspwp/2012/12-07/2012-02-06-HorniNagelAxhausen.pdf
- S38 https://arxiv.org/html/2603.11084v1
- S39 https://publikationen.bibliothek.kit.edu/1000130249/128335554
- S40 https://www.sciencedirect.com/science/article/pii/S235214651600079X
