# Estimated European urban commercial vehicle models with published parameters (2026-12-28)

[read] = I saw it in the source; [extract] = search result or summary only.

## Findings

1. **The Swiss federal light commercial vehicle (LCV) model is the one usable find.** The complete estimated
   parameters are public as CSV files and in the technical report. It covers trades, service and goods vans of firms,
   with no licence file or statement [read].
2. **For trucks, the only full coefficient tables found are Thoen et al. (2020)**: shipment-based tour ending for
   Dutch trucks over 2 t capacity. No trades or service vans.
3. **MASS-GT's code is open but its parameter files are not in the repository** (`Params_EndTourFirst.csv`,
   `Params_DistanceDecay_SER`, `Params_PA_SERVICE.csv`, `Params_TOD.csv` are only named in the documentation) [read].
   The documentation gives only service and construction van time-of-day shares 0.151 morning, 0.683 rest of day,
   0.166 afternoon (Table 3-2, p. 21) [read].
4. **No European source found gives van start hours by trade, share of tours from home, or minutes at a stop** as
   estimated parameters. The Swiss model has none [read].

## Swiss LCV model (ARE): what transfers

Data: 2013 Swiss LCV survey; 3,874 vans with trip detail, 1.2% of the fleet [read]. Segments by owner's industry:
C manufacturing, F construction, G trade, H(49-52) transport, N administrative and support, Other, Private.

- **Need 1.** Vans per full-time job by NOGA section (`VehicleGeneration.csv`, report Table 4): A .038, B .138,
  C .063, D .172, E .158, F .380, G .073, H49-52 .088, I .012. Share active on a weekday .59 (C), .63 (F), .59 (G),
  .63 (H), .61 (N), .61 (Other). Tours per active van 1.58, 1.43, 1.43, 1.30, 1.69, 1.75 (Table 5).
- **Need 3.** End-tour logit by segment (`EndTour.csv`, Table 7): constant, dummy for two stops, log(stops),
  generalised cost back to base. 2.24 trips per tour observed. N = 538 to 1,032 per segment; rho-square 0.08 to 0.15.
- **Need 4.** Next-stop logit (`NextStopLocation.csv`, Table 6): land-use constants (low density, residential,
  intermediate, employment node = 0), same postcode, piecewise-linear generalised cost with a break at 50 CHF, extra
  first-trip term, size = log(population + g x jobs). Example, construction: cost -9.07 per 100 CHF, +4.29 above
  50 CHF, g = 0.84. N about 560 to 1,220; rho-square 0.26 to 0.37.
- **Need 5 (parcels).** 0.0703 parcels per person and 0.0398 per job per day, 1.18 delivery attempts, 160 parcels per
  van, 8 h maximum tour [read, parameter CSVs].

Transfer cautions:
- Cost is money, not minutes. The report gives 0.5553 CHF/km and "0.4890 CHF/h" (2016; the hourly figure looks
  like a misprint, check the code before converting).
- No "from the day's end point" term.
- One size term over all jobs, not by industry.
- Simulated km fall short of the survey; trips are scaled by 1.12 to 1.44 by segment.

Licence: **none stated**, so reuse of the files is not granted. The coefficient tables are openly published in the
report (pp. 15-21). Whether shipping them as defaults is allowed was not established. The repository's README also
points to calibrated 2023 national matrices on Zenodo, record licence `cc-by-4.0`
(https://creativecommons.org/licenses/by/4.0/) [read, API metadata];

## Sources

| Source | Place, year | Unit, sample | Vehicles; service in? | Needs fed | Access; licence |
|---|---|---|---|---|---|
| Swiss LCV model (ARE) | CH; survey 2013, report 2024 | vehicle-day, 3,874 vans | vans; yes | 1, 3, 4; 5 parcels | direct; none stated |
| Thoen et al. 2020, TR-E 140 | NL; CBS 2013-15 | 515,810 shipments | trucks; no | 3 (Tables 5-6, later selection model) | open repository copy; "© 2020 Elsevier Ltd. All rights reserved." |
| MASS-GT / HARMONY code | NL | - | vans, parcels, trucks; yes | TOD shares only | code GPL-2.0; inputs on request |
| Nadi et al. 2023 ([arXiv](https://arxiv.org/pdf/2311.15287)) | NL | tour data | trucks; no | 2 (decision-tree rules, not logit) | direct; licence not seen |
| Comi, Nuzzolo et al. (Rome) | IT; surveys to 2008 | over 500 drivers [extract] | goods only | 3, 4 possibly | tables not reached (403, unfollowable redirect) |
| FRETURB | FR; ETMV 1990s-2010s | premises movements | van, rigid, artic; goods only | 1 partly: 4-6 movements per job per week for big generators, 0.2-0.3 offices [extract, DREAL note] | software paid; full rate tables not found |

No usable parameters: WIVER/VISEVA-W and the `wiver` package (none shipped, see note 03); Munich
MITO freight (commodity flows and parcels; no parameter table found) [extract]; logiTopp (parcels; no parameters
found) [extract]; UK (DfT think piece says van modelling lags, no rates); Norway and Denmark (no van tour model
found); MATSim Hamburg (scenario CC BY-NC, commercial demand from a city authority) [extract].

## Not established

- Any licence or written permission for the Swiss files; ARE's site terms (the page I tried gave 404).
- Whether the Rome or FRETURB reports print full tables (HAL reports of 2000, 2001 and 2005 are the leads, unopened).
- HARMONY deliverable "Applications of the freight tactical simulator" (listed on CORDIS), unopened.
- Separate Zurich, Bern or Swiss KEP city models: nothing found. Spain, Belgium, Sweden, Austria: nothing found.

Outside my area: Balbontin et al. (2023), Sydney LCV destination choice by stop [extract].

## Links

- https://github.com/AREschweiz/LCV_model (report, `parameters/`)
- https://doi.org/10.5281/zenodo.15755932
- https://www.are.admin.ch/dam/de/sd-web/cDsqyav-c0qV/lcv-model.pdf
- https://doi.org/10.1016/j.tre.2020.101989 and
  https://repository.tudelft.nl/record/uuid:31c9e57f-d763-40c8-bb35-baa792943835
- https://github.com/mass-gt/tfs-harmony (`docs/Documentation MASS GT v3.pdf`)
