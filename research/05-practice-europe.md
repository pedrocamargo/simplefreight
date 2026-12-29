# Urban commercial vehicle practice in Europe and the UK

Research date: 2026-12-28. Germany and MATSim are left to another note. Marks: **[read]** = I opened the source and it
says so; **[snippet]** = only a search result or abstract; **[memory]** = not checked. "My reading" marks inference.

## Findings

1. **The closest existing thing to the target is Swiss.** The federal spatial office (ARE) publishes a tour-based,
   vehicle-based van model in Python with estimated parameters, from a 2013 van survey (report dated 2024-10-18)
   [read] <https://www.are.admin.ch/dam/de/sd-web/cDsqyav-c0qV/lcv-model.pdf>. But the repository has no licence file,
   covers vans only, and needs jobs by sector and zone that are not public [read]
   <https://github.com/AREschweiz/LCV_model>.
2. **MASS-GT (Netherlands) has a public GPL-2.0 Python version** with service/construction van, parcel and truck-tour
   modules. It is built round Dutch data, with inputs obtained on request, and it is shipment-based for trucks [read]
   <https://github.com/mass-gt/tfs-harmony>.
3. **Freturb (France) is mature but closed**: paid, no reproduction or disassembly, French business-register inputs,
   goods deliveries and pick-ups only as far as I can tell. I did not find its full rate tables published.
4. **Common practice for vans is very crude.** Helsinki takes vans as 4–7% of car trips plus the truck matrix;
   Rotterdam–The Hague scales car trips by hourly factors; Sweden uses fixed matrices; UK guidance holds freight
   traffic fixed. A light, documented, data-poor model would beat these.
5. **A DfT-commissioned think piece (published 2026-07-30) calls UK van modelling far behind** and recommends a
   national van freight model, fed by a new survey.
6. **EU rules give only a weak pull.** Urban node mobility plans must include urban logistics by end 2027, but the
   indicators adopted on 2026-07-09 contain none on freight.
7. Nothing I found in these countries is a ready, permissively licensed, transferable package covering vans and
   trucks, tours and time of day for a data-poor city. My reading: this supports building, or assembling from
   published methods, rather than adopting. I did not search Spain, Belgium or Italy deeply enough to exclude tools.

## Comparison

| Model (country) | Unit, vehicles | Tours / time of day | Availability |
|---|---|---|---|
| Freturb V3 (FR) | deliveries/pick-ups; van, rigid, artic | tours yes; AM, PM, off-peak OD | paid, closed |
| Swiss LCV (CH) | company vans (parcels separate) | tours yes; daily only | code online, no licence |
| MASS-GT TFS (NL) | shipments, parcels, service vans | tours; three periods for service | GPL-2.0, inputs on request |
| HELMET (FI) | truck, trailer; van as share of car | no tours; periods by fixed share | EUPL-1.2, city-specific |
| City Goods (IT) | delivery movements | gravity with tours | software not found |
| irtx-parcels (FR, Lyon) | household parcel demand | no (routing separate) | MIT, last push 2023 |

## France

**Freturb** (LAET, Lyon)

- Built on urban goods surveys (ETMV) of the late 1990s in Bordeaux, Dijon and Marseille; later updated with the
  wave from 2010. Two modules: generation (deliveries/pick-ups, road occupancy, km) and distribution (zone-to-zone
  matrices by van, rigid, articulated; AM peak, PM peak, off-peak). Used by about fifty French urban areas, tested
  in Switzerland, Belgium, Stockholm, São Paulo and Montreal [read, archived 2024]
  <http://web.archive.org/web/20240618153022/http://tmv.laet.science/modele/index.html>.
- Inputs: the SIRENE establishment file and a zoning file. Results split by own-account or for-hire and by direct
  trip or round. A shopping-trip module is optional. It gave no parcel counts or volumes [read, undated order form]
  <http://web.archive.org/web/2023/http://tmv.laet.science/documents/Logiciel-Bon%20Commande-Licence.pdf>.
- Licence (same form): EUR 1,000 per module for a local authority, EUR 3,000 otherwise; three years; no
  reproduction, adaptation or disassembly [read]. CIVITAS lists EUR 2,000 / 6,000, last updated 2016-11-01 [read]
  <https://civitas.eu/tool-inventory/freturb>.
- Tour and vehicle split ratios are held in tables by 116 activity types [read]
  <http://web.archive.org/web/2023/http://freturb.laet.science/glossaire.htm>. Full generation rates and tour rules:
  **not found published**. A survey average of about 1.1 movements per job per week is public [snippet]
  <https://cst.episciences.org/12078/pdf>.
- Limits (my reading): the unit is a goods movement, so trades and service van trips without a delivery are outside
  it; French activity codes and surveys limit transfer. A 2018 review found it still statistically robust but in
  need of adjustment on organisation [snippet]
  <https://www.sciencedirect.com/science/article/abs/pii/S2213624X18302748>.

**Newer work**

- SIMTURB adds a Markov-chain vehicle movement simulation on top of Freturb (2021) [snippet]
  <https://halshs.archives-ouvertes.fr/halshs-03284321v1/file/LAET_Working_Paper_2021_02.pdf>.
- A 2024 Université Gustave Eiffel seminar says the B2B urban flow surveys are nearly 15 years old [snippet]
  <https://splott.univ-gustave-eiffel.fr/fileadmin/redaction/SPLOTT/archives_seminaire_SPLOTT/2024_03_18_Seminaire_Splott_site.pdf>.
- eqasim-style synthetic populations feed an MIT-licensed Lyon **parcel** demand model (B2C only) [read]
  <https://github.com/Horizon-LEAD/irtx-parcels>. No eqasim goods or service vehicle module found.
- Open ETMV microdata: not found.

## United Kingdom

**Guidance**

- TAG M2.1 does not treat freight demand response and generally assumes total freight traffic is fixed, free to
  reroute [read] <https://assets.publishing.service.gov.uk/media/69a034423e672177d0bc7710/tag-unit-m21-variable-demand-modelling.pdf>.
  I found no TAG unit on building van or HGV demand models.

**DfT van think piece** (I. Williams, final 2026-03-09, published 2026-07-30) [read]
<https://assets.publishing.service.gov.uk/media/6a5e016aa2662d4563fe39d1/inclusion-of-light-goods-vehicles-in-a-national-freight-transport-model.pdf>

- UK van modelling lags well behind other vehicle types; the data are the main obstacle, not model design.
- Separate goods-carrying trips (freight model) from vans moving people and their tools (passenger model), and
  assign together. Van counts can only validate the sum.
- Model parcel and supermarket rounds separately; split depot legs ("stem") from delivery-area legs ("bush"); attract
  parcels by households plus jobs, groceries by households.
- National Highways' regional van matrices used the 2019–20 survey and a GPS sample of about 2% of vans, not
  representative; three purposes, with high stated uncertainty.
- London's 2010 Freight in London Model had three van purposes built on the 2003–05 survey.

**Surveys**

- 2003–05: trip diaries, 2,074 private vans (2003, two days) and 8,427 company vans (2003–05, three days), with
  origin and destination land use. 2008 (England) and 2019–20 (Great Britain) asked about usage, not trips [read, think
  piece above]. So the last national van trip diary is over 20 years old.
- 2019–20 primary use by vans: tools/equipment/materials 54%, goods delivery/collection 16%, private 16%. By mileage:
  61% and 24% [read]
  <https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/978087/van-statistics-2019-to-2020.pdf>.
  Purpose here is per vehicle, not per trip. Access to 2003–05 microdata: not established.

**London and city regions**

- The London highway model (LoHAM) holds van origin-destination matrices, but they cannot be split by purpose; a
  2025 study warns the freight values are indicative only [read]
  <https://crossriverpartnership.org/wp-content/uploads/2025/02/CRP-London-Freight-Flows-Study-Full-Report.pdf>.
- TfL's freight and servicing action plan says it intends to develop freight activity modelling [snippet]
  <https://content.tfl.gov.uk/freight-servicing-action-plan.pdf>.
- Telematics: GPS (Trafficmaster) matrices obtained through DfT have been used for HGV and van matrices, with low
  sample rates [snippet]
  <https://nsip-documents.planninginspectorate.gov.uk/published-documents/TR050006-000437-ES%20TR%20App%2012.1%20-%20TA%20App%2022%20-%20NSTM2%20LMVR%20Pt%201.pdf>.
  Current practice in Manchester, West Midlands or Scotland: not found.

## Netherlands

- A 2017 review of the national models found the passenger model (LMS) has no explicit vans (those under 5.6 m hide
  in car counts) and the freight matrix drops most vans. In the goods survey file, service vans make 85% of van
  trips, goods 10%, post/courier 5% [read]
  <https://significance.nl/wp-content/uploads/2019/03/2017-MDB-De-bestelauto-in-modellen-voor-verkeer-en-vervoer-tussen-wal-en-schip.pdf>.
  Whether this has been fixed since: not found.
- Rotterdam–The Hague regional model (2023-12-22): vans are about 1/6 of vehicle-km and wholly missing from the
  travel survey; car trips are scaled by hourly factors of about 1.05–2.14. Zero-emission zones are applied as matrix
  cuts (trucks −6%, all light traffic −0.9%) [read] <https://www.mrdh.nl/file-download/download/public/7985>.
- Its addendum reports loop counters classing long vans as medium trucks (6.2% on loops against 1.3% by camera on
  Rotterdam district roads) [read] <https://www.mrdh.nl/file-download/download/public/7987>.
- **MASS-GT / Tactical Freight Simulator** (TU Delft, Significance): used for a Rotterdam zero-emission zone study
  (2021) [snippet] <https://journals.sagepub.com/doi/10.1177/03611981211012694>. Public code last updated 2026-03-10;
  the overview repository says full access is by email request [read] <https://github.com/mass-gt/overview>.
  - Service module: linear trip ends from distribution-centre floor area, parcel depot area, jobs in five sectors
    and population; log-logistic gravity on time and distance cost; fixed shares 0.151 / 0.683 / 0.166 by period.
    Single trips, not tours [read]
    <https://github.com/mass-gt/tfs-harmony/blob/main/docs/Documentation%20MASS%20GT%20v3.pdf>.
- Zero-emission city logistics zones are live; reports put them in 18 to 29 municipalities [snippet]
  <https://theicct.org/zez-netherlands-path-to-cleaner-urban-freight-oct25/>. A one-year extension for Euro 6 vans
  (to 2029-01-01) was proposed and, as far as I found, not yet final [snippet]
  <https://www.zzp-nederland.nl/nieuws/internetconsultatie-geopend-over-langere-toegang-tot-nul-emissiezones-voor-euro-6>.

## Switzerland

Swiss LCV model, all [read] from <https://www.are.admin.ch/dam/de/sd-web/cDsqyav-c0qV/lcv-model.pdf> and
<https://github.com/AREschweiz/LCV_model>:

- Structure after Hunt and Stefan (2007): vans per job by sector, share active, tours per active van, next-stop
  logit (land use, jobs, population, cost), return-to-base logit, then a correction factor.
- Published numbers: e.g. 380 vans per 1,000 full-time jobs in construction, 73 in trade; weekday active share about
  0.59–0.63; 1.3–1.75 tours per active van.
- Data: 2013 vehicle survey; 3,874 vans with trip detail (1.2% of the fleet).
- Weaknesses: simulated km fall short of the survey, corrected by factors of 1.12–1.44; average daily traffic only
  (no time-of-day step found); no feedback with assignment; private vans and postal firms modelled elsewhere.
- A parcel model by Significance sits in the same repository. Calibrated 2023 national matrices are CC-BY 4.0
  [read] <https://doi.org/10.5281/zenodo.15755932>.

## Italy, Spain, Belgium

- **Rome (Nuzzolo, Comi and co-authors)**: commodity, then delivery, then vehicle tour models, calibrated on
  interviews with over 500 drivers and 600 retailers, around 2010–2014. Commodity-based at the top, with a
  separable tour part [snippet]
  <https://www.researchgate.net/publication/230821492_A_Delivery_Approach_Modeling_for_Urban_Freight_Restocking>.
- **City Goods (Gentile and Vigo, 2013)**: delivery generation by a hierarchical category index of economic activity
  and a gravity model that allows for tours; surveys of 2004–05 in ten Emilia-Romagna towns (over 1,700 premises)
  [read] <https://www.openstarts.units.it/handle/10077/8872>. Software availability and licence: not found.
- **Spain**: city strategies (Barcelona 2030) but no vehicle demand model found [snippet]
  <https://bcnroc.ajuntament.barcelona.cat/jspui/bitstream/11703/133285/1/2023529-RE_DUM-ESP-1.pdf>.
- **Belgium**: Transport & Mobility Leuven built a van and truck vehicle model linked to the Dutch BasGoed [snippet]
  <https://www.tmleuven.be/en/project/Alliance-Goods-Transport-model-vehicle-model-for-vans-and-lorries>. No Brussels
  or Flanders urban van model found.

## Nordic countries

- **Sweden**: commercial car traffic and trucks are outside the national passenger model and held as fixed matrices
  [read]
  <https://bransch.trafikverket.se/contentassets/7e1063efbcfd4b34a4591b0d4e00f855/2024/prognos-for-persontrafiken-2045--trafikverkets-basprognoser-2024.pdf>.
- Swedish van survey of 2022 (company-owned only, 10,000 questionnaires, 47% response): 70% craft/service, 11%
  agriculture, 9% distribution, 6% line haul; 76 km and 8 stops per driving day, 52 stops for distribution vans
  [read]
  <https://www.mynewsdesk.com/se/trafikanalys/pressreleases/maanga-laetta-lastbilar-transporterar-liten-godsvikt-3254462>.
- **Finland**: Helsinki's open model generates truck and trailer trip ends linearly from population, jobs, logistics,
  industry and shops, pivoting on a base matrix. Vans are 5.4% (AM), 7% (midday) or 4.4% (PM) of car demand plus a
  copy of the truck matrix [read] <https://github.com/HSLdevcom/helmet-model-system>.
- **Norway**: van survey for 2015 and 2018: 7.3 billion vehicle-km and 451 million deliveries in 2018 [read]
  <https://www.ssb.no/en/transport-og-reiseliv/landtransport/statistikk/transport-med-varebiler>. No urban van model
  found. **Denmark**: no van demand model documentation found.

## EU policy

- Regulation (EU) 2024/1679: by 2027-12-31 each urban node adopts a sustainable urban mobility plan including
  zero- and low-emission mobility with urban logistics, and promotes low-carbon urban freight delivery [read]
  <http://publications.europa.eu/resource/celex/32024R1679>. There are 431 nodes [snippet]
  <https://transport.ec.europa.eu/news-events/news/new-guidelines-improve-eu-sustainable-urban-mobility-planning-2026-06-11_en>.
- Implementing Regulation (EU) 2026/1554 (adopted 2026-07-09): first data due end 2027, then every four years [read]
  <https://transport.ec.europa.eu/news-events/news/commission-adopts-implementing-regulation-strengthen-sustainable-urban-mobility-through-harmonised-2026-07-09_en>.
  Its annex has **no freight or van indicator**; the vehicle stock indicator is passenger cars only. Trips may be
  estimated with a transport model [read]
  <https://transport.ec.europa.eu/system/files/2026-07/C_2026_4676_1_EN_annexe_acte_autonome_part1_v2.pdf>.
- France: the Constitutional Council struck down the abolition of low-emission zones on 2026-05-21 [snippet]
  <https://eleport.com/lez-and-zez-in-europe/>.
- Sustainable urban logistics plans: current legal status beyond the above not checked.

## Open data a package could use

| Country | Open or obtainable | Gaps |
|---|---|---|
| FR | SIRENE establishments [memory: open licence] | ETMV microdata not found open |
| UK | van survey tables, road counts with a van class, vehicle stock, MOT, premises list [read, think piece] | trip diary 2003–05; GPS data restricted |
| NL | national basic goods transport files incl. vans (access terms not checked) | travel survey omits vans |
| CH | 2023 road matrices, CC-BY [read] | jobs by zone and survey records not public |
| SE | 2022 van survey tables, XLSX [read] <https://www.trafa.se/vagtrafik/latta-lastbilar/> | private vans excluded |
| NO | van survey tables [read] | last data 2018 |
| FI | open model code with rates [read] | zone data not checked |
| IT, ES, BE | not established | not established |

Eurostat has a task force on van statistics with national pilots (Sweden, Poland, Croatia, Latvia), so more
comparable van data may appear [snippet]
<https://stat.gov.pl/en/experimental-statistics/public-services/light-utility-vehicles-survey-in-2023,16,1.html>.

## What this implies for scope

- Treat **service/trades vans** as their own segment; they are most of van use in the UK, Sweden and the Dutch data.
- Offer tours from vehicle surveys (the Swiss design) with a simple trip-based fallback, plus parcel rounds.
- Ship **named default parameter sets** with their country, year and source; Swiss, Dutch, Swedish and Finnish numbers
  give starting points (reuse terms to be confirmed, especially for the unlicensed Swiss repository and GPL code).
- Add what is missing everywhere cheap: time of day, calibration to counts with van misclassification in mind,
  handling of double counting with the person model, and zero-emission zone scenarios by segment.
