# Asia and the Pacific: data and estimated models (searched 2026-12-28)

[read] = I read the source; [extract] = search result only.

## Findings

1. **No open tour-level data for trades or service vehicles turned up** anywhere in the region.
2. **One directly relevant model: Sydney light commercial service vehicles** (Ellison, Teye, Hensher, ATRF 2015), free,
   with coefficients [read]. It covers needs 3 (as stops per tour) and 4 only.
3. **Japan has the only openly licensed official tables found** with goods-vehicle trip rates by industry. They are
   trips per vehicle, not tours.
4. Nothing found for New Zealand light vehicles, and nothing from the region gives start hours or stop durations for
   trades.

## Sydney model [read]

- Data: Sydney Household Travel Survey work trips by light commercial vehicle; 2011 Census jobs. 4,749 stop
  observations, 2,609 tours.
- Stop choice (Table 1, p. 7): generalised time per minute by tour type, 1 to 5+ stops: -0.0819, -0.0687, -0.0539,
  -0.0394, -0.0359. Size: ln population 0.0202; ln jobs by industry: agriculture/mining 0.0178 (z 1.24), manufacturing
  0.0311, wholesale/retail 0.0747, accommodation/food 0.0839, transport/warehousing 0.0690, finance 0.0422, public
  administration 0.0341, other services 0.0519. Construction has no coefficient.
- Upper (district) level (Table 3, p. 8): logsum 0.66 to 0.83 by tour type; inner city 0.60.
- Stops per tour (Table 4, p. 9): constants 1 stop 1.7834, 3 stops -0.4458, 4 stops -1.0938 (2 and 5+ show none);
  logsum 0.5528 (z 1.59); occupation terms -0.30 to -0.47.
- Cautions: size is a sum of separate logs, not ln(weighted sum); no term for minutes back to the end point;
  generalised time includes running cost at an unreported value of time; goods carrying is excluded; no generation,
  start hour or dwell.
- Licence: none stated.

A follow-up, Balbontin, Hensher, Ho (2023), *Transportation Research Part E* 171, estimates LCV destination choice by
stop number [extract]. The journal version is paywalled. The working paper ITLS-WP-22-15 is listed as open access
[extract] but refused my fetch (403). **Worth opening in a browser.**

## Sources

| Source | What, size | Needs fed | Access; licence |
|---|---|---|---|
| Sydney LCV model, 2015 | Above | 3, 4 | Free PDF; none stated |
| Japan road traffic census, vehicle OD owner survey, 2021 [read page] | National; about 1.175 million vehicle responses [extract]. Tables: trip rate by industry, private/commercial, weekday/holiday, all or operating vehicles (table 21); trip length by cargo (22); parking place (20) | 1 per vehicle, 4 partly | Excel on e-Stat; commercial use allowed, CC BY 4.0 compatible (below) |
| Wellington WTSM 2013, note TN4 [read] | Fleet-tracking matrices; trip-end rates by population and job sector (Table 10), gravity parameters (Tables 11-12, 17); trucks (medium and heavy) | Size weights, trip length | Free PDF; none stated |
| LaDe, Cainiao couriers, 5 Chinese cities, May-Oct 2022 [read] | About 21,000 couriers; stops, times; 11.5 to 26 parcels per courier-day | 4, 5 (couriers only) | Hugging Face; licence conflicts (below) |
| Beijing instant-delivery riders, 2020 [read] | 986 riders, 79,648 waves; routes are reconstructed; two-wheelers | Little | Figshare; "CC BY 4.0"; derived from a competition release |
| Singapore heavy truck survey; Jing MIT thesis 2018 [read record] | Tour-chaining choice models | 3, trucks | Free PDF; "MIT theses are protected by copyright"; coefficients not read |
| Seoul truck and courier tour models, 2014-2017 [extract] | Next-stop, stop duration, departure time submodels | 2-4, 6 | Journals; coefficients not seen |
| Korea KTDB truck survey, 5-yearly [extract] | Truck attributes, stops, loads; microdata said to be shared | 2, 4 if obtained | Terms not found |
| Sydney Commercial Vehicle Survey 1991-92 [read, Taylor and Ogden 1997] | 9,946 questionnaires, 24,882 trips; light class includes couriers and trades | Old | Data not open |
| Perth Commercial Vehicle Survey 2021 [read] | Establishments plus 7-day GPS | 1-6 | Not published |
| ABS Survey of Motor Vehicle Use, ended June 2020 [extract] | Vehicle km and business use; no tours | Levels only | TableBuilder by subscription |
| BITRE truck telematics [extract] | Heavy vehicles only | None | Restricted |

**Licence quotes**
- e-Stat [read, https://www.e-stat.go.jp/terms-of-use]: "コンテンツは、どなたでも以下の１）～６）に従って、複製、公衆送信、翻訳・変形等の翻案等、自由に利用できます。" and "商用利用も可能です。" Edited use must say it was edited.
- LaDe: the paper says "This dataset is licensed under a CC BY-NC 4.0 International License"; the Hugging Face card says
  apache-2.0 and "LaDe can be used for research purposes." Treat as non-commercial.

## Not established

- Values in the Japanese tables (spreadsheets not downloaded), and whether they separate vans or light trucks. The
  Tokyo goods movement survey (e-Stat 00600520) was not examined.
- Balbontin's parameters; Jing's and the Seoul coefficients; KTDB access.
- New Zealand: no light commercial trip or stop figures from EROAD, the Ministry of Transport or Auckland.
- Victoria, Queensland, New South Wales: no newer open commercial vehicle survey or parameters found. NSW household
  travel survey page refused (403).
- India, Indonesia, Philippines, Vietnam, Taiwan: only freight generation papers and person surveys surfaced; no tour
  parameters for service vehicles. JICA reports were not opened.

## Links

- https://australasiantransportresearchforum.org.au/wp-content/uploads/2022/03/ATRF2015_Resubmission_29.pdf
- https://ses.library.usyd.edu.au/bitstream/handle/2123/29338/ITLS-WP-22-15.pdf
- https://ideas.repec.org/a/eee/transe/v171y2023ics1366554523000303.html
- https://www.mlit.go.jp/road/ir/ir-data/census_visualization_carR3/index.html
- https://ltp-consultation-2024-34.gw.govt.nz/assets/Documents/2021/10/TN4-2013-Commercial-Vehicle-Model-v5.pdf
- https://arxiv.org/html/2306.10675v3 , https://huggingface.co/datasets/Cainiao-AI/LaDe-D
- https://arxiv.org/pdf/2507.11584
- https://dspace.mit.edu/handle/1721.1/119334
- https://pure.uos.ac.kr/en/publications/empirical-comparison-of-tour-and-trip-based-truck-travel-demand-m/
- https://www.ktdb.go.kr/eng/contents.do?key=245
- https://australasiantransportresearchforum.org.au/wp-content/uploads/2022/03/1997_Taylor_Ogden.pdf
- https://www.researchsociety.com.au/news-item/19880/bridging-the-gap-combining-surveys-and-gps-to-understand-commercial-vehicle-movements-in-western-australia
