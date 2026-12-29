# Parameters that simplefreight could take from elsewhere

28 December 2026. Ten search notes are in `transfer/`; this one says what they add up to. **[checked]** = read at the
source by us after the search; the rest is as the notes have it. Licences are our reading, not legal advice.

## Answer

- **No open set of tour records of businesses was found anywhere, and no estimated model with a licence to reuse it.**
- **Household travel surveys fill part of the gap for service and trades vans.** They ask people who drive to customers
  for all their trips. Three that we already had give 2,252 work tours, two of them under open licences.
- **Values estimated in one city held in another.** Those from Chicago's survey predicted the work stops of
  Toowoomba's nearly as well as Toowoomba's own (`trials/surveys/estimate.py transfer`).
- **The best new source is a year of trips of British Gas service vans** (CC BY 4.0). It needs a download.

## What agrees across places

The effect of a minute of travel on the choice of the next stop, per minute:

| Source | Value |
| --- | --- |
| Chicago, household survey 2018-19: vans and pickups, 231 stops | -0.085 (standard error 0.008) |
| Chicago, the same: trades by any vehicle, 244 stops | -0.095 (0.012) |
| Toowoomba, household survey 2019-20: all vehicles, 159 stops | -0.092 (0.020) |
| Switzerland, van survey 2013, construction and administration **[checked]** | about -0.08, converted by us from francs at 40 km/h |
| Sydney, service vans of its household survey, by stops in the tour | -0.082 (one stop) to -0.036 (five or more) |
| Quick Response Freight Manual, four-tyre vehicles **[checked]** | -0.08, of a gravity model |

The trial's made-up values were -0.08, so they were right about distance. They were wrong about **stops**: 3.0 to 3.7 a tour,
where the surveys have 1.2 (France) to 1.6 (Toowoomba, Chicago).

## By need

| Need | Best source | Licence and access |
| --- | --- | --- |
| 1 Vehicle-days per job | Swiss vans per job by industry, share in use and tours a day **[checked]**; Detroit's truck trips per job by industry (SEMCOG 2017, table 50) **[checked]** | None stated for either: trials only |
| 2 Start hour, home | Toowoomba's and France's household surveys; Chicago's | CC BY 4.0; Licence Ouverte 2.0; Chicago's to be checked. On disk |
| 3 Go on or go back | Our logit from Chicago's survey; British Gas trips for stops a day | As above; CC BY 4.0, download |
| 4 Next stop | Our logit from Chicago's survey, close to Sydney's and Switzerland's | As above |
| 5 Delivery tours | São Paulo's survey, already used. LaDe (parcels of couriers in five Chinese cities) | None stated; "apache-2.0" beside "research purposes" |
| 6 Minutes at a stop | The household surveys: median 48 to 66, mean 98 to 139 (Toowoomba, Chicago) | As above |

## Downloads that need the owner's yes

1. **Optimise Prime, British Gas vans**, July 2021 to June 2022: 300 to over 1,000 home-based vans; device id, start and
   end of each trip, miles, first half of the postcodes. "CC BY 4.0" **[checked]** on the
   [portal page](https://ukpowernetworks.opendatasoft.com/explore/dataset/ukpn-optimise-prime), which also gives the
   key to its storage. We haven't opened that, so its size and whether it still works are unknown. Gives needs 2, 3
   and 6, and trip lengths; postcode districts are too coarse for need 4.
2. **VISTA, Victoria's household survey**, 2012 to 2025: 32,000 households or more, files of 1 to 80 MB, "Creative Commons
   Attribution 4.0" **[checked]** on the
   [portal](https://opendata.transport.vic.gov.au/dataset/174fbf40-bef0-434a-8af0-891c7f3d2323). Vans and utes are modes and people have an
   occupation and industry, so it is Toowoomba's survey many times over. Gives needs 2, 3, 4 and 6 for trades.
3. **Van statistics of Great Britain**, 2019-20: tables only, Open Government Licence **[checked]**. A check, not
   parameters: 9 stops a day on average, 64% of vans make one stop and return, 5 stops for vans with tools.

Refused to automated readers, so a person would have to open them: Stefan's thesis on Calgary (2012) and Balbontin's
paper on Sydney (2023).

## What household surveys miss

- Professional drivers are left out or told to skip their rounds, so nothing here is for couriers or trucks.
- France records a round of visits as one trip: 232 rounds, median 3 stops. Its 1.2 stops a tour is too low.
- Vans are few: 44 tours in Toowoomba and 174 in Chicago.
- They say how a tour goes, not how many there are per job. Need 1 stays open for services.

## Truck trips per job don't transfer

Detroit's rates put small and medium trucks in worse places than the 1996 manual's: the error is 4 to 9% higher at Chicago's
counts of local trucks, and 10% in Toowoomba. For Chicago's large trucks it is 2 to 5% lower. What did carry over is that
**places with few people and jobs make more truck trips per job**, as the Swiss model has it for vans: the error falls by
about 10% in Toowoomba and 1 to 4% in Chicago. **Dense job areas make fewer**, which cuts it by 10% and 3% on São Paulo's
streets. Three times the trips where there are at most 100 people and 100 jobs per km², and half where there are over 3,000
jobs per km² and fewer than two people a job, does as well as the Swiss values in all three cities, and is free of their
licence. See `trials/chicago/README.md` and
`trials/toowoomba/README.md`.
