# Should we build simplefreight?

28 December 2026. Based on 14 research notes in this folder, our own city models and QFM. Nothing
third-party was run: judgements about other tools come from reading their code and documents.

## Answer

**Yes, but narrow, and in stages.**

- Nothing ready does this. I found no maintained, installable package that micro-simulates tours of vans and trucks for
  an arbitrary city.
- The case for building is what it can represent, speed and repeatability. It is **not** proven accuracy: no fair test
  was found showing that tour-based models forecast better than trip-based ones.
- The main risk is parameters, not code.

## What exists

| Tool | What it is | Why it isn't enough |
| --- | --- | --- |
| [San Diego's model](https://github.com/SANDAG/ABM/tree/main/src/asim-cvm) (ActivitySim) | Closest match: micro-simulated routes, light to heavy vehicles | No licence, not a package, tied to local survey and resident model; 40 min on 12 processes |
| [Chicago's model](https://github.com/CMAP-REPOS/cmap_csvm) (R) | Goods and service tours, all classes | No licence, US data, last commit March 2023 |
| [wiver](https://github.com/MaxBo/Wiver) (PyPI) | Tour-based matrices by sector, class and period | Aggregate, no parameters, GPL-3.0, one developer |
| [Swiss federal van model](https://github.com/AREschweiz/LCV_model) | Small micro-simulated tour model in Python | No licence, light vehicles only, no time of day, sequential random draws |
| [MATSim generator](https://github.com/matsim-org/matsim-libs/tree/main/contribs/small-scale-traffic-generation) | Commercial traffic from open data | German rates in the code; about 5 days for one Berlin-Brandenburg build |
| [MASS-GT](https://github.com/mass-gt/tfs-harmony) | Parcels, vans, truck tours | Truck tours need a commodity matrix; Dutch data on request |
| POLARIS/CRISTAL | Full freight simulation | Commodity-based, licensed engine, no vans or utes |
| PTV Visum add-on | Commercial product | Aggregate matrices, no individual tours |

## For and against

**For**

- Light commercial vehicles are the gap everywhere. They drive 23% of Australian vehicle km (2023-24) and 15% of
  British urban km (2025). National guidance here calls them the "weakest link".
- The rates we borrow don't transfer. The 1996 manual needed factors of 0.94 in Toowoomba, 0.57 and 0.96 in Hobart, and
  0.23 to 0.82 in Chicago.
- Hobart matches its 2021 truck counts (1.02) but carries only 82% of those counted in 2025.
- Low noise between scenarios is unclaimed: no tool read combines keyed draws or explicit error terms with tours of all
  commercial vehicles.

**Against**

- Today's step is a strong baseline. With one factor, Hobart reaches R² 0.89 and 38% RMSE for heavy vehicles.
- Most strategic questions (roads, truck bans, pavement, noise, simple tolls) need good matrices by class and period,
  not tours. Tours matter for daily charges, zero-emission zones, depot charging and land use that changes tour length.
- 64% of British vans make one stop and return to base, so tours are short for most of the fleet.
- Traffic counts can't separate vans from cars, so light vehicles need another control total.
- Few tenders for a stand-alone commercial vehicle model were found, although the search tools covered them poorly.

## What to build

The unit is a **vehicle-day** that starts at an establishment, with no commodities anywhere.

1. **Establishments** drawn from jobs by zone and industry and a size distribution, with ids that stay fixed between
   scenarios.
2. **Vehicle-days** by establishment, then class, purpose and start time.
3. **Tours of two kinds.** Trades and services: few stops, chosen one at a time, free to end elsewhere (a third of San
   Diego's vehicle-days do). Goods delivery: stops chosen first, then sequenced by the QFM tour builder.
4. **Matrices** by class and period, plus the list of tours.
5. **Calibration** to truck counts by class and period, and to a vehicle-km total for light vehicles.
6. **A rates-and-gravity mode** kept as the baseline, and as the fallback where data is poorest.

Vehicle classes are set by the user. Brazil needs delivery motorcycles as a class.

**Outside:** commodity flows, external and through trucks, kerb space, micro-hubs and route optimisation. Commuting and
private use of vans stay in simpletour: they are 37-44% of light commercial km in Melbourne and Brisbane, so the
boundary has to be explicit.

## What we already have

- **QFM's tour builder** (`qfm/submodels/truck_tour`), which the owner confirms we can reuse. It has a bug to fix first:
  see [design.md](design.md). It is parallel, uses no random draws, and came within 1% of a TSP solver on 590,000
  tours. It took 3 minutes for 60 matrices of an 11,000-zone model.
  - It forms closed delivery tours from an origin's demand, so it suits goods delivery and not trades vans.
  - Its input must be depot-to-stop demand. Our gravity matrices hold vehicle trips, which already include the legs
    between stops and back to base, so feeding them in would count those legs twice.
  - It returns fractional tours, and its maximum stops and routed share were borrowed, not observed.
- **QFM's matrix rounding**, once its random draws are keyed. The rest of QFM is mostly commodity-based.
- **simpletour's** keyed draws, explicit error terms, destination choice and calibration approach. Its stop step places
  about 7.6 million stops among 4,000 zones in 6 seconds on the 24-core benchmark machine. San Diego's whole model makes
  1.2 million trips, so a run in seconds is realistic (an estimate, not a test).
- **Three working city models** to test in: Toowoomba, Hobart and Chicago.

## Data

| Input | Australia | United States | Brazil |
| --- | --- | --- | --- |
| Jobs by zone and industry | Census 2021 by destination zone | LODES, by census block | RAIS, by postcode |
| Establishments | Business counts by SA2 | County Business Patterns | CNPJ joined to CNEFE addresses |
| Vehicle fleet | Registrations by postcode | State registrations, VIUS 2021 | Senatran, by municipality |
| Truck counts | Queensland and NSW open | Federal and state, 13 classes | Federal and São Paulo state roads |
| What vehicles do in a day | **None open** | San Diego and Texas reports | **None open** |

A tour model is plausibly better than rates and gravity with a survey, GPS tours, or counts plus a business register.
With only jobs and a few counts the evidence is slight, and with only population and points of interest there is none.
The package should state how much of a result rests on borrowed defaults.

## Where default parameters could come from

1. **[German KiD vehicle diaries](https://www.kba.de/DE/Statistik/Forschungsdatenzentrum/Datenangebot/Kraftfahrzeugverkehr_in_Deutschland/kraftfahrzeugverkehr_in_deutschland_node.html).**
   The 2002 and 2010 public use files are a free download, so we could estimate our own. They are old and German. The
   terms look open to commercial use with attribution, but the download page still has to confirm it. They describe a
   vehicle's day, not how many vehicle-days a business makes.
2. **San Diego's published coefficients** (2022: 2,697 establishment responses, 1,751 vehicle diaries). They also cover
   vehicle-days per business. They need SANDAG's permission, which won't be requested.
3. **US generation rates (NCFRP 37).** No vehicle classes, and free reuse only for teaching and non-profit work.

Details are in the [parameter note](14-parameter-sources.md).

Published surveys range from 1.5 to 8.1 trips per vehicle a day, so defaults need ranges, not single values.

## Plan

The owner decided on 28 December 2026 to focus on the software only: no request to SANDAG, and no borrowed parameters
shipped. [design.md](design.md) has the design and the order of work, and replaces "What to build" above where they
differ.

The Hobart accuracy test waits until there are parameters to test.

## Not established

- Whether any borrowed tour model beats borrowed rates in a city without a survey. We know of no such test.
- Why Hobart falls short of the 2025 truck counts. The cause may not be the commercial vehicle step.
- Whether SANDAG would license its code. If it did, extending it would deserve a second look.
- Methods inside several government models, whose documents were closed to automated reading or on request only. The ABS
  site was offline during this work.
