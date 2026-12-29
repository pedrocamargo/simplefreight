# Urban commercial vehicle practice and open data: Australia, New Zealand, Latin America, South Africa

Research date 2026-12-28. Brazil is covered by another note. Each link is tagged **read** (source opened) or
**snippet** (search result only). **[memory]** and **[inference]** mark what no source here states.

## Findings

1. **Nothing to adopt came out of this practice review.** Australian state models that have documentation are mostly
   trip-based, government or consultancy owned, and not published as software. Perth is building a tour-based commercial
   vehicle model inside its new strategic model, planned for mid-2027 ([read][ptm]). I found no public code for it: the
   project's GitHub organisation holds only a profile repository ([read][ptmgh]).
2. **Light commercial vehicles are the hole.** The national freight guideline calls them the "weakest link"
   ([snippet][atap9]). The Brisbane strategic model (BSTM-MM), in a study released in 2021, has commercial vehicle
   matrices for Austroads classes 3–5 and 6–12 only ([read][bstm]), so vans and utes sit inside private demand
   **[inference]**. Wellington and Christchurch model medium and heavy vehicles as the commercial class
   ([snippet][wtsm], [read][ccvm]).
3. **Australia has good inputs for generation and almost nothing to estimate or validate behaviour.** Jobs by industry
   and zone, business counts, registrations and heavy vehicle counts are open. I found no open urban commercial vehicle
   survey microdata, GPS traces or truck origin–destination table.
4. **The main government vehicle use survey ended in June 2020** ([snippet][smvu]). Urban establishment surveys are
   rare: Perth's previous one was in 1996, then 2021 ([read][ptm]).
5. **Data-poor practice elsewhere** rests on establishment trip rates, cordon or roadside surveys, and scaling to
   counts. Only South Africa (private GPS) has a long line of tour-based work from passive data.

Against building: Perth shows a state agency can commission its own, VLC's Zenith covers commercial vehicles under
licence ([snippet][zenith]), and a city with a state model may just take its truck matrices. None of these gives a small
city an open, micro-simulated, tour-based tool.

## Australian practice

| Area (model) | Commercial vehicle method | Data and known weaknesses | Source |
|---|---|---|---|
| Sydney (Freight Movement Model, with STM) | Commodity flows for heavy trucks; a separate Light Commercial Vehicle Model, truck-trip type | LCV sub-model reworked March 2020; its documents are on request | [snippet][atap9], [snippet][fbg] |
| Melbourne (Freight Movement Model in VITM) | Commodity-based, rigid and articulated; separate port module for high productivity vehicles | Commodity-based; no tour part found | [snippet][atap9] |
| Brisbane (BSTM-MM) | Separate commercial matrices, no mode choice, medium and heavy | 2004 base; 2016 checks poor; matrix estimation needed | [read][bstm] |
| Perth today (STEM, ROM24) | STEM: three-step trip-based LCV and HCV; ROM24: adapted Melbourne freight model | STEM calibrated on a 1996 survey, updated 2010 | [snippet][atap9] |
| Perth Transport Model (due mid-2027) | Tour-based; LCV, rigid, articulated; container class under consideration | 2021 survey and base year | [read][ptm] |
| Adelaide (MASTEM, then SAM from 2022) | SAM: a light business sub-model giving light and heavy origin–destination trips | Census, vehicle census, road freight survey; 2016 base | [snippet][sam] |
| Canberra (CSTM) | Old model had no commercial vehicle model; CSTM2 adds freight | Method not found | [snippet][atap9], [snippet][act] |
| Hobart (GHUTDM), regional cities | Not found | A Hobart study uses GHUTDM with no freight description | [snippet][hob] |

Details that matter for design:

- The BSTM study let matrix estimation move truck cells by 0.05 to 100 times the prior, and truck trip ends by 0.1 to
  10 times ([read][bstm]). With bounds that wide, the counts can override the demand model **[inference]**. For its
  2021 forecast base case, commercial (medium and heavy) vehicles are 209,000 of about 5.4 million daily vehicle trips
  and 8.2% of vehicle kilometres (5.94 of 72.31 million; my division) ([read][bstm]).
- Perth's survey was two-phase: face-to-face establishment interviews for trip generation, then 7-day GPS units in
  vehicles of those businesses; paper diaries were too poor to use ([read][trs], July 2025).
- Adelaide's recalibration left the freight sub-model out for lack of suitable freight data ([snippet][imove]).
- Sydney household travel survey data for 2007–2014 has been used to build light commercial vehicle tours and fit
  destination choice by stop count ([read][balb], abstract; [snippet][balbsd] for the data). Household travel surveys
  may therefore be an underused source of light vehicle tour parameters **[inference]**.

**Guidelines.** ATAP T9 (August 2021) covers light commercial vehicle and tour-based models, says the common Australian
form is trip-based, and recommends tour-based where the data exists; it also warns of double counting between person and
freight models ([snippet][atap9]; the site refused automated reading). Austroads published an Urban Freight Scoping
Study (AP-R764-26) on 1 July 2026; it finds data and planning inconsistent and proposes a measurement framework, not a
model ([snippet][usfs]). No newer state modelling guideline with commercial vehicle method was found.

## New Zealand

- Auckland (Macro Strategic Model): four-step, with medium and heavy commercial vehicles as a class and apparently one
  commercial purpose ([snippet][akl]). The method note was not found.
- Wellington (WTSM 2013): medium and heavy model built from observed matrices; forecast growth set from trends and GDP
  style formulas, not directly from land use ([snippet][wtsm]).
- Christchurch (2006 base): three-step model of medium and heavy vehicles. Built from 22 roadside interview sites and
  GPS polling from five firms (about 130 vehicles, expanded about 20 times). Survey expansion gave 24,000 daily trips;
  matrix estimation against counts raised this to 38,000. Trip-end priors used rates per household, site area and floor
  area. The authors ask for a larger GPS sample next time ([read][ccvm]). It is the best documented small-city example
  I found.
- Waka Kotahi's model development guidelines ask for separate light and heavy matrices on large projects
  ([snippet][tmd]). The NZTA site blocks automated reading, so I did not read its documents.
- A 2006 study of light and medium commercial vehicles in four urban corridors used business interviews; goods and
  service organisations did not differ notably in weekly commercial visits ([read][ofallon]).

## Open data in Australia: what a city of 200,000 to 2 million can get

**Note:** abs.gov.au, the ABS data API and data.gov.au are offline from 24 December 2026 until 4 January 2027
([read][readabs], [read][abspage]). A package should cache inputs rather than call these live. Terms below marked
snippet need checking when the sites return.

| Data | Geography | Year | Terms | Source |
|---|---|---|---|---|
| Census place of work by industry | Destination zone, TableBuilder (one page says Pro) | 2021; 2026 data due Oct 2027 on new zones | CC BY 4.0; access tier for zones unconfirmed | [snippet][dzn], [snippet][c26], [snippet][ccby] |
| Counts of Australian Businesses (industry, employment size) | SA2; a multi-site firm counts in one SA2 | Annual, June; 2025 releases confirmed | CC BY 4.0 | [snippet][cab], [snippet][ccby] |
| NSW Travel Zone Projections (TZP24) jobs by industry | Travel zone, all NSW | 2021–2066, released Jan 2025 | CC BY (3.0 AU on data.gov.au) | [snippet][tzp] |
| Victoria jobs forecasts | Region only; zone-level set (SALUP) not found open | 2024–34 | CC BY 4.0 | [snippet][vicjobs] |
| Queensland, WA, SA, Tasmania zone job forecasts | Not found | | | |
| BITRE Road Vehicles Australia | Postcode (registered or garaged), vehicle type | 31 Jan 2026 | CC BY 3.0 AU | [snippet][rva] |
| Survey of Motor Vehicle Use | State and vehicle type; city splits unconfirmed | Ended: year to June 2020 | CC BY 4.0; microdata restricted | [snippet][smvu], [snippet][ccby] |
| Road Freight Movements survey | Origin–destination; fineness unconfirmed | 2013–14 | ABS terms | [snippet][rfm] |
| BITRE truck telematics (~1,500 vehicles) | National; open output is congestion speeds | Listing last updated 2022 | No licence stated, access "Restricted" | [read][tele] |
| Heavy vehicle median speeds | Road segment, five big cities | 2019–2022 reports | CC BY (code CC BY-NC 4.0) | [snippet][speed], [read][btgh] |
| TCA telematics (~6,700 vehicles) | | | Restricted | [snippet][tca] |
| NSW counts (light/heavy at classifier sites only) | Station | 2006 on | CC BY 4.0 | [snippet][nswc] |
| Queensland state road census, heavy counts | Count site, state roads | Annual | CC BY 4.0 (older CC BY-ND 3.0) | [snippet][qldc] |
| WA Traffic Digest, heavy counts | Count site | Latest year | CC BY 4.0 (stated on a mirror) | [snippet][wac] |
| Victoria telemetry counts by length or Austroads class | Site, 15 minutes | Current | Licence unconfirmed | [snippet][vicc] |
| SA and Tasmania counts, weigh-in-motion records, free GPS | Not found | | | |
| Commercial vehicle surveys | Sydney and Melbourne video studies, Perth survey | 2011–2021 | Published summaries only | [read][video] |

National freight telematics origin–destination estimates have been listed as a planned output ([snippet][od]); I found
no release. Automatic classifiers cannot separate vans and utes from cars, since both are short vehicles **[memory]**,
so light commercial demand cannot be calibrated from counts alone.

## How much traffic, and what light commercial vehicles do

| Measure | Value | Context | Source |
|---|---|---|---|
| LCV share of national vehicle km | about 22% (52,229 of 238,499 million; my division) | Year to June 2020 | [snippet][smvu] |
| LCV km per vehicle | 15,300 a year | Same | [snippet][smvu] |
| LCV share of vehicle km, Victoria | 15% | Auditor's report of about 2009 | [snippet][vago] |
| LCV km that is commuting or private | 44% Brisbane, 37% Melbourne | SMVU 2018 and 2016 | [read][citras] |
| Vehicles at 40 Sydney arterial and motorway sites | car 72%, LCV 15%, heavy 9% | 2014, 24 h, 3.1 million vehicles | [read][video] |
| Same, 13 h: Sydney / Melbourne | LCV 17% / 14%; heavy 10% / 7% | Melbourne survey 22 sites | [read][video] |
| Heavy vehicles carrying freight (rest mostly service) | 88% Sydney, 85% Melbourne | Judged from images | [read][video] |
| Observed LCVs that mainly carry goods | 9.1% of over 2,100 | NSW and Queensland cities, 2014 report | [snippet][aus457] |
| Light rigid trucks doing freight | 77% of 251 | Same | [snippet][aus457] |

- In the video study an LCV was a light vehicle with business markings ([read][video]), so unmarked utes counted as
  cars.
- Time of day differs by class: light commercial peaks were about 6:30 am and 3:30 pm; heavy vehicles peaked around
  midday with no afternoon peak ([read][video]).
- A Victorian video survey is quoted as finding 75% of light vehicles observed were trade service vehicles
  ([snippet][nswfs]). I did not see the original or its base; treat it as unverified.
- Vehicle km shares by capital city are in BITRE Yearbook 2026 tables 4.2 and 4.4 ([snippet][yb26]); not obtained.

So a light commercial component needs at least service, goods and private or commuting use, and an explicit rule against
counting the last one twice with the person model.

## Latin America, South Africa and scarce data

| Place | What exists | Source |
|---|---|---|
| Mexico City | 2017 freight origin–destination survey (UNAM): 664,542 freight vehicles recorded; vans under 1.5 t 38%; local distribution 58% of trips. No open microdata or tour model found | [snippet][mex] |
| Medellín | Regional freight studies 2012 and 2018; 2,947 establishments, 2,950 vehicles at cordon (17% of traffic), driver and carrier interviews | [read][med] |
| Medellín | Establishment floor area and full-time staff are the strongest trip attraction variables | [snippet][unal] |
| Bogotá | Four-step model includes freight (2007 on); 2019-based estimate of about 26,700 trucks entering daily | [snippet][bog] |
| Santiago | ESTRAUS is the person model; no current urban freight model found; freight data described as scarce | [snippet][scl] |
| Quito | Not found | |
| Gauteng | Activity chains from GPS of over 30,000 commercial vehicles for six months | [snippet][joub] |
| Gauteng, Cape Town, eThekwini | Later comparison of activity chaining across the three areas | [snippet][joub2] |
| South Africa, agent-based | MATSim-based commercial model from GPS logs of 41,711 vehicles (40 GB) | [read][vanh] |

I found no public release of Joubert's raw GPS or chain data (searches of DataCite and his GitHub repositories).

Ways of coping with poor data that are relevant here:

- Trip rates by employment or floor area, from a small establishment survey ([snippet][unal]) or borrowed **[memory]**.
- Roadside interviews plus a few operators' GPS, then matrix estimation (Christchurch) ([read][ccvm]).
- Screenline-count calibration of a tour simulator (Hara et al., applied to SimMobility Freight in a study whose lead
  inputs are commodity flows) ([read][sltc]). It adds or removes whole tours chosen at random, which would need keyed
  random numbers to meet the low-noise principle **[inference]**.
- GPS-derived activity chains resampled as the demand description (South Africa) ([snippet][joub]).

## Against the design principles

| Existing practice | Micro, tour-based | Reproducible, low noise | Works on open data | Usable by us |
|---|---|---|---|---|
| State trip-based models | No | Deterministic in form **[inference]** | Tied to local, old surveys | No, not published |
| Sydney, Melbourne freight models | No; commodity-based heavy part | Same | No | No |
| Perth Transport Model CV part | Tour-based; micro-simulation of vehicles unconfirmed | Unknown | Needs its own survey | Not found |
| Zenith | Not documented | Unknown | Vendor data | Licence |
| South African agent-based work | Yes | Unknown | Needs fleet GPS | Method only; code not assessed here |

## Not established

Method documents for the Sydney, Melbourne, Adelaide, Canberra and Hobart commercial components; regional city models;
ATAP T9, the Adelaide paper and the Austroads 2026 report in full (sites refused); the Auckland method; zone-level job
forecasts outside NSW; city-level vehicle km shares; licences for Victorian counts.

## Sources

[abspage]: https://www.abs.gov.au/statistics/industry/tourism-and-transport/survey-motor-vehicle-use-australia/12-months-ended-30-june-2020
[act]: https://www.cityservices.act.gov.au/plan-and-build/pre-development-applications/transport-assessment-and-modelling
[akl]: https://www.aucklandforecastingcentre.org.nz/pdfs/ADTA_Model_Development_Report_v1.4.pdf
[atap9]: https://www.atap.gov.au/sites/default/files/documents/t9-urban-freight-modelling.pdf
[aus457]: https://austroads.gov.au/publications/freight/ap-r457-14
[balb]: https://ideas.repec.org/a/eee/transe/v171y2023ics1366554523000303.html
[balbsd]: https://www.sciencedirect.com/science/article/abs/pii/S1366554523000303
[bog]: https://bogota.gov.co/sites/default/files/inline-files/4034.pdf
[bstm]: https://www.tmr.qld.gov.au/_/media/aboutus/rti/disclog/2021/rti-2127---release.pdf
[btgh]: https://github.com/BITRE-Telematics/Congestion
[c26]: https://censible.com.au/guides/2026-census-results-release-dates
[ccvm]: https://www.transportationgroup.nz/papers/2010/F1_Carr__Andy.pdf
[cab]: https://www.abs.gov.au/statistics/economy/business-indicators/counts-australian-businesses-including-entries-and-exits
[ccby]: https://www.abs.gov.au/ccby
[citras]: https://www.citrasanalytics.com.au/are-long-distance-travels-under-represented-in-household-travel-diaries-empirical-evidences-in-greater-brisbane-and-melbourne/
[dzn]: https://www.abs.gov.au/census/guide-census-data/census-dictionary/2021/glossary/d
[fbg]: https://www.transport.nsw.gov.au/system/files/media/documents/2024/Freight-benefit-guidelines-September-2024.pdf
[hob]: https://www.planning.tas.gov.au/__data/assets/pdf_file/0007/781306/Appendix-N-Transport-Study-WSP-August-2024.PDF
[imove]: https://imoveaustralia.com/project/recalibrating-adelaide-strategic-transport-model/
[joub]: https://www.sciencedirect.com/science/article/abs/pii/S0966692309001781
[joub2]: https://repository.up.ac.za/server/api/core/bitstreams/7fbb8842-4276-4deb-9590-2c5fb2d777a4/content
[med]: https://research.chalmers.se/en/publication/504039
[mex]: https://giitral.iingen.unam.mx/Estudios/EOD-Carga-01.html
[nswc]: https://opendata.transport.nsw.gov.au/data/dataset/ef2b0bd2-db1e-48f3-9ea1-2bb9e6bc6504/resource/13d061b1-1606-49b5-b182-d36ce0801f14/download/rms-dataset-documentation-nsw-traffic-volume-counts_0.pdf
[nswfs]: https://www.transport.nsw.gov.au/sites/default/files/media/documents/2017/NSW-Freight-and-Ports-Strategy-Strategic-Action-Program-1-Network-Efficiency.pdf
[od]: https://bitre.gov.au/data_dissemination/priority_projects/road_freight_telematics_data_collection.aspx
[ofallon]: https://australasiantransportresearchforum.org.au/wp-content/uploads/2022/03/2006_OFallon_Sullivan.pdf
[ptm]: https://assets.mainroads.wa.gov.au/download/assets/Perth+Transport+Model+-+Frequently+Asked+Questions/ef434a006bd311f19ef3d60d16846f0b
[ptmgh]: https://github.com/perth-transport-model/
[qldc]: https://www.data.qld.gov.au/dataset/traffic-census-for-the-queensland-state-declared-road-network
[readabs]: https://github.com/MattCowgill/readabs/issues/284
[rfm]: https://www.bitre.gov.au/sites/default/files/report_121.pdf
[rva]: https://data.gov.au/data/dataset/road-vehicles-australia-january-2026
[sam]: https://dit.sa.gov.au/__data/assets/pdf_file/0004/1587100/Information-Paper-on-SAM-Travel-Demand-Model.pdf
[scl]: https://econ-docs.fen.uchile.cl/uploads/publicacion/64b50f6a-a750-4a92-8833-c15becdeda23.pdf
[sltc]: https://arxiv.org/pdf/2108.05995
[smvu]: https://www.abs.gov.au/statistics/industry/tourism-and-transport/survey-motor-vehicle-use-australia/latest-release
[speed]: https://catalogue.data.infrastructure.gov.au/dataset/vehicle-speed-and-congestion-data
[tca]: https://catalogue.data.infrastructure.gov.au/dataset/tca-truck-telematics
[tele]: https://catalogue.data.infrastructure.gov.au/dataset/bitre-truck-telematics
[tmd]: https://www.nzta.govt.nz/assets/resources/transport-model-development-guidelines/docs/tmd.pdf
[trs]: https://www.researchsociety.com.au/news-item/19880/bridging-the-gap-combining-surveys-and-gps-to-understand-commercial-vehicle-movements-in-western-australia
[tzp]: https://opendata.transport.nsw.gov.au/dataset/employment-projections
[unal]: https://bffrepositorio.unal.edu.co/server/api/core/bitstreams/95484266-0062-414f-88c0-e98d7d0d8f32/content
[usfs]: https://austroads.gov.au/publications/freight/ap-r764-26
[vago]: https://www.audit.vic.gov.au/report/management-freight-network
[vanh]: https://repository.up.ac.za/server/api/core/bitstreams/fbf5cfb8-d770-417e-ac53-43722c43b1ee/content
[vicc]: https://opendata.transport.vic.gov.au/dataset/telemetry-traffic-counts-and-classification
[vicjobs]: https://discover.data.vic.gov.au/dataset/employment-projections-dashboard-2024-34
[video]: https://australasiantransportresearchforum.org.au/wp-content/uploads/2022/03/ATRF2015_Resubmission_138.pdf
[wac]: https://catalogue.data.wa.gov.au/dataset/mrwa-traffic-digest
[wtsm]: https://pnrp.gw.govt.nz/document/16986/technical-note-2-observed-commercial-vehicle-matrix-development/
[yb26]: https://www.bitre.gov.au/resource/roads-vehicles/australian-infrastructure-and-transport-statistics-yearbook-2026-road-chapter
[zenith]: https://veitchlister.com/our-solutions/zenith/
