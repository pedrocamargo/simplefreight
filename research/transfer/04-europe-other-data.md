# Open data: UK, Ireland, Nordics, southern and eastern Europe

Researched 2026-12-28. **[read]** = I saw it in the source (PDFs via pdftotext; web pages through a fetch tool's
rendering). **[extract]** = search summary only. No data file was downloaded or opened.

## Findings

1. **I found no open vehicle-day or tour records that can estimate the model** for any country in this area, apart
   from one small Italian parcel GPS file, not yet inspected.
2. **Published averages are the usable product.** Sweden 2022 gives the most: active share, stops per day by use,
   stops by receiver type. Great Britain 2019-20 gives stops per day and go-back patterns, under an open licence.
3. **One published tour-length logit:** Veneto 2018, CC BY article. It is number of trips per tour, not next stop or
   go on/go back.
4. **Nothing found** on start hour of tour, home start/end or minutes at a stop as usable parameters.

## Sources

| Source | What it has; needs fed | Access; licence |
|---|---|---|
| **Sweden, Lätta lastbilar 2022** (Trafikanalys). 10,000 company-owned light trucks, one measured day each, 47% response; trades/service included [read] | Active 62% of weekdays (Table 3.1). Stops per driving day: just over 8; distribution 52, agriculture 3. By receiver per vehicle-day: homes 4.5, construction sites 1.1, parcel agents 0.1, other about a third. 76 km per driving day; distribution 124, others about 60-70. Needs 1 (vehicle-days per vehicle), 3, 5 (partly), trip length (mean) [read] | Open report and XLSX tables. Licence: none stated in the report; site terms not found. Microdata: not found |
| **GB, Van Statistics 2019-20** (DfT). About 19,900 vans, private and company [read] | Stops per 24 h: all 9, business 9, private 7, delivery 18, tools/equipment 5 (VAN0309). Return/multi-stop patterns (VAN0306-0307): 64% make one stop and return. Time of day of *regular use*, not start hour (VAN0305). Needs 3 [read] | Direct download. gov.uk page: Open Government Licence v3.0 "except where otherwise stated", which allows commercial use. An "underlying data" ODS (7.9 MB) is listed; contents not checked, do not assume records |
| **GB van trip diaries 2003-05** (DfT) | Company vans, three days each; trip time, purpose, origin/destination, land use [extract]. About 8,427 company and 2,074 private vans (earlier note). Would feed 2, 3, trip lengths | Microdata: **not found** at the UK Data Service or elsewhere |
| **GB CSRGT** (HGVs only, so rigids and artics; continuing) | About 120,000 vehicle records and 1 million trip records [read, data.gov.uk]. Goods only, national | No open records; dataset licence "Not set" [read]. A 2009 assessment mentions an end-user licence for academics and consultancies [extract]; current route not confirmed |
| **Veneto, Italy** floating car data 2018: 1,592 vehicles, >35,000 tours [read] | Multinomial logit for 1, 2, 3, >3 trips per tour on warehouse employees, population, distance (Table 1); mean 3.3 trips. Needs 3 [read] | Article CC BY 4.0: https://www.mdpi.com/2673-7590/1/3/38. Data not released. Fit reporting is weak |
| **Modena parcel GPS** (Zenodo, 2026) [read] | Two CSVs (9.3 MB GPS, 0.2 MB orders), time windows. Fields, fleet size and period not stated. Couriers only; might give 3, 6 | Direct download, **CC BY 4.0**: https://zenodo.org/records/21717592 |
| **Norway, van survey 2018** (SSB). 12,000 vehicles sampled [read] | Annual totals: 87 million loaded trips; deliveries asked per trip, which SSB says respondents found hard. Needs 3, weakly | Notater 2019/31 open; SSB content **CC BY 4.0**, commercial use allowed [read]. Microdata for this survey: not found |
| **Thessaloniki** MASS-GT inputs (Zenodo) [extract] | Model inputs (parcel demand, lockers), not observed tours | CC BY 4.0: https://zenodo.org/records/14794704 |
| **Poland**, light utility vehicle pilot 2023 [read, page only] | XLSX and PDF on volumes and distances; contents not seen | Open; no licence on the page, only a copyright notice |
| **Rome** (Nuzzolo, Comi), about 500-600 driver interviews [read/extract] | Tour-order and delivery-zone logits exist in papers; **coefficients not retrieved** | Paper in Trasporti Europei 2012 no. 50 paper 7 (repository redirect not followed) |

## Terms for UK Data Service holdings

End User Licence [read]: "Research is defined as 'commercial' where a direct objective is to generate revenue and/or
where data are requested for sale, resale, loan, transfer or hire." And: "Any individual employed by, or undertaking
research for any organisation, may use data even if this entails monetary reward, where a public good results from
the use." Clause 2 requires permission for any other type of use; clause 4 bars passing on the data or datasets
derived from it except to registered users. Whether published coefficients count as derived datasets is not said.
Per-study conditions also apply. https://dam.ukdataservice.ac.uk/media/455131/cd137-enduserlicence.pdf

## Not established

- Denmark, Finland: no van diary data found (Denmark's truck survey excludes vans [extract]).
- Spain, Portugal, Greece (beyond the above), Ireland: nothing usable. Ireland's road freight survey starts at 2 t
  unladen [extract].
- TfL: no open van or freight trip data found.
- Latvia, Croatia pilots; CityLogin and other EU project data: not searched in depth.

## Links

- https://www.trafa.se/globalassets/statistik/vagtrafik/latta-lastbilar/latta-lastbilar-2022---rapport---2023-05-25.pdf
- https://www.gov.uk/government/statistics/van-statistics-2019-to-2020
- https://www.data.gov.uk/dataset/264d02d2-4c12-4ae6-929f-3609a52b1ecb/continuing-survey-of-road-goods-transport-csrgt
- https://www.ssb.no/transport-og-reiseliv/artikler-og-publikasjoner/transport-med-varebiler-2018
- https://www.ssb.no/en/diverse/lisens
- https://stat.gov.pl/en/experimental-statistics/public-services/light-utility-vehicles-survey-in-2023,16,1.html
