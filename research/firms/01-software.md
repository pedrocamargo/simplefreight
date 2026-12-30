# Software to synthesise a population of businesses

Checked 2026-12-29. **[read]** = the source, licence or package metadata was opened; **[snippet]** = search extract
only; **[inference]** = my reading, not tested. Nothing was installed or run.

## Answer

**Write our own.** No installable, reusable, region-independent establishment synthesiser was found. Those read are
small: enumerate businesses by industry and size, draw employees within the size class, place them in zones by jobs,
reconcile with zone jobs. The permissively licensed ones are US scripts with little worth copying, and only one of them
adds vehicles.

## Candidates

"Fleet" means vehicles per business. Dates are the last commit.

| Tool | Method | Fleet | Licence | Last | Verdict |
|---|---|---|---|---|---|
| [PopulationSim] | list balancing of seed records to zone controls, LP integerising | no | BSD-3 [read][ps-lic] | 2026-12 | usable only with a seed, see below |
| [synthpop] | IPF and IPU, US Census households and persons | no | BSD-3 [read][sp-lic] | 2021-10 | IPU readable; stale |
| [humanleague] | IPF and quasirandom integer sampling, C++ | no | MIT [read][hl-lic] | 2026-12 | a building block |
| [ipfn] | N-dimensional IPF, Python | no | MIT [read] | 2021-12 | not needed |
| [rFirm] | enumerate, place, scale to zone jobs | no | BSD-3 [read][rf-lic] | 2019-07 | ideas; Python 2.7 |
| [SynthFirm] | enumerate US business counts, place, then trucks | trucks | BSD-3 wording, LBNL [read][sf-lic] | 2025-12 | ideas; config scripts |
| San Diego CVM [synthesiser][sd] | size shares, then integer programme into small zones | no | none [read] | 2026-12 (repo) | design only |
| Chicago [CSVM][csvm] firm step | enumerate US business counts, place, scale | no | none [read] | 2023-03 | design only |
| [rFreight] (CMAP freight model, R) | national firm synthesis for commodity flows | not checked | GPL-3 [read][rfr-lic] | 2021-02 (master) | do not copy |
| [GreenSTEP] firm synthesis (R) | firms from county projections | not checked | GPL-3+ [read] | 2021 | do not copy |
| [MASS-GT] (Python) | draw firm sizes until zone jobs are used up | no | GPL-2.0 [read] | 2026-03 | design only |
| [MATSim small-scale traffic] | spreads jobs over zones by building area; no businesses | no | GPL-2+ [read] | active repo | no synthesiser |
| [SILO] | people's jobs, no firm on the job record | no | GPL-2.0 [read] | 2026-06 | nothing to use |
| [SimMobility] | establishments by IPF in papers | in papers | non-commercial [read][sm-lic] | 2022-03 | no freight code found |
| [POLARIS] | firms and establishments, medium and heavy trucks | yes | custom [read][pol-pypi] | | documentation only |
| [UrbanSim] | adds and removes rows to meet totals; location choice | no | BSD-3 [read] | 2026-09 | forecasting, not creation |
| [PopGen] | household synthesiser | no | Apache-2.0 [read] | 2015 (PyPI) | stale |

## What the closest ones do

**San Diego** ([code][sd], [read]). For each of 12 sectors and each large zone, it builds a pool of businesses from shares
in seven size classes, then assigns them to small zones with the SCIP solver, jobs as capacity, and spreads the
leftover jobs. Output: id, industry, two zone levels, employees, size class. It needs a local spreadsheet of size shares
for every large zone. The binary variables number businesses times small zones, with a 150 s limit per solve and a 4.9%
gap. The seed is fixed, but a wall-clock limit means two machines can differ [inference].

**Chicago CSVM** ([code][csvm-enum], [read]). Enumerates US County Business Patterns counts, draws employees within each
size class with a falling probability, picks a district by industry and size ranking and then a zone by jobs, and scales
to zone jobs. A later year reuses the base list. The CSVM as a whole asks for at least 32 GB of RAM
([README][csvm] [read]).

**rFirm** ([code][rf-code], [read]). Scales each business's employees by zone and sector (model jobs over listed jobs),
rounds, drops those left at zero, and clones random businesses into cells that have jobs but none, using a default of
10 employees where the sector has no average. Output: zone, county, state, industry codes, size class, employees, id.
Built on an old ActivitySim pipeline, with a test file; its README says the preparing R scripts take days.

**SynthFirm** ([firm step][sf-firm], [read]). Repeats each business-count row by its number of establishments, takes
employees per establishment from a national table, scales to zone totals and then to a second job source, and samples a
small zone weighted by jobs. Output: zones, size class, industry, commodity, employees (not whole numbers), id. A code
comment says 8.4 million US firms. A [later step][sf-fleet] gives trucks and fuel types from US fleet tables. Nearly
every column name is US- or freight-specific. No tests seen.

**MASS-GT** ([code][mg-fs], [read]). The simplest, and it needs only jobs by sector and zone and a size distribution by
sector. Two defects to avoid: it reseeds with the size class before drawing employees, so businesses of one closed class
get the same size [inference]; and it drops those with three or fewer employees, losing their jobs.

**POLARIS** (public sources only). Its freight model synthesises firms and establishments with industry, county,
employment, revenue and fleet, using commercial business data as well as public totals [snippet]
([documentation](https://polaris.taps.anl.gov/polaris/theory/freight_model/firm_synthesis.html)). The pages could not
be opened (404 or 403), so algorithm and runtime are unverified. The licence text of `polaris-studio` was not read.

**Papers without code** [snippet]: IPF for [Singapore establishments](https://dspace.mit.edu/handle/1721.1/120111),
with [vehicles assigned by industry, function and size](https://arxiv.org/pdf/2305.07318); IPU without a sample for
[South Holland](https://repository.tudelft.nl/record/uuid:ee1d81aa-9ac2-4aec-9439-59a5c0da90e0), whose author found
zone placement weak; IPU on firms in [Flanders](https://documentserver.uhasselt.be/handle/1942/16228). No public code
was found for FAME ([report](https://rosap.ntl.bts.gov/view/dot/28205/dot_28205_DS1.pdf)), and nothing on firms in
FEATHERS.

## Could PopulationSim do it as it is?

Technically yes, I think [inference, not run]. A business is a "household". Its controls take any expression on the seed
table ([code][ps-setup] [read]), so "businesses of sector s and size c" and "jobs of sector s" (the employee count as the
incidence) can both be zone or district controls. Person controls can be left out, though the pipeline still expects a
persons table.

What is missing for our case:

- **A seed.** It reweights records; public business microdata is rare. We would have to invent one record per sector
  and size, at which point the balancing adds little to plain enumeration.
- **Sizes.** Employees inside a class must be drawn before or after.
- **Exact jobs.** Controls are met by balancing and integerising, with importance weights; zone jobs may not be exact.
- **Placement** below the control geography, and **fleet**: none.
- **Fit as a dependency.** A command-line pipeline with settings files, pulling ortools, numba, pytables, orca and
  `cvxpy[glpk]` ([pyproject][ps-toml] [read]), which installs cvxopt, GPL-3.0-or-later
  ([PyPI](https://pypi.org/project/cvxopt/) [read]). Release 0.10.0 on PyPI allows Python 3.9 to 3.12.
- **Stable scenarios.** Not designed for keeping business number k the same when another zone changes [inference].

It stays a fair choice for a user who has a real sample of establishments. They can run it outside and hand us the table.

## Building blocks

- **humanleague** gives integer tables that match margins exactly. Version 2.5.0 requires Python 3.13; 2.4.3 is the last
  line allowing 3.11 ([PyPI](https://pypi.org/project/humanleague/) [read]). We allow 3.11, and a two-way fit is a few
  lines of NumPy, so I would not add it.
- **Adopt:** nothing. **Adapt:** nothing by copying; if anything is copied from rFirm or SynthFirm, keep their notices.
  GPL code and code without a licence stay design references only.

## Recommendation

Write a small module, NumPy only [inference: no compiled code or solver is needed at city scale].

1. **Take any establishment table** (`id, zone, sector, employees`, optional vehicles by class). A user with a business
   register skips synthesis.
2. **Low data:** jobs by zone and sector, plus a size distribution by sector. For business number k of a zone and sector,
   a keyed draw gives size class and employees, until the jobs are used; the last one is trimmed. Growth then only adds
   businesses or changes the last one, matching how vehicle-days are numbered.
3. **With business counts** by district, sector and size: enumerate exactly those, draw employees in the class, place in
   zones by jobs, then scale to zone jobs. Say which total wins when they disagree, and report the gap.
4. **Fleet:** vehicles by class drawn from a user table by sector and size. No tool gives a source usable outside the US.
5. **Check** counts and jobs by sector, size and zone against the inputs.

A synthetic business adds no information beyond these inputs. [design.md](../design.md) leaves establishments out; they
are worth adding when rates or fleets vary with size, or a survey is by business.

## Search limits

GitHub repository and code searches (mostly English), PyPI probed by likely names (no keyword search API), web search.
BEAM itself was not opened. popgen's source and university or agency sites outside GitHub were not examined. Speed and
memory were not measured for anything, and only the figures quoted above were seen.

[PopulationSim]: https://github.com/ActivitySim/populationsim
[ps-lic]: https://github.com/ActivitySim/populationsim/blob/master/LICENSE.txt
[ps-setup]: https://github.com/ActivitySim/populationsim/blob/master/populationsim/steps/setup_data_structures.py
[ps-toml]: https://github.com/ActivitySim/populationsim/blob/master/pyproject.toml
[synthpop]: https://github.com/UDST/synthpop
[sp-lic]: https://github.com/UDST/synthpop/blob/develop/LICENSE.txt
[humanleague]: https://github.com/virgesmith/humanleague
[hl-lic]: https://github.com/virgesmith/humanleague/blob/main/LICENSE.md
[ipfn]: https://github.com/Dirguis/ipfn
[rFirm]: https://github.com/RSGInc/rFirm
[rf-lic]: https://github.com/RSGInc/rFirm/blob/master/LICENSE.txt
[rf-code]: https://github.com/RSGInc/rFirm/blob/master/rFirm/steps/firm_synthesis.py
[SynthFirm]: https://github.com/LBNL-UCB-STI/SynthFirm
[sf-lic]: https://github.com/LBNL-UCB-STI/SynthFirm/blob/main/license.txt
[sf-firm]: https://github.com/LBNL-UCB-STI/SynthFirm/blob/main/utils/Step1_Firm_Generation.py
[sf-fleet]: https://github.com/LBNL-UCB-STI/SynthFirm/blob/main/utils/step11_firm_fleet_generation.py
[sd]: https://github.com/SANDAG/ABM/blob/main/src/main/python/MGRAEmpByEstSize2.py
[csvm]: https://github.com/CMAP-REPOS/cmap_csvm
[csvm-enum]: https://github.com/CMAP-REPOS/cmap_csvm/blob/master/lib/scripts/firm_sim_enumerate.R
[rFreight]: https://github.com/CMAP-REPOS/cmap_freight_model/tree/master/rFreight
[rfr-lic]: https://github.com/CMAP-REPOS/cmap_freight_model/blob/master/rFreight/DESCRIPTION
[GreenSTEP]: https://github.com/RSGInc/FHWA_EERPATv4/blob/master/scripts/GreenSTEP_Firm_Synthesis.r
[MASS-GT]: https://github.com/mass-gt/tfs-harmony
[mg-fs]: https://github.com/mass-gt/tfs-harmony/blob/main/src/calculation/fs/module_fs.py
[MATSim small-scale traffic]: https://github.com/matsim-org/matsim-libs/tree/main/contribs/small-scale-traffic-generation
[SILO]: https://github.com/msmobility/silo
[SimMobility]: https://github.com/smart-fm/simmobility-prod
[sm-lic]: https://github.com/smart-fm/simmobility-prod/blob/master/license.txt
[POLARIS]: https://polaris.taps.anl.gov/polaris/theory/freight_model/index.html
[pol-pypi]: https://pypi.org/project/polaris-studio/
[UrbanSim]: https://github.com/UDST/urbansim/blob/main/urbansim/models/transition.py
[PopGen]: https://pypi.org/project/popgen/
