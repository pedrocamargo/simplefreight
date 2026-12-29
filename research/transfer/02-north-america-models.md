# US and Canadian tour-based commercial vehicle models: published parameters (2026-12-28)

## Findings

1. **The only full coefficient tables I could read are Chicago's CSVM final report** (Malatest and RSG, January 2023) [read]. It prints them as Figures 44-68, report pp. 45-64.
2. **No model I could open gives all six needs openly.** CSVM has the most, but has no "go on or go back" logit and no next-stop logit. Tours come from clustering zone-level stops, a tour type logit and a travelling salesman ordering [read].
3. **The Calgary/Edmonton family has the right structure** (next stop purpose including return, then location, then duration), but I saw no coefficient table for it anywhere. That covers Calgary, Edmonton, Ohio, Toronto and California.
4. **No licence found on any of it.** Publishing a table is not a licence.

## Chicago CSVM: what is where

Coefficients were transferred from SEMCOG (Detroit), estimated on SEMCOG's 2017 survey (2,848 establishment responses; 1,959 truck diary responses, 1,769 trucks, 10,456 stops), then re-estimated (hurdle and logit) and calibrated with a 2021-22 CMAP survey (207 employers, 35 drivers) and GPS data [read].

| Need | Figure (report page) | Content |
|---|---|---|
| 1 tours | 44 (p. 46), 48-51 (pp. 49-50) | Activity shares by industry; hurdle-count of goods and service **stops** per establishment and destination zone, residential and non-residential. Not tours per job |
| 2 start time | 65 (pp. 61-63) | Arrival time at first stop, 30-minute bins. Home start: only tour-base typology (charts 62-64) |
| 3 go on | none | Only single-stop share (chart 61) |
| 4 next stop | 48-51; 67-68 (pp. 63-64) | Stop location enters through distance/time and zone jobs and households in the stop model; separate logit for breaks, fuel and other stops |
| 5 delivery | 60 (p. 58) | Tour type logit only. No stops-per-depot or maximum stops |
| 6 minutes | 57 (p. 55) | Duration-bin logit by vehicle and activity |
| vehicle | 55 (p. 53) | Light, medium, heavy logit |

Cautions:
- **Figure 51 (service count) repeats Figure 49 (goods count) value for value.** The repository's service estimation output (not split by land use) differs, so the report table looks like a paste error [read].
- Figure 44 has blank and unlabelled cells in the extracted text.
- Calibrated values, not estimates with standard errors. Estimation outputs with standard errors are in `dev/Estimation/.../*.txt` in the repository [read].

## Sources

| Source | Vehicles, survey | Parameters open? | Access and licence |
|---|---|---|---|
| [CMAP CSVM report](https://cmap.illinois.gov/wp-content/uploads/CMAP_CSVM_Final-Report.pdf) | Light to heavy, goods and service; above | Yes, Figures 44-68 | Direct. No notice seen in the report. [Site terms](https://cmap.illinois.gov/about/terms-and-conditions) [read]: "Materials published on this website are © Chicago Metropolitan Agency for Planning, unless otherwise noted." |
| [cmap_csvm repository](https://github.com/CMAP-REPOS/cmap_csvm) | Same | `lib/data/*.RDS` (not opened) | Public; GitHub reports no licence [read] |
| [SEMCOG_ActSim `CVM`](https://github.com/SEMCOG/SEMCOG_ActSim/tree/main/CVM) | Parent model | `CVM/data/cv_*.RDS` (not opened) | Public; no licence, all rights reserved (earlier note) |
| Calgary: [Hunt and Stefan 2007](https://econpapers.repec.org/RePEc:eee:transb:v:41:y:2007:i:9:p:981-1013), TR-B 41(9) 981-1013 | Light to heavy, goods and service; 2001 survey, about 37,000 tours, 185,000 trips [extract] | Not seen | Paywalled |
| [Stefan 2012 thesis](https://prism.ucalgary.ca/handle/1880/105794) | Calgary | Probably the fullest [inference]; not seen | Repository returned 403 |
| California SDCVM (HBA Specto) | Calgary/Edmonton model adapted; four vehicle classes [read: [slides](https://iff.scag.ca.gov/sites/default/files/2024-05/mtf102319_modelingcommercialvehiclesinalberta.pdf), [Caltrans report](https://dot.ca.gov/-/media/dot-media/programs/research-innovation-system-information/documents/f0017157-ca16-2874-finalreport.pdf)] | No coefficients found | Not found |
| Ohio: [dynamic choice model, 2007](https://journals.sagepub.com/doi/10.3141/2003-03) | Establishment survey; next stop depends on elapsed time and time of day [extract] | Paper reports estimation results [extract] | Restricted |
| Toronto/GTHA: [Ferguson et al. 2012](https://econpapers.repec.org/RePEc:eee:jotrge:v:24:y:2012:i:c:p:358-369) | Calgary transfer [extract] | Not seen | Paywalled |
| [Portland](https://rosap.ntl.bts.gov/view/dot/38451/dot_38451_DS1.pdf) and Arizona C20 fact sheets | Truck and service tour models | No: two-page summaries [read] | Direct |
| [RSG pcvmodr](https://github.com/RSGInc/pcvmodr) (Oregon SWIM) | Trip-based portable CV model | No tour parameters seen | `License: None` [read] |

San Diego (already known) remains the other published set. rFreight is the R library under CMAP and SEMCOG; the copy in `cmap_freight_model` declares GPL-3 (earlier note).

## Not established

- Coefficient tables for Calgary, Edmonton, Ohio, Toronto, California; whether the Stefan thesis prints them.
- Final reports with tables for Baltimore, Phoenix/MAG, Wisconsin, Florida, Piedmont Triad. FHWA, rosap, TRB and TAC fetches partly failed (500, refused, timeout, certificate mismatch). So no public domain statement was read.
- Nothing found on estimated parameters for Montreal, Houston, Charlotte, Atlanta, Delaware Valley or SCAG.
- The SEMCOG CVS report's own licence.

## Leads outside this area

- A RPI "service trip attraction and duration" presentation turned up (rates and minutes at stops).
