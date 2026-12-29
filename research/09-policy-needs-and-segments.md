# What cities need from an urban commercial vehicle model, and which traffic matters

Research notes, 2026-12-28. **[read]** = source opened and it says so; **[snippet]** = search result or summary only.
"My calc" = arithmetic I did on a source's numbers. Judgements are labelled as such.

## Findings

1. **The segment is large.** Vans and trucks are about 1 in 6 vehicle km on urban roads in Great Britain and about
   1 in 5 in London. In the US trucks alone are 7.7% of urban VMT. Their share of emissions and congestion cost is far
   above their share of distance, and in one Sydney motorway appraisal they carry 46% of user benefits.
2. **It is mostly vans, and mostly not parcels.** In Britain 61% of van mileage is by vans whose main use is carrying
   tools, equipment and materials; 24% is delivery or collection of goods of all kinds. Parcel delivery alone is a
   low single-digit share of urban traffic at most.
3. **Van growth is real but not uniform.** British van miles rose 23% from 2015 to 2025, but only 5% on urban roads.
4. **Judgement: most strategic policy questions need good class matrices by time of day, not tours.** Tours earn their
   cost for zone-based or per-day charges, zero-emission zones, depot charging and land-use changes that alter tour
   length. Curb space, micro-hubs and consolidation need routing or operational simulation, which a static tour-based
   demand model cannot honestly provide.
5. **Judgement: much commercial travel is in cars.** In Germany 62% of commercial vehicle km are driven by passenger
   cars. A package defined by vehicle type must say how it divides work travel with the person model.

## 1. Size

### Share of vehicle km

| Place, year | Vans / LCV | Trucks | Note |
|---|---|---|---|
| GB urban roads, 2025 (motorways excluded) | 14.6% | 1.6% | [read] [TRA0104], my calc |
| GB all roads, 2025 | 17.2% | 4.8% | [read] [TRA0104], my calc |
| London, 2017 | 16% | 3% | [read] [London plan] |
| US urban, 2023 | not separable | 7.7% (3.7 single unit, 4.0 combination) | [snippet] [VM-1], my calc |
| Australia, all roads, 2023-24 | 22.9% | 8.2% (4.7 rigid, 3.5 articulated) | [read] [BITRE], my calc |
| US, 12 to 13 urban areas, about 2000 | commercial vehicles of all kinds 6 to 18% | | [read] [CamSys] |
| Germany, national, 2010 | commercial travel of all kinds 27.4% | | [read] [KiD] |
| Paris region, about 2018 | urban road freight 8% of distance | | [snippet] [Coulombel] |

The CamSys range covers 12 categories, some of which (school bus, taxi, rental car) are outside our scope.

### Growth

| Series | 2015 (or 2014-15) | Latest | Change | All traffic |
|---|---|---|---|---|
| GB vans, all roads, bn vehicle miles | 47.8 | 58.8 (2025) | +23% | +7% |
| GB vans, urban roads | 16.2 | 17.0 (2025) | +5% | +2% |
| GB HGVs, urban roads | 2.3 | 1.9 (2025) | -17% | +2% |
| Australia LCV, bn vehicle km | 48.5 | 59.5 (2023-24) | +23% | +4% |

GB rows are [read] [TRA0104]; Australia [read] [BITRE]. Urban van share in GB was 12.0% in 2005 and 14.1% in 2015, so
much of the urban rise predates 2015.

Causes named for London, where van km rose 54% from 1993 to 2017 while HGV km fell 6% [read] [London plan]: growth of
service and construction employment, population, industrial land pushed outward (longer trips) and online shopping.
The plan presents these as coinciding or likely factors, not a measured decomposition. I found no decomposition.

### Peak traffic

GB 2025 weekdays: 07:00-09:00 holds 15.8% of daily van traffic, 13.9% of HGV and 13.6% of car traffic; 16:00-18:00
holds 15.7%, 9.4% and 16.8% [read] [TRA0308], my calc. Applying these all-road profiles to the urban mix (my
approximation), vans are about 17% of urban vehicles in the AM peak and 14% in the PM peak, HGVs 1.6% and 0.9%.
Delivery-and-collection vans peak 07:00-16:00 rather than in the evening [read] [van survey].

### Emissions, congestion, safety, road wear

- London inventory (2019): LGV plus HGV give 31 to 39% of road NOx, 27 to 31% of road PM2.5 and 25 to 30% of road CO2
  [read] [Clean Cities]. In 2013 freight and servicing: 17% of vehicle km, 33% NOx, 29% PM2.5, 23% CO2 [read]
  [London plan].
- Paris region: freight is 8% of distance and 36% of pollutant damage [snippet] [Coulombel].
- US urban areas, 2024: trucks are 5% of delay hours and 13% of congestion cost [read] [UMR].
- London 2015-2017: HGVs, under 5% of vehicle km, were involved in 25% of pedestrian and 63% of cyclist deaths
  [read] [London plan].
- Road wear: US heavy trucks cause at least 91% of wear with about 11% of miles (an advocacy estimate) [snippet]
  [UCS]. A small California town study gives refuse vehicles about 6.8% and other trucks 1.9% of pavement impact
  [snippet] [San Anselmo]. I found no reliable city-wide share by vehicle class. Vans are negligible in axle-load terms
  [memory].

## 2. What van travel is

GB survey, 2019-20, 3.8 million vans, share of annual mileage by the van's **primary** use [read] [van survey]:

| Primary use | Mileage share | Stops per day |
|---|---|---|
| Carrying equipment, tools, materials (services and trades) | 61% | 5 |
| Delivery or collection of goods (includes parcels) | 24% | 18 |
| Private, non-business | 8% | 5 |
| Recreation, holidays | 4% | 4 |
| Transporting other people | 2% | 7 |

- 64% of vans make one calling point and return to base; 17% make several stops and return once. Delivery vans are the
  exception, with 60% multi-stop [read] [van survey].
- Privately kept vans (24% of mileage) split about 35% work with tools and 35% private [read] [van survey].
- Commuting is **not** separated: the survey classes the vehicle, not each trip. Not found elsewhere.
- UK government evidence from 2009 had the same order: servicing 58% of LGV distance, delivery 29% [read] [last mile].
- Germany: 62% of commercial vehicle km are by passenger cars; trucks of all sizes 35% [read] [KiD].

## 3. E-commerce, meals, groceries

**How big.** The claim that parcels drive urban van traffic is weakly supported.

- Vienna 2019 counts: parcel carriers 0.8% of vehicles, tradespeople 6.0% [read] [Conversation]. Counts, not km, and
  funded by the Austrian Post.
- GB upper bound (my calc): 24% of van miles (all delivery) x 14.6% of urban traffic = about 3.5% of urban vehicle km.
  Parcels are a part of that. Gig delivery in private cars is not counted.
- Twin Cities, modelled: parcel delivery 27.7 million annual VMT against 3,871 million for in-person shopping [read]
  [Met Council].
- Chicago, modelled: parcel trucks 0.4 million miles against shopping at 18.2 million, itself 6% of VMT, so parcels
  are roughly 0.1% (my calc) [read] [Stinson].
- Meal and grocery delivery as a share of city vehicle km: **not found**.

**Delivery rates.** US: 2.5 online deliveries per person per 30 days in 2017, 5.4 in 2022; up at all incomes, most
below $50,000 [read] [NHTS]. Higher income still raises participation and the delivery-to-shopping ratio: in one US
model households under $50,000 are less likely to order online, and over $200,000 more likely [read] [Stinson].
Frequency peaks at ages 35 to 44 and is lowest at 75+ (Oregon) [snippet] [Oregon fee].

**Substitution.** Bay Area: deliveries replace a vehicle shopping trip for 12% of purchases and add to one for 9%
[read] [Spurlock]. NHTS 2022: people attributing fewer trips to deliveries had 0.9 more deliveries and 0.1 fewer daily
trips [read] [NHTS]. A review leans to substitution with no consensus [snippet] [review].

**How models do it.** Household or person delivery frequency (ordered logit on income, household, access), then parcels
assigned to carriers and depots, then delivery tours. Examples: POLARIS in Chicago [read] [Stinson]; MASS-GT's parcel
module [snippet] [MASS-GT].

## 4. Policy questions

Minimum model: **M** = vehicle-class trip matrices plus multiclass assignment; **T** = tours (each vehicle's stops);
**R** = routing optimisation or operational simulation. The "minimum" column is my judgement.

| Question | Real case and how it was answered | Model must respond to | Min. |
|---|---|---|---|
| Road pricing, truck tolls | NYC congestion toll: regional model held deliveries fixed; truck cuts came only from through trips rerouting [snippet] [NYC EA]. After launch, sources report fewer large trucks and more vans [snippet] [NYC obs] | Toll and value of time by class, route, vehicle size, time, charge per day | M; T for per-day charges and size switch |
| Low and zero emission zones | Rotterdam: tour-based simulator with vehicle choice and hubs: +0.25% vehicle km, 90% lower GHG inside [read] [Rotterdam ZEZ]. London: compliance forecasts by vehicle type, e.g. 85% of vans [snippet] [ULEZ] | Which tours touch the zone, fleet mix, cost of compliance | T plus a fleet model |
| Truck bans and routes | Melbourne inner west no-truck zones and curfews from Dec 2025; displacement disputed [snippet] [curfews]. Calgary penalises non-route links in a tour model [snippet] [Calgary] | Banned links by class and period | M |
| Night / off-hour delivery | NYC: receiver participation turned into truck trips, run in the regional model [snippet] [OHD]; that work warns of unstable assignment results | Receiver acceptance (from surveys), period shift | M by period |
| Curb and loading zones | Seattle-area research simulates curb allocation and dwell times [snippet] [curb] | Arrivals by block and hour, dwell, double parking | R |
| Micro-hubs, consolidation | NYC pilot: city reports 3,000+ truck trips replaced [snippet] [NYC hubs]. Rotterdam simulation [snippet] [MASS-GT] | Stop density, sequence, transfer, bike range | R (T for demand) |
| Electrification, charging | Munich: agent simulation of dwell-based charging [snippet] [Munich]. Seattle: depot demand siting study [snippet] [ICCT] | Daily km per vehicle, dwell place and time, depot | T |
| Industrial land, warehouses | South Coast California rule counts warehouse truck trips [snippet] [SCAQMD]. London links outward industry to more van km [read] [London plan] | Trips by land use and floor space, origin location | M; T for distances |
| New roads and bridges | WestConnex, Sydney: class benefits from the traffic model (section 6) [read] [SGS] | Volumes and time savings by class | M |
| Pavement | Axle-load counts by truck class [snippet] [San Anselmo] | Truck volumes by axle class | M |
| Noise | EU CNOSSOS needs light (with vans), medium, heavy, two-wheeler flows [snippet] [CNOSSOS] | Volumes by class and period, speed | M |
| Safety | London targets HGV exposure and van injuries [read] [London plan] | HGV and van flows by link and hour | M |
| Peak van and truck reduction target | London: 10% fewer lorries and vans entering central London in AM peak by 2026 [read] [London plan] | Volumes by class and period, retiming, consolidation | M to monitor; T or R to forecast |

## 5. What the planned package could answer (judgement)

**Gravity trip matrices already good enough**, if calibrated to classified counts: new roads and bridges, truck route
bans, pavement loading, noise, link-level safety exposure, base-year emissions by class, simple tolls as route choice.
The team's current method fails here mainly on data and parameters (1996 rates, fixed hourly shares, one scale factor),
not on being trip-based. Vans doing services also mostly make few stops.

**A simple tour model with static assignment adds honest value** for: cordon or area charges paid once a day; who is
affected by a zone (a tour with any stop inside); daily km distributions for electrification screening and coarse depot
charging; delivery and service distances responding to where depots, industry and customers locate; keeping vans and
trucks consistent across periods.

**Only partly, and it should say so:** zone compliance and fleet turnover (needs a fleet or vehicle choice model);
retiming and off-hour delivery (static periods, behaviour from surveys); substitution of trucks by vans or bikes (needs
data few small cities have).

**Cannot:** curb and loading space, double parking, micro-hub and consolidation design, routing efficiency, queues and
reliability, charging load by hour at a site.

**Comparative accuracy.** A Seoul study found tour- and trip-based truck models about equally accurate, with the tour
model needing much more data [snippet] [Seoul]; a Singapore study found the trip-based model poor at reproducing
observed vehicle flows [snippet] [Singapore]. Both abstracts only. This evidence does not by itself justify tours.

## 6. Harm from leaving them out or doing them badly

- **Appraisal.** In the WestConnex Updated Strategic Business Case as tabulated by SGS, light and heavy commercial
  vehicles carry $9.48bn of $20.55bn user benefits (46%; my calc) [read] [SGS]. SGS, reviewing for the City of Sydney,
  called the unexplained business and light commercial benefits a major concern. A weak commercial model can therefore
  move a large part of a benefit-cost ratio.
- Britain's 2015 roads strategy attributes 56% of user benefits to business and freight together, including business
  car travel, and on strategic rather than urban roads [snippet] [RIS1].
- **Toll forecasts.** A US synthesis reports truck forecasts as more variable than light-vehicle ones [snippet]
  [NCHRP 364].
- **Validation.** Peer-reviewed Sydney work states that omitting commercial vehicles can weaken prediction [snippet]
  [Sydney LCV]. I found **no controlled test** measuring how much assignment error or benefit error comes from omitting
  or poorly modelling them. We could run that test ourselves on an existing city model.

## 7. Implications for scope (judgement)

1. Core segments: service and trade vans; goods delivery vans; rigid trucks; articulated trucks; with external and
   through trips. Parcels an optional part of goods delivery, not the headline.
2. State the boundary with the person model: private and commuting van use, and work travel by car.
3. Ship defaults and calibration for hourly profiles and classes; this is where the current hand method is weakest.
4. Make the unit a vehicle-day with stops, but expect short chains for services and long ones only for delivery.
5. Do not claim curb, micro-hub or routing capability.

## Not established

Commuting share of van travel; meal and grocery share of vehicle km; a city-wide road-wear share by class; urban van
share for the US, Germany, France or Australia; a measured cause split of van growth; a controlled omission-error test;
how NYC's model treated commercial vans (mta.info refused the download).

## Sources

Reference links used above (URLs are listed in the plain-text file).

[TRA0104]: https://assets.publishing.service.gov.uk/media/6a0b7be9f7c2e79c33db9143/tra0104-miles-by-vehicle-and-road-type.ods
[TRA0308]: https://assets.publishing.service.gov.uk/media/6a0b7ea0fcae986635db9142/tra0308-traffic-distribution-by-time-of-day-and-selected-vehicle-type.ods
[van survey]: https://assets.publishing.service.gov.uk/media/62455bc3e90e075f1088f630/van-statistics-2019-to-2020.pdf
[London plan]: https://content.tfl.gov.uk/freight-servicing-action-plan.pdf
[VM-1]: https://www.fhwa.dot.gov/policyinformation/statistics/2023/vm1.cfm
[BITRE]: https://www.bitre.gov.au/sites/default/files/documents/australian-infrastructure-and-transport-statistics--yearbook-2024--january-2025.pdf
[CamSys]: https://rosap.ntl.bts.gov/view/dot/16213/dot_16213_DS1.pdf
[KiD]: https://www.kba.de/DE/Statistik/Forschungsdatenzentrum/Datenangebot/Kraftfahrzeugverkehr_in_Deutschland/downloads/download_kid_2010_ueberblicksbericht.pdf?__blob=publicationFile&v=2
[Coulombel]: https://www.sciencedirect.com/science/article/abs/pii/S1361920918300646
[Clean Cities]: https://cleancitiescampaign.org/wp-content/uploads/2024/11/Towards-achieving-zero-emission-freight-in-London.pdf
[UMR]: https://static.tti.tamu.edu/tti.tamu.edu/documents/mobility-report-2025.pdf
[UCS]: https://blog.ucs.org/dave-cooke/trucks-cause-the-lions-share-of-road-damage-and-their-industry-wants-you-to-keep-paying-for-it/
[San Anselmo]: https://www.sananselmo.gov/DocumentCenter/View/25279/VIF-Study-2019
[last mile]: https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/777682/fom_last_mile_road_freight.pdf
[Conversation]: https://theconversation.com/dont-blame-parcel-delivery-vans-for-clogging-up-city-traffic-look-to-the-tradies-123776
[Met Council]: https://metrocouncil.org/Transportation/Publications-And-Resources/FREIGHT/2024-Urban-Freight-Distribution-Study/2024-Part-I-Report-E-Commerce-Trends-and-Sustainab.aspx
[Stinson]: https://www.osti.gov/servlets/purl/1579195
[NHTS]: https://nhts.ornl.gov/assets/NextGen%20NHTS_Newsletter_Issue5_071524.pdf
[Oregon fee]: https://rosap.ntl.bts.gov/view/dot/89547/dot_89547_DS1.pdf
[Spurlock]: https://escholarship.org/content/qt4bj8r4nx/qt4bj8r4nx.pdf
[review]: https://www.tandfonline.com/doi/pdf/10.1080/01441647.2021.1961917
[MASS-GT]: https://www.researchgate.net/publication/391680599_MASS-GT_an_empirical_model_for_the_simulation_of_freight_policies
[NYC EA]: https://www.mta.info/document/110786
[NYC obs]: https://www.nature.com/articles/s44407-025-00037-2
[Rotterdam ZEZ]: https://civitas.eu/sites/default/files/2021_TRR_Simulation-if-the-impacts-of-a-zero-emission-zone-on-freight-delivery-patterns-in-Rotterdam.pdf
[ULEZ]: https://www.hatf.org.uk/wp-content/uploads/2022/10/hatf-response-to-tfl-consultation-on-ulez-and-road-user-charging.pdf
[curfews]: https://primemovermag.com.au/west-gate-tunnel-projects-truck-curfews-draw-mixed-reactions/
[Calgary]: https://www.researchgate.net/publication/245561433_Urban_Commercial_Vehicle_Movement_Model_for_Calgary_Alberta_Canada
[OHD]: https://rucore.libraries.rutgers.edu/rutgers-lib/26534/
[curb]: https://urbanfreightlab.com/wp-content/uploads/2023/10/Simulation-based-analysis-of-different-curb-space-type-allocations-on-curb-performance.pdf
[NYC hubs]: https://www.nyc.gov/html/dot/html/pr2026/microhubs-reduced-truck-trips.shtml
[Munich]: https://link.springer.com/article/10.1186/s12544-026-00807-3
[ICCT]: https://theicct.org/wp-content/uploads/2024/04/ID-121-%E2%80%93-Seattle-fleets_final-v2.pdf
[SCAQMD]: https://www.dlapiper.com/en-us/insights/publications/2021/06/understanding-californias-south-coast-aqmd-warehouse-indirect-source-rule
[SGS]: https://www.cityofsydney.nsw.gov.au/-/media/corporate/files/2020-07-migrated/files_r/report-sgs-westconnex-business-case-final-report-160204.pdf?download=true
[CNOSSOS]: https://pp.bme.hu/tr/article/download/38155/22639/210296
[Seoul]: https://link.springer.com/article/10.1007/s12205-017-0868-3
[Singapore]: https://www.sciencedirect.com/science/article/abs/pii/S1569190X20301465
[RIS1]: https://assets.publishing.service.gov.uk/media/5fd0fffcd3bf7f305cb6034a/Exploring_the_economic_benefits_of_strategic_roads-document.pdf
[NCHRP 364]: https://transportation.ky.gov/Planning/Documents/Estimating%20Toll%20Road%20Demand%20and%20Revenue.pdf
[Sydney LCV]: https://www.sciencedirect.com/science/article/abs/pii/S0965856416303081
