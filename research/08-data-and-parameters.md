# Data and parameters for a tour-based urban commercial vehicle model

Research notes, 2026-12-28. Scope: published parameters, open data and counts, with the US and Australia as reference
countries (Brazil and low-data methods are covered by other notes). Tags: [read] = source opened; [snippet] = search
result or abstract only; [memory] = not checked; [analysis] = my own reasoning.

## Findings

1. **Better than QRFM is plausible for structure, not yet demonstrated for accuracy.** Recent, complete tour-model
   parameters exist in open code. I found no study showing that a borrowed tour model plus counts beats a
   rate-and-gravity model in a city without a survey (searches, not a systematic review). The package would have to show
   this itself.
2. **Two open implementations matter for adopt-or-build.** San Diego's ActivitySim commercial vehicle model has
   coefficient files from a 2022 survey, but I found no licence file [read][sandag-repo]. MATSim has a generator of
   small-scale commercial tours that uses only open inputs, with German parameters in Java under the GPL
   [read][matsim-ssct] [read][matsim-pom].
3. **Rates are not tour parameters.** The best-documented generation models (NCFRP 37) give daily deliveries and service
   trips per establishment, with no vehicle class and no tours, mostly from the US Northeast [read][ncfrp37].
4. **Open urban tour microdata is nearly absent.** The one large open tour set I found is Amazon parcel routes (2018,
   five US metros, non-commercial licence) [read][amazon].
5. **Counts fix levels, not behaviour.** The published count-based methods start from a known or simulated tour set
   [read][fts] [read][sltc]. With classified counts alone, expect to identify a few scale factors per class and period,
   not rates, stops per tour and location choice separately [analysis].
6. **Establishments and jobs are the easy part** in the US and Australia; commercial vehicle tour behaviour is the hole.

## Published parameter sets

| Set | Year, place | Sample | Classes / content | Full tables? | Licence / access |
|---|---|---|---|---|---|
| San Diego CVM [read][sandag-repo] [read][sandag-cvm] [read][sandag-survey] | Survey 2022 | 2,697 establishment responses; 1,751 vehicle diaries from 467; 411 app drivers | Light, medium, heavy; attraction rates by industry and size, route generation, start times, next stop purpose and location, durations, terminals | Yes, CSV in repo | No licence file found |
| MATSim small-scale commercial [read][matsim-ssct] [read][matsim-rates] | Rates IVV 2005; tours KiD 2002, Germany | Not checked | Goods and business trips; rates per employee by sector and per inhabitant; stop durations | Yes, hard-coded | GPL |
| NCFRP Report 37 [read][ncfrp37] | Surveys to 2015; New York City, Albany region, US CFS | Freight-intensive attraction, NYC and Albany: 872; many sector STA samples under 35 | Freight trip attraction, production and service trip attraction by NAICS and employment; no vehicle class | Yes, main tables 9-15 and appendix B | National Academies copyright; reuse allowed for classroom and not-for-profit |
| Calgary tour model [snippet][hunt] [read][cmap] | Survey about 2000 | Just over 3,100 businesses; abstract cites about 37,000 tours, 185,000 trips | Light, medium, heavy [memory]; full tour chain | Paper paywalled; thesis page returned 403 to me [snippet][stefan] | Journal copyright |
| Phoenix GPS tour model [snippet][phoenix] | ATRI GPS, April 2011 | 20,000+ trucks, about 20,000 tours, 62,000 stops | Trucks; stops per tour, stop type, location, time | Coefficients not found | Chapter |
| Rotterdam MASS-GT [read][massgt] | Zuid-Holland | Not checked | Shipment-based tours, parcels, vans | Inputs on request from the author | Code GPL-2.0 |
| Freturb [snippet][freturb] [snippet][freturb-price] | French surveys, late 1990s | Not checked | Deliveries by activity; O-D by van, rigid, articulated | No | Paid: EUR 2,000 public, 6,000 private (2016 listing) |
| Gauteng GPS activity chains [snippet][joubert] | South Africa, 6 months | 30,000+ vehicles | Chain length and start time distributions | Paper | Journal |

Notes:

- NCFRP 37 also reports that a constant rate per employee is the right form in only a minority of industry sectors
  [read][ncfrp37]. San Diego likewise models trips per employee falling with establishment size [read][sandag-cvm].
- The publisher's site refused automated access; I read NCFRP 37 from a [third-party copy][ncfrp37].
- ITE and TRICS truck and van rates are proprietary [memory]. I did not check their current content.
- I found no published Australian urban commercial vehicle rate or choice-coefficient set. A search is not proof.

## Behaviour statistics that could serve as defaults or targets

| Statistic | Value | Source context |
|---|---|---|
| Stops per tour | 4.0 mean; 28% single-stop (app drivers 10.4) | San Diego 2022 [read][sandag-survey] |
| Trip length, stop duration | 9.5 miles; 37.9 minutes | San Diego 2022 [read][sandag-survey] |
| Tours per employee per day | 0.25 | San Diego 2022 [read][sandag-survey] |
| Daily trips per vehicle | cargo 4.4, service 3.3 | Waco 2021-22, 326 vehicles, 75 firms [read][waco] |
| Daily trips per vehicle | Toronto 1.5, Phoenix 5.5, Texas 8.1 | Surveys with different sector coverage [read][cmap] |
| Stops per tour, trucks | 6.8 | Sydney [snippet][sydney] |

The 1.5 to 8.1 range is partly sampling design [read][cmap]. A default borrowed blindly can be wrong by a factor of
several [analysis].

## Open microdata

| Data | What it is | Access |
|---|---|---|
| Amazon Last Mile Challenge | 9,184 parcel routes, 2018, Seattle, LA, Austin, Chicago, Boston [read][amazon] | Open, CC BY-NC 4.0, obfuscated locations |
| US VIUS 2021 public use file | Truck and van use per vehicle; not trips [snippet][vius] | Open download |
| DT-CARGO | 1.26 million km of truck speed and GNSS traces; not an urban stop set [snippet][dtcargo] | Open Database Licence |
| Texas commercial vehicle surveys | Summary reports, 2003-2023, many small and medium areas [snippet][txdot] | Reports open; no microdata found |
| KiD (Germany) | Vehicle diaries; MATSim uses KiD 2002 | Public use files for 2002 and 2010 are a free download from the KBA; only the 2010 scientific use file needs a contract [read, corrected 2026-12-28] |
| French urban goods surveys | Latest are from the 2010s [snippet][etmv] | No download found |
| Dutch CBS microdata | Road freight microdata under conditions [snippet][cbs] | Secure environment, accredited bodies, fees |
| UK van statistics 2019-20 | Published tables, 19,900+ vans [snippet][ukvan] | Microdata licence not found |

I found no downloadable Calgary microdata. A small package cannot plan on shipping estimation data; it can ship
parameters if the licence allows, and estimation code for cities that survey [analysis].

## Inputs a tour-based model needs: US and Australia

| Input | United States | Australia |
|---|---|---|
| Establishments | County Business Patterns: county and ZIP, industry by size; newest 2023, no release date for 2024 [read][cbp]. Open. Excludes non-employers [memory] | ABS business counts: industry by size; release of 18 Aug 2026, to June 2026 [snippet][abs26]; SA2 and LGA scope in the 2021-25 methodology [snippet][abs25]. CC BY [memory] |
| Jobs by zone and industry | LEHD LODES 8.5: census block, 2002-2024 for most states [read][lodes]. Open. Misses many self-employed [memory] | 2021 Census place of work by destination zone [snippet][dzn], TableBuilder, free [snippet][tb]. 2026 census results not yet out [memory] |
| Commercial vehicle fleet | VIUS 2021 [snippet][vius]; state registration tables, county detail from state agencies [memory] | BITRE Road Vehicles Australia, 31 Jan 2026: type by postcode, CC BY 3.0 AU [snippet][bitre] |
| Tour behaviour | No national source. San Diego 2022 [read][sandag-survey], Texas reports [snippet][txdot], Amazon routes [read][amazon] | Nothing open found. ABS vehicle use survey ended after 2020 [memory] |
| Classified counts | FHWA TMAS: 13 classes, 7,000+ permanent stations, public domain, record updated Oct 2025 [snippet][tmas]; state HPMS truck AADT [memory] | QLD: AADT with heavy vehicles to 2025, CC BY 4.0 [read][qld]. NSW: light/heavy at classifier stations, CC BY, with a data quality warning [read][nsw] [read][nsw-doc]. Other states not checked |
| Places (location within zones) | Overture and OpenStreetMap, both countries | Same |

Two cautions. A US Commerce order bans the noise infusion CBP relies on, and Census is still looking for a replacement
[read][cbp]. Count coverage is mostly on state roads, so urban screenlines often need local counts [analysis].

## Establishments from open places data

- Overture Places: mostly CDLA-Permissive 2.0; its own documentation warns of duplicates, many junk records and sparse
  attributes. No employee counts or industry-code mapping are described [read][overture].
- A vendor's check against registers in 31 cities (November 2026) found 32% of matched Overture places closed in the
  median city, against 19% for OpenStreetMap [read][mapricot]. It is not peer reviewed and covers only matched places.
- OpenStreetMap covers consumer-facing businesses better than industrial and B2B ones, and metros better than elsewhere
  [snippet][osm-de]. Those are exactly the truck generators.
- So use official counts for numbers and sizes, and places only to locate them inside zones [analysis].
- Synthesis: draw establishments from industry-by-size counts, rake to zonal jobs, keyed seeds per establishment
  [analysis]. POLARIS synthesises firms from County and ZIP Business Patterns [snippet][polaris]; San Diego's model has
  its own establishment step [read][sandag-cvm]; RSG's rFirm last changed in 2021 with no clear licence [read][rfirm].

## GPS and telematics

| Source | Gives | Terms |
|---|---|---|
| ATRI (US trucks) | GPS records; tours can be built | Licensed, free to DOTs and MPOs, restricted use; older listing [snippet][atri] |
| StreetLight | O-D matrices and metrics | A state DOT pays over USD 1 million a year [snippet][atri] |
| Geotab Altitude | O-D by vehicle class and vocation, fleet sample [snippet][geotab] | Quote only |
| INRIX, HERE, TomTom, Replica | Not established for commercial tours | No published prices found |

Heavy-truck telematics under-represent small service vans [analysis]. Treat all of these as optional inputs.

## Transferability evidence

| Case | Result |
|---|---|
| NYC delivery models applied to Seattle supermarkets | Very good; authors want wider testing [read][ncfrp37] |
| NCFRP 37 industry-sector models generally | No data to assess their transfer [read][ncfrp37] |
| Kerala and Jaipur, India | Varies widely by sector and size measure; better within a state [snippet][pani] |
| 24 metros on four continents (2026) | Tests transfer; numbers not obtained [snippet][amaral] |
| Calgary framework to Toronto-Hamilton | Some submodels kept, others new; simulated flows correlate well [snippet][ferguson] |
| Connecticut warehouses against ITE | Local rates 50-75% below ITE [snippet][crcog] |
| Southern California warehouses against ITE | Truck rates close, 0.66 local and 0.64 ITE [snippet][scaqmd] |

What transfers best is model form and structure; levels need local checking [analysis].

## Calibrating to classified counts

- **Freight tour synthesis, Denver** [read][fts]: entropy maximisation over 4,518 observed tour sequences. Error (MAPE)
  for daily flows was 112.6% for gravity (O-D pairs) and 52.5% for entropy without counts (tour flows). With counts by
  time of day, the overall tour flow error was 29.1% or 2.5%, depending on the weight on counts. The tour set was known
  and the noisy counts were simulated, so this is not a survey-free test. Count placement also matters
  [snippet][gc2019].
- **Screenline two-step, Singapore** [read][sltc]: clone or drop simulated tours, then update demand parameters. RMSE
  over mean observed flow fell from 0.55 to 0.23 in 13 iterations. There were far more distinct tour patterns (about
  161,000) than counts, so a penalty chosen by cross-validation was needed.
- **What a package should do** [analysis]: fix behaviour from a named donor set; calibrate only generation scale by
  class and period, plus at most a distance term; hold out some counts; report which parameters the counts cannot move;
  keep external and through trucks separate, since internal tour models exclude them [read][sandag-cvm].

## Not established

- Accuracy of a transferred tour model against QRFM in the same city.
- Calgary, Ohio and Phoenix coefficient tables; whether San Diego's authors permit reuse.
- Whether NCFRP 37 coefficients may ship inside a package used commercially. Ask the publisher.
- Australian open tour data; counts outside Queensland and New South Wales.
- Current prices for telematics products.

## Sources

[sandag-repo]: https://github.com/SANDAG/ABM/tree/main/src/asim-cvm
[sandag-cvm]: https://github.com/SANDAG/ABM/blob/main/docs/design/demand/cvm.md
[sandag-survey]: https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/commercial-vehicle-survey-report-2022.pdf
[matsim-ssct]: https://github.com/matsim-org/matsim-libs/tree/main/contribs/small-scale-traffic-generation
[matsim-rates]: https://github.com/matsim-org/matsim-libs/blob/main/contribs/small-scale-traffic-generation/src/main/java/org/matsim/smallScaleCommercialTrafficGeneration/data/GetGenerationRates.java
[matsim-pom]: https://github.com/matsim-org/matsim-libs/blob/main/pom.xml
[ncfrp37]: https://library.nationalmuseum.gov.ph/digital-collection/digi/NA02/2016/24602.pdf
[hunt]: https://econpapers.repec.org/RePEc:eee:transb:v:41:y:2007:i:9:p:981-1013
[stefan]: https://prism.ucalgary.ca/handle/1880/105794
[cmap]: https://www.cmap.illinois.gov/documents/10180/15634/RSG+Freight+Forecasting+Final+Report+April+2012.pdf/7a22debd-fb81-41e5-adfb-82d91ee39ab5
[phoenix]: https://nap.nationalacademies.org/read/22336/chapter/8
[massgt]: https://github.com/mass-gt/tfs-harmony
[freturb]: http://tmv.laet.science/modele/index.html
[freturb-price]: https://civitas.eu/tool-inventory/freturb
[joubert]: https://repository.up.ac.za/handle/2263/12791
[waco]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/waco-2022-commerical-vehicle.pdf
[sydney]: http://web.cecs.pdx.edu/~maf/Conference_Proceedings/Freight%20Distribution%20Tours%20in%20Congested%20Urban%20Areas%20-%20Characteristics%20and%20Implications%20for%20Carriers%E2%80%99%20Operations%20and%20Data%20Collection%20Efforts.pdf
[amazon]: https://registry.opendata.aws/amazon-last-mile-challenges
[vius]: https://www.census.gov/data/datasets/2021/econ/vius/2021-vius-puf.html
[dtcargo]: https://zenodo.org/records/16411298
[txdot]: https://ftp.txdot.gov/pub/txdot-info/tpp/survey/
[kid]: https://www.dlr.de/cs/en
[etmv]: https://splott.univ-gustave-eiffel.fr/fileadmin/redaction/SPLOTT/archives_seminaire_SPLOTT/2024_03_18_Seminaire_Splott_site.pdf
[cbs]: https://ec.europa.eu/eurostat/cache/metadata/en/road_go_esms_nl.htm
[ukvan]: https://www.gov.uk/government/statistics/van-statistics-2019-to-2020
[cbp]: https://www.census.gov/programs-surveys/cbp/data.html
[lodes]: https://lehd.ces.census.gov/data/
[abs26]: https://www.abs.gov.au/statistics/economy/business-indicators/counts-australian-businesses-including-entries-and-exits/latest-release
[abs25]: https://www.abs.gov.au/methodologies/counts-australian-businesses-including-entries-and-exits-methodology/jul2021-jun2025
[dzn]: https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs-edition-3/jul2021-jun2026/non-abs-structures/destination-zones
[tb]: https://www.abs.gov.au/statistics/microdata-tablebuilder/tablebuilder/dataset-help-information
[bitre]: https://data.gov.au/data/dataset/road-vehicles-australia-january-2026
[tmas]: https://catalog.data.gov/dataset/travel-monitoring-analysis-system-class
[qld]: https://www.data.qld.gov.au/dataset/traffic-census-for-the-queensland-state-declared-road-network
[nsw]: https://opendata.transport.nsw.gov.au/data/dataset/nsw-roads-traffic-volume-counts-api
[nsw-doc]: https://opendata.transport.nsw.gov.au/data/dataset/ef2b0bd2-db1e-48f3-9ea1-2bb9e6bc6504/resource/13d061b1-1606-49b5-b182-d36ce0801f14/download/rms-dataset-documentation-nsw-traffic-volume-counts_0.pdf
[overture]: https://docs.overturemaps.org/guides/places/
[mapricot]: https://mapricot.com/blog/overture-places-closed/
[osm-de]: https://annals-csis.org/Volume_43/drp/pdf/6262.pdf
[polaris]: https://polaris.taps.anl.gov/polaris/theory/freight_model/firm_synthesis.html
[rfirm]: https://github.com/RSGInc/rFirm
[atri]: https://cts-d10resmod-prd.oit.umn.edu/pdf/mndot-2023-02.pdf
[geotab]: https://altitude.geotab.com/news-and-releases/commercial-vehicle-data-planners-use-most/
[pani]: https://link.springer.com/10.1007/s11067-021-09530-z
[amaral]: https://ideas.repec.org/a/eee/transa/v204y2026ics096585642500480x.html
[ferguson]: https://www.sciencedirect.com/science/article/abs/pii/S0966692312001251
[crcog]: https://crcogct.gov/wp-content/uploads/2026/07/CRCOG_Task-4_Traffic-Assessment_FINAL_5.18.26-1.pdf
[scaqmd]: https://www.aqmd.gov/docs/default-source/ceqa/handbook/high-cube-warehouse-trip-rate-study-for-air-quality-analysis/finaltrucktripstudymsc072514.pdf
[fts]: https://publications.lib.chalmers.se/records/fulltext/217196/local_217196.pdf
[sltc]: https://arxiv.org/pdf/2108.05995
[gc2019]: https://econpapers.repec.org/RePEc:eee:transe:v:121:y:2019:i:c:p:63-83
