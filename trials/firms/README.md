# Synthetic firms: what the theory and the tools give

Tests of 29 December 2026 on real firms. In the first table, every method gets the number of firms and of jobs by zone and
industry, and the firms and jobs by industry and size band of the whole area. Its firms are then compared with the real ones.

| Area | Source | Firms | Zones |
| --- | --- | --- | --- |
| São Paulo's ABC, 7 municipalities | RAIS, exact jobs | 42,160 | 495 |
| Rhône, around Lyon | Sirene, middles of bands as jobs | 54,663 | 756 |
| Greater São Paulo | RAIS, exact jobs | 368,327 | 3,923 |

## Results

Error of the trips by zone and industry, with the trips of a firm as its jobs to the power 0.5 and each industry's total set
to the true one, as calibration does:

| Method | ABC | Rhône | Time, ABC | Jobs of each zone |
| --- | --- | --- | --- | --- |
| A rate per job, no firms | 41% | 45% | | |
| A rate per firm, no firms | 23% | 27% | | |
| Root of firms x jobs, no firms | 10% | 10% | | |
| simpletour's synthesizer, unmodified | 10% | 10% | 17 s | exact |
| PopulationSim 0.10.0, unmodified | 9% | 9% | 54 s | 5% short in all |
| `direct.py`, the prototype of the package's | 6% | 6% | 1 s | exact |

- **simpletour:** a firm is a household and a job is a person, one run for each industry. Sizes above about 100 jobs can't be
  listed (it fails at 140, since `exp` overflows), so large firms are wrong: 1,404 of 100 or more jobs in ABC instead of 792.
- **PopulationSim:** it needs firms to start from. A 5% sample of the real ones was no better than invented ones, up to five
  sizes a band. Rhône took 4 minutes. Greater São Paulo was stopped after 8. Other runs shared the computer.
- **Prototype:** Greater São Paulo takes 18 s, with an error of 6%.
- **Low noise:** 20% more jobs in one industry of one zone change 34 of 4,120 zone-industries in the prototype and 45 of
  3,924 in PopulationSim.
- **Both tools need the number of firms of every zone**, which the US and Australia publish only for larger areas.

## The package's synthesizer, with less and less data

`python completeness.py abc|region|lyon` makes the firms again with `simplefreight.synthesis`, and measures the same error.
Another country is the Rhône for São Paulo and São Paulo for the Rhône, all industries together. Areas are the districts of
São Paulo (7 in ABC, 29 in all), and 277 communes in the Rhône. One draw each.

| Data | ABC | Greater São Paulo | Rhône |
| --- | --- | --- | --- |
| *Rate per job, no firms* | 41% | 46% | 45% |
| *Rate per job of each area, no firms* | 38% | 40% | 28% |
| All firms, jobs in bands | 5% | 5% | 5% |
| Jobs and firms by zone, sizes of the region | 5% | 6% | 6% |
| The same, four size bands | 6% | 7% | 7% |
| The same, sizes of another country | 8% | 8% | 9% |
| Jobs by zone, firms by size and area, all firms of 250 jobs or more | 23% | 23% | 18% |
| Firms by zone, no jobs | 26% | 27% | 30% |
| Jobs by zone, firms by size and area | 33% | 34% | 23% |
| Jobs by zone, firms by area, sizes of another country | 36% | 40% | 27% |
| Jobs by zone, firms by size of the region | 35% | 39% | 39% |
| Jobs by zone, sizes of another country | 43% | 44% | 42% |
| Jobs by area, shared by all jobs of a zone | 69% | 65% | 47% |
| Jobs of the region, shared by all jobs of a zone | 72% | 73% | 71% |
| Jobs of the region, shared by population | 104% | 109% | |
| *Rate per job, jobs shared by population* | 104% | 110% | |

- **The number of firms by zone is what matters.** With it, the sizes may come from another country.
- **Without it, synthetic firms add little to a rate per job**, unless the areas are small, as communes are.
- **Part of the error is the draw.** The mean of five draws takes firms by area from 33% to 26% in ABC and from 23% to 18% in
  the Rhône, and firms by zone only from 5.3% to 5.2%.
- **Time:** 1 s or less for ABC and the Rhône, 7 s for greater São Paulo with firms by zone, 0.5 s without.
- **Sizes within a band:** a lognormal fitted to the bands gives the mean size of an industry within 4% with nine bands, and
  7% with Australia's bands. Sizes spread evenly within the bands miss by 32% and 85%.
- **Tilting by a power of the size**, which keeps a lognormal, fits worse than the exponential of least relative entropy: 6.8%
  against 5.3% in ABC and 7.2% against 6.4% in the Rhône, with jobs and firms by zone.

## Toowoomba: no better truck volumes

`toowoomba.py` makes the firms of the 0.7 model from its jobs by zone and industry (Census 2021) and the sizes of the Rhône's
firms: about 6,600 firms for 63,000 jobs. The trips of each industry's jobs then go to its firms by their jobs to a power, the
industry's total kept, through the model's own gravity step and the routes of its final run. Those fixed routes give 0.992 of
the trucks that the run assigned, with a correlation of 1.000. Each of the 34 counts is left out in turn:

| Trips by zone, mean of ten draws of firms | Rigid, RMSE a day | Articulated, RMSE a day |
| --- | --- | --- |
| A rate per job, the model's | 333 | 123 |
| Jobs of each firm to the power 0.75 | 341 (-2% to +6%) | 124 (0% to +1%) |
| Power 0.5 | 348 (-5% to +12%) | 124 (-1% to +2%) |
| Power 0.25 | 354 (-7% to +17%) | 124 (-1% to +3%) |
| The same trips for every firm | 358 (-9% to +20%) | 124 (-1% to +3%) |

In brackets, the 90% range of the change over the sites. None is told apart from the model's rates.

**The Australian business counts would not change this**, so they were not downloaded. `toowoomba.py power` gives each industry
its own trips per job in each of the 13 areas (SA2), as different as between communes of the Rhône (0.37 in logs). In 100
draws, the error of rigid trucks stays between 328 and 340 (5% to 95%), and that of articulated trucks between 123 and 124.
External trucks are 47% of the model's rigid trucks at the counts and 86% of the articulated ones, and about 40% of the
trips inside the study area come from households and jobs of unknown industry, which firms don't change.

## Theory

- **Making the firms:** the sizes of a zone are those nearest to the region's, in relative entropy, that give the zone its
  firms and its jobs. simpletour does the same for persons per household.
- **Why the sizes of an industry can be borrowed from its region:** establishment sizes have a stable, skewed form, better
  described by a lognormal than by a Pareto, with parameters that differ by sector
  ([Kondo, Lewis and Stella 2018](https://www.federalreserve.gov/econres/feds/files/2018075pap.pdf)).
- **Why size matters for trips:** the best shipment grows with the square root of the yearly flow (the economic order
  quantity), and so do the shipments a year. A test on French shipments confirms it
  ([Combes 2012](https://enpc.hal.science/hal-00738067v1), abstract only).
- **No theory or study shows that synthetic firms make truck counts fit better.** Firm size gained 1% to 3% in São Paulo
  (`../sao_paulo/README.md`), and nothing in Toowoomba.

## Segments

| Segment | Evidence | In the package |
| --- | --- | --- |
| Business type and size | Bordeaux, 1,500 establishments: 37 classes, mainly by activity, explain 30% of the variance of deliveries and pick-ups, 72 by activity and size 55% ([Patier and Routhier 2009](https://cst.episciences.org/12078/pdf)) | yes |
| Premises: shop, plant, warehouse, office | Bordeaux's classes use them to separate warehouses and offices | through finer business types |
| Without employees | Left out of the US counts and of Brazil's formal establishments | as a size of its own |
| Density around the firm | Helps the truck counts more than size in São Paulo | in the zone, not the firm |
| Turnover, floor area, age | Turnover matters in Bordeaux; floor area and age are mixed | no, seldom published |

## Data

| Country | Firms | Jobs by zone | Work left |
| --- | --- | --- | --- |
| France | Sirene: every establishment, with activity, band and address | the same | sizes within the bands |
| Brazil | RAIS: every formal establishment, with activity, jobs and postcode; no licence stated | the same | zones from postcodes |
| US | ZIP code by industry by nine sizes (CBP) | LODES, blocks by 20 sectors | place the firms of a ZIP code |
| Australia | SA2 by division by five sizes; a chain counts once | Census, destination zones, through TableBuilder | place the firms of an SA2 |

## Files

`completeness.py` the package at each level of data, `prep.py` the real firms, `direct.py` the first prototype, `placed.py` and
`area.py` its counts by larger area, `simpletour_run.py`
and `populationsim_run.py` the two tools, `toowoomba.py` the truck volumes there, `score.py` and `fair.py` the comparison, `stable.py` and `populationsim_stable.py`
the noise. They read the Lyon model and `../sao_paulo/work`.
