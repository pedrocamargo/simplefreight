# Practice in US and Canadian agencies: commercial vehicles inside metropolitan models

Notes as of 2026-12-28. **[read]** = source opened and it says so; **[snippet]** = search result or abstract only;
**[memory]** = not checked. Links are reference style; URLs are listed at the end.

## Findings first

1. **The usual practice is still a trip-based truck model, often an old borrowed one, including in very large regions.**
   The Bay Area applies 1992 coefficients, Atlanta a 2007 model, Columbus a QRFM-based one. The team's hand-made step is
   close to mainstream practice, not behind it.
2. **Tour-based commercial vehicle models are a small minority.** I count about ten regions or states that have built
   one (table below; my tally, not a survey). Several are recent (Detroit 2021, San Diego 2024), so the approach is
   not dead.
3. **No current census of methods exists.** The last broad counts found date from 2005-2013.
4. **Data is the binding constraint.** Recent establishment surveys get response rates of a few percent. Chicago got 207
   employers and 35 driver diaries, and leaned on Detroit's survey.
5. **Light commercial vehicles are the weak spot.** Counts cannot separate them from cars, so they are often asserted
   or left unvalidated, even in advanced models.
6. **I found no public case of an agency announcing it dropped a tour-based model for a simpler one.** What shows up
   instead is quieter: advanced tools built beside a production model that stays simple, slow adoption, and
   recalibration trouble.

## Spread of methods: the numbers there are

| Year | Source | Result |
|------|--------|--------|
| 2005 ([year][ktc]) | National MPO survey, 198 MPOs, as reported in [NCHRP Synthesis 384][syn384] (2008) [read] | 108 (54.6%) had some freight process: 102 trucks only, 6 "freight" |
| 2005 | Same survey, by size [read][syn384] | Large 27/34 (79%), medium 36/65 (55%), small 45/99 (45%) |
| 2007 | [QRFM II][qrfm2] [read] | Almost half of urban truck models based on the 1992 Phoenix model |
| 2008 | [Synthesis 384][syn384], nine large MPOs [read] | All four-step style. Calgary was the only working tour-based model it knew of |
| 2013 | Georgia DOT survey of 381 MPOs and 50 DOTs [snippet][gdot] | About 80% of large and half of other MPOs model trucks; few model commodities |
| 2019 | [Quick Response Freight Methods, 3rd ed.][qrfm3] [read] | Tour models exist for all trucks, "infrequently for non-freight trucks" |
| 2023 | [FHWA snapshot][snap] of five large MPOs (ARC, MORPC, NCTCOG, PSRC, NYMTC) [read] | All list trip-style truck components; none lists a tour-based truck model |

- The newest edition of the QRFM I found is the 2019 third edition, FHWA-HOP-19-057 ([read][qrfm3]). FHWA meant it as a
  web document that can be revised ([snippet][bookshelf]).
- **Matrix estimation from counts:** no share found. The 2019 guide presents it as the route for agencies that did not
  trust the 1996 rates and could not survey, and warns the result depends on the seed matrix ([read][qrfm3]). In 2008,
  Baltimore and Atlanta factored trip tables to counts and Chicago's model was fully synthetic ([read][syn384]).

## Models that matter

| Region | Structure | Data and year | Status and reported performance |
|--------|-----------|---------------|---------------------------------|
| Calgary | Tour-based microsimulation (Hunt, Stefan), 3 vehicle classes; aggregate parts for other movements | About 3,100 businesses, fall 2000 ([snippet][calg]) | Still cited as the reference. Current use and fit: **not found** |
| Edmonton | Shared program with Calgary | About 4,300 businesses ([snippet][ab]) | Current status **not found** |
| Ohio (urban areas, statewide) | Disaggregate truck tour microsimulation, c. 2007 ([snippet][ohio]) | Establishment survey | Current use **not found**. Columbus MPO model still QRFM-based in 2023 ([read][snap]) |
| Detroit (SEMCOG) | Firm synthesis, tour-based model, separate long-distance truck model; R; implemented 2021 ([read][semcog]) | 2017 survey: 2,848 establishments, 1,959 truck diaries, 500 GPS vehicles ([read][cmapcv]); ATRI | In the model. Light vehicles **not explicitly validated**; option to reuse a static trip table ([read][semcog]) |
| Chicago: production | Trip-based, 4 truck classes; heavy from ATRI, light and medium from registrations, totals grown from a year-2000 base ([read][cmaptbm]) | ATRI, INRIX | CMAP asks for observed counts to give truck forecasts ([read][cmapweb]) |
| Chicago: advanced | Supply-chain/truck tour model plus a non-freight touring model (2023) transferred from Detroit ([read][cmapcv]) | 2021-22 survey: 207 employers, 35 drivers, 2.3% response | VMT within 11% by class, 6.9% high overall; trips 87% of GPS length ([read][cmapcv]). Code untouched since March 2023 ([read][csvmrepo]) |
| San Diego | Tour-based 2014, redesigned 2024 with establishments, open-ended tours, gig drivers ([read][sddesign]) | 2022 survey: 2,697 of 104,122 establishments ([snippet][sdsurv]) | In production; multiprocessing added 2026 ([read][sdrel]) |
| Portland | Commodity supply chain plus freight and service truck tour models | Establishment diaries, GPS | Finished Feb 2018, too late for that year's freight strategy ([read][metro]); by 2024 updated in the regional model, raising medium truck trips sharply ([read][odot]) |
| Baltimore | SHRP2 C20 supply chain plus truck tour model | Establishment survey | Attached to the trip-based model ([snippet][bmc]); current use **not established** |
| Phoenix (MAG) | Behaviour-based supply chain plus tour model, c. 2017; light, medium, heavy ([read][qrfm3]) | ATRI and StreetLight GPS | Current production model **not found** |
| Houston (H-GAC) | New commercial vehicle model commissioned 2025 ([read][hgac]) | 2025 survey | In development; a further freight/CV solicitation in 2026 ([snippet][hgac26]) |
| North Carolina Triad | Freight and commercial vehicle touring models ([snippet][triad]) | Survey recommended | Status **not established** |
| Atlanta | Trip-based gravity; medium, heavy, "commercial" ([read][arc]) | Built 2007; trucks tuned to counts 2017; commercial part unchanged | In use; docs revised 2026. Hand factors inside the perimeter (0.7, 0.5) and for truck zones (1.5, 2.0) |
| San Francisco Bay | Trip generation, gravity, time of day; 4 classes ([read][mtc]) | 1992 corridor study; smallest class from Phoenix/QRFM | In use in Travel Model One |
| Los Angeles (SCAG) | Trip-based heavy-duty model, 3 weight classes, port and external parts ([read][scag]) | Last full overhaul 2008; new one from 2024 with StreetLight, Geotab | Commodity flows cover under 10% of truck trips ([read][scag]) |
| Washington DC | Truck and commercial vehicle trip models in Gen3 ([snippet][cogug]) | **Not found** | Staff found a consultant's 15% truck increase unjustified by observed VMT ([snippet][cogpr]) |
| New York | FAF for trips over 50 miles, QRFM method under ([read][snap]) | FAF | In use 2023 |
| Toronto | Ontario's regional model lists a CV tour module ([snippet][gghm]); university freight model for research ([read][toronto]) | Commercial surveys: about 1,000 firms (2012), 876 (2023) ([read][toronto]) | Trip-based models remain the agency norm per the author ([read][toronto]) |
| Vancouver | Truck model by market, light and heavy classes ([snippet][translink]) | 1999 truck O-D survey, 2015 counts | Older description; current version **not found** |
| Ottawa | Commercial vehicle model to be developed ([snippet][ottawa]) | 2023 roadside survey, 618 trucks | Planned |
| Montreal | **Not found** | | |

Florida: the statewide supply-chain model can connect to a tour model but the statewide version does not use it
([read][qrfm3]). District model truck practice: **not established**.

## Small and medium cities (under 1 million)

- **Fewer than half of small MPOs had any freight or truck process** in 2005 ([read][syn384]).
- **Virginia's written policy** (v3.00, 2020) is the clearest statement ([read][vdot]): transferred truck generation
  rates (or expanded GPS) plus a gravity model and multiclass assignment are recommended for small MPOs; a commercial
  vehicle survey is recommended only for large ones. Because surveys are hard and costly, not doing them is accepted.
  Factoring the car table is unacceptable.
- **El Paso (2026)** keeps light, medium and heavy truck rates inside a four-step model ([read][elpaso]). The 2025 ACOG
  model update uses QRFM rates adjusted to truck counts ([snippet][acog]).
- **A peer review of Flagstaff** advised a QRFM model even where trucks were under 5% of non-interstate traffic, as
  appropriate for that size ([snippet][flag]).
- **Big data** is used mostly for external trips, for example StreetLight in Fargo-Moorhead and Bismarck
  ([snippet][sl]).
- **Texas is the counter-example.** The DOT surveys commercial vehicles in small urban areas for their models: Wichita
  Falls 2022, 136 companies and 299 vehicles ([read][wf]); Killeen-Temple, 66 businesses and 301 vehicles
  ([snippet][kt]). Small cities there have local data, though samples are thin.

## What went wrong

- **Response and data.** Chicago's 8,857-record targeted sample gave 207 completes against 285 wanted and a 2.3% rate
  ([read][cmapcv]). Synthesis 384 named carriers' reluctance to share data as a critical gap ([snippet][synsearch]).
- **Surveys that overstate.** San Diego found its survey had likely overestimated daily commercial travel, reweighted,
  recalibrated, then found link volumes below counts and adjusted again, including parts of the resident model (2024)
  ([read][sdrel]).
- **Cost.** Phoenix reported that an operational behaviour-based freight model needs far more money than the federal
  pilot grant gave ([snippet][magbrief]).
- **Parallel tools.** Chicago's production truck model stays trip-based beside two advanced ones ([read][cmaptbm],
  [read][cmapweb]). Whether the advanced outputs feed production runs: **not established**.
- **Timing.** Portland's model missed the plan it was built for ([read][metro]).
- **Early truck models that failed.** Cincinnati (OKI) had problems with its first truck model and fell back on QRFM II
  methods; a tour-based replacement was expected later ([snippet][oki]).
- **Consultant dependence.** Besides the Washington adjustment above, most advanced models found were consultant-built
  (RSG, Cambridge Systematics, HBA Specto). That this hurts upkeep is my inference; no agency statement found.
- **Run time:** no agency complaint found, and no run times found.

## What agencies say they need

- **E-commerce and delivery.** NCHRP 08-173's modelling focus group broadly agreed models should carry e-commerce trucks
  and personal delivery vehicles; New York edits truck tables by hand to add deliveries ([snippet][nchrp1196]).
- **Survey-based, policy-sensitive commercial vehicle models.** Houston's 2025 request asks for expansion of survey
  data, re-estimated generation, distribution, destination and routing parameters by vehicle type and industry,
  calibration with counts and location data, and validation on independent data ([read][hgac]). The whole
  multi-task contract was capped at 3.95 million dollars.
- **Los Angeles** wants better light-heavy truck estimates, e-commerce effects, emissions and electrification
  ([read][scag]).
- **Traditional uses still dominate.** In 2008, air quality conformity drove most truck modelling, with growing interest
  in truck restrictions, truck lanes and tolls ([read][syn384]).
- **Research needs:** I found no 2023-2026 NCHRP or TRB statement asking for a commercial vehicle modelling method.

## What this means for the build decision (my judgement)

- The bar is low and the gap is real: borrowed 1990s rates, gravity and count factors are what many agencies run.
- A package should not require a local survey. It needs transferable defaults with their source stated, calibration to
  class counts and VMT, and a way to use GPS matrices and externals. Chicago's reuse of Detroit's models is a precedent.
- Light commercial vehicles (service, trade, parcel) are where a new tool can add most, and where validation is hardest.
- San Diego's lessons matter for design: a third of vehicle-days do not end where they began, and small firms make more
  trips per employee than large ones ([read][sddesign]).
- Against building: open code already exists (Chicago R, San Diego, Detroit). Check those agents' notes on whether any
  is portable. It also seems unlikely small agencies will adopt a method that needs firm synthesis and staff time when
  the accepted alternative is a spreadsheet; this is inference.

## Not established

Current method shares; current status of Calgary, Edmonton, Ohio, Baltimore, Phoenix, Triad, Montreal and Vancouver
models; any run times; performance statistics other than Chicago's; any agency's public statement of dropping a
tour-based model. FHWA operations pages, Rosap and several agency sites refused fetches, hence the snippet marks.

## Sources

[syn384]: https://www.sec.gov/Archives/edgar/data/1534155/000153415516000067/ex1029highwayreportnchrpsynt.pdf
[synsearch]: https://nap.nationalacademies.org/catalog/22069/forecasting-metropolitan-commercial-and-freight-travel
[ktc]: https://transportation.ky.gov/Planning/Documents/Travel%20Demand%20Forecasting.pdf
[qrfm2]: https://rosap.ntl.bts.gov/view/dot/67831/dot_67831_DS1.pdf
[qrfm3]: https://rosap.ntl.bts.gov/view/dot/56114/dot_56114_DS1.pdf
[bookshelf]: https://ops.fhwa.dot.gov/Freight/resources/bookshelf/index.cfm
[gdot]: https://rosap.ntl.bts.gov/view/dot/31153/dot_31153_DS1.pdf
[snap]: https://rosap.ntl.bts.gov/view/dot/74282/dot_74282_DS1.pdf
[calg]: https://www.researchgate.net/publication/245561433_Urban_Commercial_Vehicle_Movement_Model_for_Calgary_Alberta_Canada
[ab]: https://www.researchgate.net/publication/290279889_A_Commercial_Movement_Modelling_Strategy_for_Alberta's_Major_Cities
[ohio]: https://link.springer.com/article/10.1007/s11116-010-9281-1
[semcog]: https://semcog.github.io/TDM_E8Plus/SEMCOG_E8Plus_Model_Documentation.pdf
[cmapcv]: https://cmap.illinois.gov/wp-content/uploads/CMAP_CSVM_Final-Report.pdf
[cmaptbm]: https://cmap.illinois.gov/wp-content/uploads/ON-TO-2050-Update-Travel-Demand-Model-Documentation-Appendix.pdf
[cmapweb]: https://cmap.illinois.gov/data/transportation/modeling/
[csvmrepo]: https://github.com/CMAP-REPOS/cmap_csvm
[sddesign]: https://sandag.github.io/ABM/pdf_reports/202412_CVM_ModelDesign_Final.pdf
[sdsurv]: https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/commercial-vehicle-survey-report-2022.pdf
[sdrel]: https://sandag.github.io/ABM/latest/release-notes.html
[metro]: https://www.oregonmetro.gov/sites/default/files/2025-11/2025-regional-frieght-strategy.pdf
[odot]: https://www.oregon.gov/odot/Planning/Documents/TM4_Model_Document_Review.pdf
[bmc]: https://baltometro.org/wp-content/uploads/files/bmc_documents/general/transportation/upwp/UPWP_FY2020-2021.pdf
[hgac]: https://media.governmentnavigator.com/media/bid/1755788982_08-21-2025_RFP-TRN25-16.pdf
[hgac26]: https://samsearch.co/gov-explore/sled/freight-sub-model-development/RFP-TRN26-05
[triad]: https://connect.ncdot.gov/projects/planning/TPB%20Model%20User%20Groups/NCMUG_2016-11-16_Present_5_PTRM_FreightComVehTourModel_rFrieght_CSmithRSG.pdf
[arc]: https://github.com/atlregional/ARC_Model/blob/main/docs/TruckModel.Rmd
[mtc]: https://github.com/BayAreaMetro/travel-model-one/blob/master/model-files/scripts/nonres/TruckTripGeneration.job
[scag]: https://www.scag.ca.gov/sites/default/files/2024-05/mtf012424-truck-model-update.pdf
[cogug]: https://www.mwcog.org/assets/1/6/Gen3_Model_V1.1.0_Model_User_Guide_TPB_final.pdf
[cogpr]: https://www.mwcog.org/assets/1/6/February_FY_2025_Progress_Report.pdf
[gghm]: https://slideplayer.com/slide/12657785
[toronto]: https://tnmug.utk.edu/wp-content/uploads/sites/10/2025/06/TNMUG2025_Toronto-Freight-Model.pdf
[translink]: https://www.cpkcr.com/content/dam/cpkc/community/vancouver-logistics-park/CPLPV-Supplemental-Filing-1_Part1.pdf
[ottawa]: https://medias.ncc-ccn.ca/ncc/documents/NCC-report-Truck-mobility-data-collection-June-2024.pdf
[vdot]: https://www.vdot.virginia.gov/media/vdotvirginiagov/doing-business/technical-guidance-and-support/technical-guidance-documents/transportation-and-mobility/easset_upload_file82463_149572_e.pdf
[elpaso]: https://www.elpasompo.org/media/RMS2052/final-pdfs-for-fhwa-2026/TCR/Appendices/appendix-c1-travel-model-validation.pdf
[acog]: https://gpats.org/documents/ACOG%20TDM%20Report%202025-08-08.pdf
[flag]: https://www.fhwa.dot.gov/planning/tmip/resources/peer_review_program/fmpo/page04.cfm
[sl]: https://rosap.ntl.bts.gov/view/dot/78944/dot_78944_DS1.pdf
[wf]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/wichita-falls-2022-commerical-vehicle.pdf
[kt]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/killeen-temple-2022-commercial-vehicle.pdf
[magbrief]: https://ops.fhwa.dot.gov/publications/fhwahop17033/fhwahop17033.pdf
[oki]: https://highways.dot.gov/media/286256
[nchrp1196]: https://www.nationalacademies.org/read/29612/chapter/7
