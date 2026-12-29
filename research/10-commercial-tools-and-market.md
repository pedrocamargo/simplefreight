# Commercial products and the market for an urban commercial vehicle package

Research date: 2026-12-28. **[read]** = I opened the source and it says so. **[snippet]** = only a search result or
abstract says so. **[judgement]** = my inference, not a sourced fact. Numbers in brackets point to the sources list.

## Findings

1. **Commercial platforms are not a ready answer for a small city.** The closest match is PTV Visum's tour-based
   freight model: vehicle-based, by sector and vehicle type, but aggregate, with no individual vehicle tours [1][2]
   **[read]**, sold as an add-on [3] **[snippet]**. Cube Cargo is commodity-based, with a service model and a touring
   vehicle module attached [4][5] **[read]**. I found no urban commercial vehicle demand module in TransCAD, Aimsun
   Next or OmniTRANS **[snippet]**; absence in marketing pages is weak evidence.
2. **Vehicle-based tour models with public code already exist.** SANDAG (Python, on ActivitySim), CMAP (R), the Swiss
   federal LCV model (Python and R) and Oregon's portable model (R). This is the strongest evidence against "nothing is
   out there". Each is tied to its own region, survey and zone data, and I found no licence on the model repositories
   themselves (the underlying rFreight library is GPL-3). None is a general package with default parameters
   **[judgement]**.
3. **Bought data does not replace a model, and covers vans badly.** Replica's commercial table holds only medium and
   heavy trucks (over 14,000 lb) [20] **[read]**. StreetLight's API offers no trip volumes for light-duty trucks [21]
   **[read]**.
4. **Procurement is mostly bundled.** I found few purchases of a commercial vehicle model on its own. It is usually a
   task inside a survey or a wider model update, so the buyer is mainly a consultant delivering a regional model
   **[judgement]**.
5. **Licence matters, but the evidence is thin.** Permissive licences with a non-commercial sponsor attract more users
   (general open-source study, 2006) [40]. I found no transport-specific evidence on AGPL, and no agency ban on it.

**Should the team build?** **[judgement]** Yes, if the product is narrow: a permissively licensed Python package that
runs on employment by zone, skims and a few counts, with transferable defaults, and can estimate when a survey exists.
No, if the aim is another survey-hungry regional tour model: SANDAG's and CMAP's designs already do that. Before
building, check the licence position of the SANDAG and Swiss code and whether their coefficients transfer.

## Commercial platforms

| Product | What it does for urban commercial vehicles | Basis | Public price |
|---|---|---|---|
| PTV Visum, tour-based freight | Orders generated and distributed, then turned into tour-segment matrices [1][2] | Vehicle and sector | Not published; from EUR 9,000 for Visum [6] **[snippet]** |
| CUBE Cargo | Tonnage to vehicle loads; "citytrans" service model; touring vehicle module [4][5] | Commodity, plus service add-on | Inside OpenPaths editions, see below |
| OpenPaths AGENT | EMME 2024 release added firm synthesiser, truck, truck tour and trip agents [7] | Agent-based freight | Ultimate only: AUD 22,172 a year [8] **[read]** |
| TransCAD | Commodity flows, truck assignment, quick-response methods [9][10] | Mostly freight data tools | From USD 15,000 perpetual; USD 6,000-7,200 a year [11] |
| Aimsun Next | No freight demand module found [12] | - | EUR 2,000-7,500 a seat a year [13] **[read]** |
| EMME, OmniTRANS | No own commercial vehicle module found [7][14] | - | - |

Tags for this table: [1][2][4][5][7][11] **[read]**; [3][6][10][12][14] **[snippet]**.

Details:

- **Visum** [1][2] **[read]**. Based on the WIVER model (Sonntag 1995). Inputs: sector and delivery-concept or vehicle
  type strata, order volumes, orders per tour; mode is fixed beforehand. Connection trips use a savings heuristic. It
  does not build tours for individual vehicles. The Swiss federal office reviewed it and rejected it: tour length
  distribution cannot be controlled, isolated zones produce tours with very many stops, and a producer-consumer matrix
  has to be estimated [17] **[read]**.
- **Cube** [4][5] **[read]**. The touring module lets vehicles make many stops from a base, runs separately for heavy
  and light, but takes commodity flows and average load as input, so it is not separable from the commodity model.
  OpenPaths Advanced (CUBE, EMME) starts at AUD 17,133 a year [8] **[read]**, or USD 9,951 [15] **[snippet]**;
  applications are no longer licensed one by one [15] **[snippet]**.
- **How far used:** not established for any product. PTV says WIVER underlies many transport models [1], a vendor
  claim.
- **Running cost evidence:** the UK Department for Transport awarded PTV GBP 47,044.80 for two years (2024-2026) of
  Visum hosting and maintenance, without competition [16] **[snippet]**.

## Public-code models (consultant and agency frameworks that were opened)

| Model | Code | Licence found | State | Needs |
|---|---|---|---|---|
| SANDAG CVM (San Diego) [18] | Python extension to ActivitySim | None in `sandag/ABM` **[read]** | Commits to Dec 2026 | 2022 establishment and TNC driver surveys |
| CMAP CSVM (Chicago; Malatest with RSG) [19] | R, on `rFreight` | Repo none; `rFreight` 0.1 GPL-3 **[read]** | Last push 2023-03; pinned R 4.1.2 | Establishment and vehicle survey |
| Swiss ARE LCV plus parcel (Significance) [23] | Python and R | None **[read]** | Last push 2025-08 | Jobs by industry per zone (not public) |
| `pcvmodr` (from Oregon SWIM) [24] | R | "License: None" **[read]** | Last commit 2019 | Firm synthesis, FAF long-haul |
| MASS-GT (TU Delft, Significance) [25] | Python | GPL-2.0; access on request **[read]** | Active in projects | Shipment-based (commodity) plus parcel |

- SANDAG's design: light, medium and heavy; goods, service and maintenance stops; residential and business customers;
  tour-based microsimulation; long-haul trucks handled elsewhere [18] **[read]**.
- The Swiss model follows Hunt and Stefan (2007), the Calgary "purely vehicle-based" approach, chosen because data on
  shipments was lacking. It is estimated from a 2013 vehicle survey (3,874 detailed records, 1.2% of the LCV fleet)
  [17] **[read]**. It is the closest published precedent for a data-light vehicle model **[judgement]**.
- **HBA Specto** describes SDCVM, a tour microsimulation of light, medium and heavy vehicles built on 2001-02 data from
  over 4,300 Edmonton-region establishments; no public release is stated [26] **[read]**.
- **Cambridge Systematics** published a truck tour model design in 2014 [27] **[snippet]**. **Veitch Lister** (Zenith):
  no public description of its commercial vehicle method found [28]. **WSP**: no framework found. None of these three
  is shown to have opened a commercial vehicle tool.

## Data bought instead of a model

| Product | Commercial vehicle content | Gaps | Price evidence |
|---|---|---|---|
| Replica | Synthetic trips, medium and heavy only [20] | No light commercial; method not described on that page | Indianapolis MPO: up to USD 500,000 to end 2028, all data [29] |
| StreetLight | Light, medium, heavy from GPS; US for API truck metrics [21][22] | No light-duty trip volumes in API [21] | Des Moines MPO: USD 92,167 extension to June 2026, all data [30] |
| INRIX | Probe trips mixing passenger and freight [31] **[snippet]** | No vocation coding found | Not found |
| Geotab Altitude | Telematics by vehicle type, vocation, industry [32] **[snippet]** | Fleet-telematics users only | Not found |
| ATRI | Heavy truck GPS; federal access limited [33] **[snippet]** | No vans | Not found |
| TomTom | No commercial vehicle O-D price or specification found | - | Not found |

Replica, StreetLight and the two MPO amounts are **[read]**; other rows are **[snippet]**.

- A 2025 multi-vendor validation found the vendors' trip data not directly comparable; with default settings more than
  80% of Geotab trips were 0-2 miles [31] **[snippet]**.
- A 2024 study found StreetLight truck accuracy depends on sample size and fleet bias [35] **[snippet]**.
- These replace or seed base-year matrices. They do not by themselves give response to land use or policy
  **[judgement]**. Counter-evidence: Replica sells scenario runs from user-supplied population and jobs [36]
  **[snippet]**; nothing I saw says this covers commercial vehicles.

## Procurement 2022-2026

| Buyer, date | What was asked | Value | Winner |
|---|---|---|---|
| H-GAC, Houston, 2025 [37] | Expand a commercial vehicle survey; enhance the CV model for activity-based and four-step models | USD 3.95M ceiling for the whole multi-task package **[read]** | Not found |
| Hamburg, 2023 [38] | New multimodal model, incl. a new commercial traffic demand model (one work package) | EUR 1,000,000 recorded for the notice | Not found |
| UK DfT, 2026 [39] | National freight model, by commodity, vehicle and mode, mainly Python | GBP 2.2M | Arup |
| CMAP, survey 2021-22, report 2023 [19] | Commercial services vehicle survey and tour model | Not found | Malatest, with RSG |
| SANDAG, 2021-2023 [18][49] | Rebuild CVM on ActivitySim (dates **[snippet]**) | Not found | Not established |

Rows are **[read]** unless tagged.

- The DfT model is commodity-based national freight, so it is outside scope. DfT's own LGV forecasting tool is a
  spreadsheet (note dated 2020) [41] **[read]**.
- Not found: any commercial vehicle model tender from Canada, New Zealand, Australian states, the World Bank, ADB or
  IDB. My search tool indexes those portals poorly, so this is not evidence of no demand. An EU tender search (TED API,
  2022 onward) returned no hit for the phrase "commercial vehicle model".
- Age of practice: a 2006 survey of 228 US MPOs found almost 80% of large and about half of other MPOs model truck
  trips, very few commodity flows [42] **[snippet]**. I found nothing newer of that kind.

## Lessons from open-source packages

| Package | Licence | What sustains it | Signal |
|---|---|---|---|
| ActivitySim | BSD-3 | Agency consortium run by AMPO; USD 35,000 a member a year; 15 members [43] **[read]** | v1.6.0 Sep 2026 |
| PopulationSim | BSD-3 | Same ecosystem **[judgement]** | Pushed Dec 2026 |
| SUMO | EPL-2.0 | German Aerospace Center since 2001; Eclipse Foundation [44] **[snippet]** | about 4,350 stars |
| AequilibraE | MIT with added clause | Small developer team | Pushed Dec 2026 |
| MASS-GT | GPL-2.0 | University and EU research projects [25] | Code by request |
| `pcvmodr` | none | Single author | Stopped 2019 |

Repository facts come from the GitHub API on 2026-12-28 **[read]**.

- **What adoption seems to need** **[judgement]**: a paying group or institution behind it, a worked example that runs,
  and an agency that must use it. Freight research code with one client or one project tends to go stale; SANDAG's
  model, inside a maintained agency system, is the exception.
- **Running cost of bespoke models:** Portland Metro reports thousands of staff hours on truck model maintenance over 20
  years [45] **[snippet]**, and planned a new supply chain and tour-based model to replace its trip-based one [46]
  **[snippet]**.
- **Licence:** Stewart, Ammeter and Maruping (2006) found the most user interest in projects with non-market sponsors
  and permissive licences [40] **[read, abstract summary]**. The USDOT ITS code portal policy (2013) accepts only
  Apache-2.0, BSD-3, MIT or public domain and excludes copyleft [47] **[read]**. Google bans AGPL internally [48]
  **[snippet]**. Against this: SUMO (weak copyleft) is widely used, and Dutch public bodies work with GPL MASS-GT.
- **AGPL with a commercial licence:** no evidence found either way for agencies or consultants. My expectation is that
  it would slow consultant uptake, since consultants embed code in client deliverables **[judgement]**.

## Not established

Licence prices for Visum; real use of Cube Cargo, Visum freight or AGENT freight; contract values for SANDAG and CMAP;
any consultant's intent to release code; PyPI was not searched for existing packages; no code was run.

## Sources

1. https://cgi.ptvgroup.com/vision-help/VISUM_2025_ENG/Content/1_Nachfragemodell/1_3_Wirtschaftsverkehrsmodell.htm
2. https://cgi.ptvgroup.com/vision-help/VISUM_2025_ENG/Content/1_Nachfragemodell/1_3_Wirtschaftsverkehr%20Berechnungsverfahren.htm
3. https://cgi.ptvgroup.com/vision-help/VISUM_2025_ENG/Content/2_Nachfrage_modellieren/2_3_Nachfrage%20mit%20dem%20Wirtschaftsverkehrsmodell%20berechnen.htm
4. https://docs.bentley.com/LiveContent/web/OpenPaths%20Help-v1/en/GUID-6ADC0CE8-5920-4652-B5DE-536FC28723CC.html
5. https://docs.bentley.com/LiveContent/web/OpenPaths-v2025/Help/en/topics/2660575/GUID-8EB601F8-350B-4B5C-970F-420DCCA580FD.html
6. https://civitas.eu/tool-inventory/ptv-visum
7. https://prd-aws-docs.bentley.com/LiveContent/web/OpenPaths%20Help-v1/en/GUID-F0E4A512-709E-401B-B7A7-B7E40C3B0953.html
8. https://www.bentley.com/software/openpaths/ (AUD prices seen on fetch)
9. https://www.caliper.com/transcad/applicationmodules.htm
10. https://www.caliper.com/pdfs/TransCADBrochure.pdf
11. https://www.caliper.com/tcprice.htm
12. https://docs.aimsun.com/next/26.0.0/UsersManual/TransportPlanningAndDemandAnalysisModelsAndAlgorithms.html
13. https://www.aimsun.com/aimsun-next-editions-prices/
14. https://www.goudappel.nl/en/expertise/Data-and-IT-solutions/traffic-modellingsoftware-OmniTRANS-Powered-by-Bentley-OpenPaths
15. https://www.bentley.com/software/openpaths/ (USD prices as returned by search)
16. https://bidstats.uk/tenders/2024/W28/826474722
17. https://www.are.admin.ch/dam/de/sd-web/cDsqyav-c0qV/lcv-model.pdf
18. https://github.com/sandag/ABM (`docs/design/demand/cvm.md`, `src/asim-cvm/`)
19. https://cmap.illinois.gov/wp-content/uploads/CMAP_CSVM_Final-Report.pdf ; https://github.com/CMAP-REPOS/cmap_csvm ;
    https://github.com/CMAP-REPOS/cmap_freight_model (`rFreight` DESCRIPTION)
20. https://documentation.replicahq.com/docs/commercial-freight
21. https://developer.streetlightdata.com/docs/available-metrics
22. https://www.streetlightdata.com/commercial-freight-truck-metrics/
23. https://github.com/AREschweiz/LCV_model
24. https://github.com/rickdonnelly/pcvmodr
25. https://github.com/mass-gt/overview
26. http://www.hbaspecto.com/products/sdcvm/
27. https://onlinepubs.trb.org/onlinepubs/conferences/2014/ITM/Resources/61.pdf
28. https://veitchlister.com/our-solutions/zenith/
29. https://s3-us-east-2.amazonaws.com/mpo-website-2025/wp-media-folder-impo/wp-content/uploads/2026/03/2026-03-Executive-Agenda-Packet.pdf
30. https://dmampo.org/wp-content/uploads/2025/05/Policy-Agenda-_-May-2025.pdf
31. https://tetcoalition.org/wp-content/uploads/2025/08/TDM-Val-8-Report-20250730.pdf
32. https://altitude.geotab.com/origin-and-destination/
33. https://www.bts.gov/explore-topics-and-geography/topics/freight-transportation/trucking-movements-bts-atri-freight
34. Not used
35. https://journals.sagepub.com/doi/10.1177/03611981241242070
36. https://documentation.replicahq.com/docs/scenario-model-methodology
37. https://media.governmentnavigator.com/media/bid/1755788982_08-21-2025_RFP-TRN25-16.pdf
38. https://ted.europa.eu/en/notice/516678-2023/xml
39. https://www.govmarket.uk/tender/development-of-uk-national-freight-model-for-road-rail-and-domestic-maritime ;
    https://www.find-tender.service.gov.uk/procurement/ocds-h6vhtk-067ac4
40. https://econpapers.repec.org/RePEc:inm:orisre:v:17:y:2006:i:2:p:126-144
41. https://www.gov.uk/government/publications/light-goods-vehicle-lgv-model-overview
42. https://onlinepubs.trb.org/onlinepubs/nchrp/docs/NCHRP08-36(107)_FR.pdf (search summary; exact origin of the
    2006 survey figure not confirmed)
43. https://zephyrtransport.org/activities/activitysim/
44. https://eclipse.dev/sumo/about
45. https://ops.fhwa.dot.gov/publications/fhwahop18023/fhwahop18023.pdf
46. https://www.oregonmetro.gov/sites/default/files/2025-11/2025-regional-frieght-strategy.pdf
47. https://rosap.ntl.bts.gov/view/dot/26494/dot_26494_DS1.pdf
48. https://www.thehyve.nl/articles/google-agpl-policy
49. https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/transportation-modeling/presentation-transportation-model-forum-2025-06-17.pdf
