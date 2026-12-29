# CRISTAL and freight in POLARIS

Research notes, 2026-12-28. Public sources only. **(read)** means I opened the source and it says so; **(snippet)**
means only a search result says so. Each marker links to its source.

## Findings

1. **On public evidence, CRISTAL is not something a small team can adopt, extend or contribute to.** The POLARIS engine
   needs a licence file or licence server ([read][lic]), I found no public engine source (the public GitLab group shows
   only an issue tracker, [read][git]), and the freight database can only be built automatically for US regions, with
   processes that are not available through Polaris-Studio ([read][sfr]).
2. **Its core is commodity-based** (tonnes, FAF, input-output tables, supplier choice), which is outside our scope. The
   vehicle-based parts sit around that core: parcel demand and delivery tours, service tours, and chaining of truck trip
   tables into tours.
3. **Light commercial vehicles are a gap.** The fleet model predicts heavy and medium trucks only ([read][firm]). Vans,
   utes and trade vehicles appear, if at all, through the service-tour and parcel modules ([read][ops]).
4. **I found no truck-specific validation** against counts, truck vehicle miles or a commercial vehicle survey.
5. **POLARIS itself has used the fallback we would need**: an MPO's truck trip table chained into tours, for Atlanta
   ([read][slides]).
6. **Against "build"**: POLARIS is young but moving fast in freight (first integrated freight model in release 2025.06,
   more in 2026.07 and 2026.12, [read][rel]), and a build process for Australian models exists (passenger side as far as
   it says, [read][mum-abs]). For a large metro that wants activity-based demand, dynamic assignment and freight
   together, licensing it could beat writing something new.

## What CRISTAL is

Collaborative, Informed, Strategic Trade Agents with Logistics, by Monique Stinson and Abolfazl (Kouros) Mohammadian,
*Transportation Research Interdisciplinary Perspectives* 13, 100539, 2022 ([read][slides]; I did not get the article
text). A first implementation inside POLARIS was published in 2020 by Stinson, Auld and Mohammadian ([read][p2020]).
It has strategic (firm, fleet, partners), tactical (shipments) and operational (vehicles, traffic) layers
([read][p2020]). Today POLARIS uses CRISTAL for business-to-business (B2B) movements of goods-producing sectors and adds
modules for external trips, empties, services and home deliveries ([read][fm]).

## Structure, step by step

| Step | Method | Data | Basis | Stands alone? |
|---|---|---|---|---|
| Firm and establishment synthesis | Iterative fit to totals; NAICS, employment, revenue, location ([read][firm]) | CBP, ZBP, SUSB, FAF5, CFS, IO; proprietary Dun & Bradstreet, FleetSeek, CoStar ([read][firm]) | Mixed (tonnage rates per employee) | Yes, the establishment list |
| Fleet and distribution-centre ownership | Bayesian seemingly unrelated Tobit regression: heavy trucks, medium trucks, centre area ([read][firm]) | US firms; partly proprietary | Vehicle | In principle |
| Supplier selection and trade | Current docs: random draw from IO-compatible candidates; optimisation "in progress" ([read][chan]). Newer: linear programme fitted to FAF flows and CFS distances, Gurobi ([read][sup]) | IO make-use, FAF5, CFS, supplier rating survey | Commodity | No |
| Carrier | Own fleet, else a transport firm near the supplier ([read][chan]) | Synthetic firms | Commodity | No |
| Mode and shipment size | Joint copula logit; truck, rail, air, courier; five size classes ([read][log]) | Large shipment survey | Commodity | No |
| Distribution channel | Points of entry by mode: road boundary crossing, rail terminal, airport ([read][log]). 2020 version chose transshipment nodes by inventory-theory cost, a stated placeholder ([read][p2020]) | Freight database | Commodity | No |
| Delivery tours (B2B and parcel) | Single-depot routing with capacity, hours and time windows, solved by a two-level variable neighbourhood and tabu search; picks diesel or electric trucks ([read][ops]) | Stops and depots | Vehicle | Yes |
| Service tours | Providers placed by land use; maximum radius and departure time by industry; random forest for stop count; stop type by service type; stop duration; sequencing ([read][ops]) | 2017 Austin commercial vehicle survey ([read][ops]) | Vehicle | Yes |
| Parcel demand | Two-stage hurdle ordered probit per household: takes part, then delivery-to-shopping ratio ([read][ecom]) | LBNL WholeTraveler ([read][ecom]); a Chicago zone regression used Columbus, Ohio UPS GPS data ([read][ops]) | Household | Yes, given synthetic households |
| Meals and groceries | Zero/one-inflated beta model ([read][odd]); delivered by ride-hail fleet ([read][fm]) | Household traits | Vehicle | Needs ride-hail simulation |
| External and empty trips | FAF5 tonnes split to counties by gravity, converted to trucks, calibrated to boundary counts; only through trips are used downstream ([read][ext]) | FAF5, HPMS | Commodity source, vehicle output | The count-calibration idea |
| Other freight trips | Taken from the MPO's trip tables ([read][fm]); a switch chains trip-table trips into tours ([read][par]) | MPO model | Vehicle | Yes |

**Start times and vehicle type.** Service tours have a departure-time model ([read][ops]). For B2B and parcel tours I
found no documented start-time model; release 2026.12 added planned start and end times for delivery legs ([read][rel]).
Off-hour delivery is a lever: a share of receivers is shifted to 7 pm to 6 am ([read][big]). Vehicle class follows fleet
ownership, with powertrain matched in the touring step ([read][slides]).

**The Atlanta fallback** (TRB 2023, [read][slides]): 520,000 medium and 418,000 heavy truck trips a day from the Atlanta
Regional Commission's model; depots spread over industrial zones; stop numbers drawn from daily miles (2002 VIUS: about
48 medium, 96 heavy) and trip length; trips chained so that each leg still matches the input table. It was built to get
battery state of charge along a tour. This is close to what a low-data package could do over our current gravity tables.

## Where freight agents meet passenger agents

- Household e-commerce orders come from the synthetic population, and deliveries replace physical shopping trips
  ([read][ecom]).
- Trucks load the same dynamic traffic assignment as people, with truck speed multipliers and lane blocking time at the
  end of a freight trip ([read][par]).
- Energy comes from Argonne's Autonomie ([read][big]). Charger siting is a separate optimisation on clustered demand,
  for parcel depots and B2B ([read][evcs]). A 2050 Chicago study includes depot and dock charging ([read][y2050]).

## Applications, computing, validation

Freight work is reported for Chicago ([read][big], [read][y2050]), Atlanta-Chattanooga-Knoxville ([read][slides]), and
supplier selection for Atlanta, Chicago, Dallas-Fort Worth and Los Angeles ([read][sup]). A 2025 map lists eight
operational regional models including Austin and Detroit, and Sydney and Brisbane as in progress with QUT
([read][mum-pres]); it does not say which models run freight. A 2023 Chicago scenario shows 1.03 million medium and
heavy truck trips and 8.13 stops per tour, each marked +26% under 35% more freight demand; the slide does not say
whether these are base or scenario values ([read][slides]).

| What | Figure |
|---|---|
| Whole POLARIS run | "Four- to six-hour run time for up to 10 million agents" ([read][vms]) |
| One day, 25% sample of Chicago | About 157 min, 2025 ([read][mum-abs]) |
| Chicago study | 192 scenarios, each run repeatedly, on an HPC cluster ([read][big]) |
| Supplier selection only, per metro | 5.2 to 13.5 hours; data preparation is 60 to 70% of end-to-end time ([read][sup]) |
| National supplier selection | 14.4 hours on 128 cores and 256 GB ([read][nat]) |

Memory needed for a regional run: not found.

**Validation.** The only numbers I found are not truck-specific. Dallas-Fort Worth 2019 link counts: 11,273 links, total
-2.3%, RMSE 46.4%, R2 88.4%; 1,196 freeway links: -6.3%, RMSE 25.1%, R2 67.9% ([read][mum-pres]). Chicago is checked on
INRIX speeds ([read][mum-pres]) and calibrated to travel surveys, with external trips taken from MPO tables
([read][big]). The 2026 national paper says its freight targets are calibration inputs and that no public data can
validate firm-to-firm trade ([read][nat]). No parcel-module validation found.

## Availability

- **Engine**: licensed, node-locked or floating ([read][lic]). Free for academic and US-government-funded research
  ([read][vms-rel]). The request form has commercial use, country, "U.S. institution yes/no", evaluation, lease and
  permanent options, so a non-US consultant can ask ([read][form]). Fees are not published.
- **"Open source"**: the engine's documentation page calls it that ([read][eng]) while requiring a licence; I found no
  public source.
- **Polaris-Studio** (Python tools): on PyPI, 2026.12.18, under a custom "LicenseRef-Polaris-Studio" licence
  ([read][pypi]). A 2024 announcement calls it open-source ([read][studio-ann]); the DOE software record says "Closed
  Source" ([read][osti]). I did not read the licence text.
- **Documentation**: theory, parameters and a list of freight tables are public ([read][fm], [read][par],
  [read][fdm]). For help populating the freight database one must contact the team ([read][sfr]).
- **Outside Argonne**: the 2025 map shows MPOs, universities and companies as partners ([read][mum-pres]); who runs the
  freight part themselves is not established. The docs also list Bordeaux (testing) and Versailles (in progress) models
  ([read][gs]). The DOE record names Outer Loop Consulting as a research organisation for
  Polaris-Studio ([read][osti]), so the team may know more first-hand than these notes.

**Could a city or consultant outside the US adopt it?** The passenger model, perhaps, with a licence. The freight model,
not practically: US-specific inputs, proprietary firm data, no public builder and a closed engine.

## Against the design principles

| Principle | CRISTAL / POLARIS freight |
|---|---|
| Micro-simulated, tour-based | Yes for establishments, parcel, B2B and service tours; external and MPO trips stay trips |
| Reproducible on any thread count | Partly. 2026.12 improved traffic reproducibility across threads ([read][rel]); the release guide still says to check one thread first ([read][cyc]). Freight: not public |
| Low random noise | Optional keyed Gumbel errors, off by default, for listed passenger choices ([read][par], [read][dc]). No freight choice is listed. The routing heuristic is described as using "ample randomness" ([read][ops]) |
| Australia, US, Brazil data; fallbacks | US yes, partly proprietary. Australia: no freight build published. Brazil: nothing found. Fallback: chain trip tables |
| Fast, light, workstation | No for the freight chain: hours for supplier selection, commercial solvers, HPC use. Memory not public |

## What to take and what to leave

**Take** (published design, not code):

- Parcel demand per household from the same synthetic population as the person model, net of shopping trips.
- The service-tour sequence: provider, departure time, number of stops, stop locations, durations, order. It needs a
  commercial vehicle survey, so ship transferable defaults and say where they come from.
- Trip table to tours, as the lowest-data route.
- External trips as a separate block calibrated to boundary counts.
- Stable keyed error terms, which POLARIS added for passengers and does not list for freight.
- Publish truck validation by vehicle class, which would set the package apart.

**Too heavy for small and medium cities**: national firm synthesis, supplier selection and trade, mode and shipment
size, points of entry, charger-siting optimisation, coupling to a dynamic traffic assignment, and mixed-fleet routing
heuristics.

**Placing it.** SimMobility Freight is a long-to-short-term agent simulator built on commodity contracts
([snippet][smf]); its licence grants free use for non-commercial purposes and the public repository was last pushed in
June 2022 ([read][sm-lic]). BEAM CORE's SynthFirm (US firms and B2B flows, commodity-based, BSD-style licence,
[read][sf]) and FRISM (household shopping, shipments to carriers, tour plans with OR-Tools, BSD-3, pushed September
2026, [read][frism]) are openly licensed, unlike the POLARIS engine. FRISM's tour and B2C modules are the closer code
to look at; assessing them is outside these notes.

## Not established

- The text of the 2022 CRISTAL article and of the Polaris-Studio licence.
- Licence fees and terms for commercial or non-US users.
- Memory use, freight seeds and determinism.
- Any truck or parcel validation; Argonne may hold unpublished results.
- Whether the Australian or French models include freight.

## Sources

- POLARIS docs: [freight][fm], [firms][firm], [channel][chan], [logistics][log], [truck operations][ops],
  [external][ext], [charging][evcs], [e-commerce][ecom], [on-demand][odd], [random choice][dc], [scenario
  parameters][par], [engine][eng], [licences][lic], [releases][rel], [release cycle][cyc], [Studio freight][sfr],
  [freight tables][fdm], [getting started][gs].
- Argonne and DOE: [tool page][vms], [2025.12 release][vms-rel], [Studio release][studio-ann], [licence form][form],
  [OSTI record][osti], [GitLab group listing][git], [PyPI metadata][pypi].
- Papers and slides: [2020 POLARIS freight paper][p2020], [TRB 2023 slides][slides], [2025 model-building
  abstract][mum-abs] and [slides][mum-pres], [Chicago scenarios, 2024][big], [Chicago 2050, 2026][y2050], [supplier
  selection, 2025][sup], [national supplier selection, 2026][nat].
- Comparators: [SimMobility Freight][smf], [SimMobility licence][sm-lic], [SynthFirm][sf], [FRISM][frism].

[fm]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/index.html
[firm]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/firm_synthesis.html
[chan]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/channel_choice.html
[log]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/logistics_formation.html
[ops]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/daily_truck_operation.html
[ext]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/external_trip.html
[evcs]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/freight_model/freight_evcs_optimization.html
[ecom]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/demand_model/ecommerce_choice.html
[odd]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/demand_model/delivery_chooser.html
[dc]: https://polaris.taps.anl.gov/polaris/polaris-linux/theory/demand_model/discrete_choice.html
[par]: https://polaris.taps.anl.gov/polaris/polaris-linux/parameters/scenario.html
[eng]: https://polaris.taps.anl.gov/polaris/polaris-linux/index.html
[lic]: https://polaris.taps.anl.gov/polaris/polaris-linux/getting_started/licenses.html
[rel]: https://polaris.taps.anl.gov/polaris/polaris-linux/releases/index.html
[cyc]: https://polaris.taps.anl.gov/polaris/polaris-linux/development/release_cycle.html
[sfr]: https://polaris.taps.anl.gov/polaris/polaris-studio/freight/index.html
[fdm]: https://polaris.taps.anl.gov/polaris/polaris-studio/freight/datamodel.html
[gs]: https://polaris.taps.anl.gov/polaris/polaris-linux/getting_started/index.html
[vms]: https://vms.taps.anl.gov/tools/polaris/
[vms-rel]: https://vms.taps.anl.gov/announcements/polaris/2025/polaris_2025_12_release/
[studio-ann]: https://vms.taps.anl.gov/announcements/polaris/2024/polaris_studio_release/
[form]: https://license-request-vms.taps.anl.gov/nongovernment/polaris?release=latest&package=Default
[osti]: https://www.osti.gov/biblio/code-142234
[git]: https://git-out.gss.anl.gov/api/v4/groups/polaris/projects?per_page=100&include_subgroups=true
[pypi]: https://pypi.org/pypi/polaris-studio/json
[p2020]: https://www.osti.gov/servlets/purl/1614817
[slides]: https://rosap.ntl.bts.gov/view/dot/66925/dot_66925_DS1.pdf
[mum-abs]: https://matsim.org/conferences/mum2025/abstracts/MUM25_paper_24.pdf
[mum-pres]: https://matsim.org/conferences/mum2025/presentations/anl_polaris.pdf
[big]: https://arxiv.org/pdf/2403.14669
[y2050]: https://arxiv.org/html/2609.00327
[sup]: https://arxiv.org/html/2511.17875
[nat]: https://arxiv.org/html/2612.02654
[smf]: https://ideas.repec.org/a/eee/transe/v141y2020ics1366554520306682.html
[sm-lic]: https://github.com/smart-fm/simmobility-prod
[sf]: https://github.com/LBNL-UCB-STI/SynthFirm
[frism]: https://github.com/NatLabRockies/FRISM
