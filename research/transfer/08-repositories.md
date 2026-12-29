# Data repositories: vehicle and tour level data (searched 28 December 2026)

## Findings
- No repository searched yielded open establishment-survey microdata with vehicle trips, or an estimated tour model. None of the data sets below gives stops per job by industry (need 1), so none replaces a local survey.
- **Best find: Optimise Prime, British Gas vans.** It is the only sizeable open trades/service van source found: trips with device id and timestamps, over 1,000 home-based electric vans, CC BY 4.0. Locations are postcode districts only.
- For parcels, **LaDe** is very large and has coordinates, but its licence tag and its card wording pull in different directions.
- The rest are small, narrow, lack locations, or their fields are not described in the metadata.

## Sources, ranked by use to the model
"Feeds" numbers are the brief's needs. [read] = the record, dictionary or API metadata; [extract] = search result only. Licences are quoted from the record.

| # | Source, place, year | Size, unit, vehicles | Tours rebuildable? | Feeds | Access; licence |
|---|---|---|---|---|---|
| 1 | [Optimise Prime](https://ukpowernetworks.opendatasoft.com/explore/dataset/ukpn-optimise-prime) and its [guide](https://ukpowernetworks.opendatasoft.com/api/datasets/1.0/ukpn-optimise-prime/attachments/202302_op_deliverables_d6_dataset_guidance_v4_pdf); GB, July 2021 to June 2022 | British Gas: about 300 rising to over 1,000 Vivaro-e vans; trips. Also a per-vehicle shift table (electric and combustion) [read] | Yes in time: device id, trip start and end times, miles, first half of start and end postcode. No coordinates, no job type | 1 (days worked per vehicle), 2, 3, 6 (gaps between trips), 4 as trip lengths | Azure storage, with access details on the portal page (I did not open it; account need unknown). "CC BY 4.0", <https://creativecommons.org/licenses/by/4.0/> [read] |
| 2 | [LaDe](https://huggingface.co/datasets/Cainiao-AI/LaDe) (Cainiao); 5 Chinese cities, 6 months | 10.7 million packages, 21,000 couriers [read]; vehicle type not stated on the card | Yes: courier id, delivery and pickup times, coordinates, 20-second trajectories | 2 (start hour), 4, 5, 6 (from intervals) | Direct. "license: apache-2.0", but "LaDe can be used for research purposes. Before you download the dataset, please read these terms." I found no terms text [read] |
| 3 | [London electric van trials](https://data.london.gov.uk/dataset/key-performance-indicators-of-freight-delivery-performance-with--2zwl6) (Gnewt), 2014 to 2016 | Three trials, parcel vans; raw XLSX (up to 3.6 MB) and data reports [read] | Unknown: fields not listed. Trial 1 holds "samples of electric van delivery trips" | Likely 3, 5, 6 | Direct. "Open Government Licence v3" [read] |
| 4 | [Fleet DNA](https://www.nlr.gov/transportation/fleettest-fleet-dna) (NLR, formerly NREL); USA, to 2014 or later | Vehicle-days: delivery vans 974 (94 vehicles), delivery trucks 553 (36), tractors 1,150 (70), refuse 387 (39), service vans only 29 (4) [read] | No: daily duty-cycle summaries, no locations. "Stops" are driving-cycle stops, not job visits | 2 (first timestamp), daily hours and distance | Direct CSV. The page states no licence [read]; a data.gov entry reportedly says CC BY [extract, page now 404] |
| 5 | [Modena last-mile GPS](https://zenodo.org/records/21717592), published 2026 | orders CSV 0.2 MB, positions CSV 9 MB; vehicle count not stated | Probably (GPS plus time windows); columns not seen | 3, 4, 6 if ids are there | Direct. "cc-by-4.0" [read] |
| 6 | [eCourier](https://rmit.figshare.com/articles/dataset/Courier_Trajectories_eCourier_dataset_/12356363/3); London, 8 weeks, year not stated | 9.9 million GPS points, couriers [read]; vehicle classes not stated | Likely; id fields not seen | 2, 3, 6 after stop detection | Direct, 1.1 GB. "ODC-By", <https://opendatacommons.org/licenses/by/summary/index.html> [read] |
| 7 | [Kampala sludge trucks](https://github.com/openwashdata/fslogisticskampala), 2015 | 33 vacuum trucks, 5,653 records [read] | Partly: number plate, date, time, coordinates, treatment plant; no dwell field | 1, 3, 4 for one service trade | Direct. CC BY 4.0 [read] |
| 8 | [Delivery route deviations](https://data.mendeley.com/datasets/kkwgfvmtxn/1); two unnamed countries, 2024 | One company; 20 MB XLSX | Stop sequences with driver id, arrivals, distances between stops; coordinates not confirmed; times relative to route start | 3, 5 (stops per route) | Direct. CC BY 4.0 [read] |
| 9 | [DT-CARGO](https://zenodo.org/records/16411298); Germany, 12 months | 54 heavy (N3) trucks, 4 fleets, 1.26 million km [read] | Tours from home-base returns; coordinates removed [extract] | 2, 3, 6 for heavy trucks | Direct, 9.7 GB. "odc-odbl" (share-alike) [read] |
| 10 | [Singapore commercial vehicle GPS](https://figshare.com/articles/dataset/_/9741035), 2019 | 47 MB zip: GPS, OBD, payload, fuel | Not described | Unknown | Direct. "Creative Commons Attribution 4.0 International" [read] |

## Looked at and not useful
- [Southampton Courier Rounds](https://zenodo.org/records/12549242): tiny, locations made fictitious [read].
- [TwentyForty eHGV](https://figshare.com/articles/dataset/_/35234818): 2 trucks, 12 days [read].
- [URBANE Barcelona](https://zenodo.org/records/18417198): small RFID parcel tracking files [read].
- Mendeley urban freight entries from [Fez](https://data.mendeley.com/datasets/f2kx4ch76r/1) (opinion survey) and [Cali](https://data.mendeley.com/datasets/82pygctzwn) (loading bays).
- Routing problem instances (4TU, Mendeley, DTU) and Hugging Face or GitHub "delivery" sets seen: synthetic, classroom or benchmark material, judged from titles.
- data.europa.eu hits: registrations and vehicle-km totals, no trip microdata.

## Not established
- Whether Optimise Prime's storage is still live, and what its terms are beyond the CC BY field.
- Column lists for sources 3, 5, 6, 10 (opening the files would have meant downloading).
- Harvard Dataverse refused the API (403) and was not retried; Kaggle was covered by web search only. DataCite queries stood in for Dryad, OSF, 4TU, DANS and IEEE DataPort, and matched few relevant records, so absence there is weak evidence.
- Lead outside this area: the DfT Van Survey 2019-20 (GB, over 19,900 vans) publishes tables [extract].
