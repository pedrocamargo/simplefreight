# Service and trades vehicles: open data and estimated models

28 December 2026. [read] = source read; [extract] = search extract only.

## Findings

1. **No ready-to-copy tour coefficients for trades vehicles were seen.** An estimated Sydney model exists, but I did not
   see its tables.
2. **The best open data is the Victorian household survey (VISTA).** It asks non-professional drivers to record all their
   work travel, has van and ute as modes, and has occupation and industry. CC BY 4.0.
3. **Household surveys differ, and the rule decides their use.** Victoria and New Zealand keep a plumber's work trips.
   Britain drops work trips in commercial vehicles.
4. **For trips received per business** there is New York service trip attraction, as a function of employment.
5. **Britain's van survey** gives published stop counts, including vans carrying tools.

## Household surveys

| Survey | People who drive for work | Vehicle; occupation/industry | Access; licence |
| --- | --- | --- | --- |
| **VISTA** (Victoria, 2012 on; 32,000+ households) | "Professional drivers" (move goods or people) record personal travel only. Others record all work travel [read][vfaq] | Van and ute driver modes; ANZSCO and ANZSIC, 2 levels [read][vstop][vper] | Direct CSV; CC BY 4.0 [read][vista] |
| **Queensland HTS**, incl. **Toowoomba 2019-20** | Not found | Not found | Direct ACCDB; CC BY 4.0 [read][qld] |
| **NZ HTS** | Professional drivers' work trips left out; plumbers' and district nurses' all recorded [extract][nz] | Not checked | Microdata access and licence not found |
| **US NHTS 2022** | Asks: regularly drives for job; work location (fixed, varies, drive/travel for work); vehicle used for business (delivery, rideshare, other; days in 30) [read][as22] | Van, SUV, pickup, other truck [read][cb22]; occupation not seen | Public files; licence none seen |
| **US NHTS 2017** | A workshop report says personal-vehicle commercial trips were not reported [read][ec] | Four job categories [read][ug17] | Public files; licence none seen |
| **Germany MiD 2017** | Separate day summary: any work travel (e.g. tradesman, doctor), main purpose incl. customer service and care, number of trips, km, main mode incl. company car and truck to 3.5 t. No times or places per trip [read][midq] | Not checked | On application; terms not found. The old clearing house closed end 2024 [extract] |
| **Toronto TTS 2016** | Commercial drivers, incl. travelling salesmen, need not report all work trips [read][tts] | Not checked | Not checked |
| **UK/England NTS** | Excludes trips "made in a commercial vehicle in the course of work" and professional drivers [read][nts] | Not useful | Registration; commercial use needs owner approval [extract][ukds] |
| **Sydney HTS** | Work-related business includes people with no fixed workplace, e.g. plumbers [extract] | Not checked | Published tables CC BY [extract]; unit records not established |

NHTS 2022 counts (unweighted) [read][cb22]: 1,502 people regularly drive for work; 334 work "drive/travel"; 1,301 have
a varying location; 1,402 vehicles used for business. Whether their work trips are all in the trip file: not found.

## Models and other sources

| Source | What it gives (need) | Access; licence |
| --- | --- | --- |
| **Ellison, Teye, Hensher 2017**, Sydney light commercial service vehicles [read abstract][ell] | Tour generation, tour type, area and zone choice, from HTS work trips and 2011 census (needs 1-4) | TR Part A 96:79-89; coefficients not seen |
| **Balbontin et al. 2023**, Sydney, data 2007-2014 [extract][balb] | Destination choice by stop count (need 4) | Working paper ITLS 22-15; site refused (403) |
| **RPI service trip attraction**, New York City and Capital Region, 277 establishments [read][rpi] | Service visits per job per day 0.017-0.025 across seven US cities; per establishment about 0.36-0.52; visit 95 minutes mean (NYC 108, Albany 70; 198 observations); vans most frequent (needs 4-6) | Slides open, none stated; NCFRP 37 has the equations |
| **GB van survey 2019-20** [read][van] | Stops per day: all vans 9, carrying tools and materials 5, delivery 18; 64% of all vans make one stop and return; time bands; 54% of vans mainly carry tools (needs 2, 3) | Report and tables open; OGL v3.0 [read][vanp] |
| **Reiffer et al. 2022**, KiD 2010 against MiD 2008 [read][rei] | Highly mobile workers are missing or under-reported in the household survey; median first trip 7:00 (commercial) against 9:00 | Paper; SAGE terms |

## What VISTA could feed

- Need 1: work-vehicle days per worker by industry and occupation.
- Need 2: start hour; start at home or work.
- Need 3: stops per tour.
- Need 4: trip lengths. Public geography is coarse (LGA), so a zone-choice logit is not possible.
- Need 6: time at stop.

Limits: one-day diaries, probably under-reported stops; tradespeople not identified as such beyond occupation codes; the
number of van and ute work tours in the files is unknown until someone downloads them.

## Not established

- Unit counts of work trips by van or ute in any survey.
- Coefficients of either Sydney model, or of the RPI service models.
- Queensland's rule and fields; professional-driver rules in Brazil; NHTS 2017 diary wording.
- MiD public-use terms.
- Time-use surveys: nothing found that records vehicle or route during work.
- NREL Fleet DNA service vans: 4 vehicles only [extract], not useful.

## Links

[vista]: https://opendata.transport.vic.gov.au/dataset/174fbf40-bef0-434a-8af0-891c7f3d2323
[vfaq]: https://www.vic.gov.au/vista-information-survey-participants
[vstop]: https://opendata.transport.vic.gov.au/dataset/victorian-integrated-survey-of-travel-and-activity-vista/resource/570b1e8a-bfa3-4406-a4cb-0619cfb20a2f
[vper]: https://opendata.transport.vic.gov.au/dataset/victorian-integrated-survey-of-travel-and-activity-vista/resource/6a963ad0-fe4e-4303-a15d-9a1322557cf1
[qld]: https://www.data.qld.gov.au/dataset/queensland-household-travel-survey-series/resource/174897fb-4080-46a0-bd94-0095d95c75a4
[nz]: https://www.transport.govt.nz/area-of-interest/public-transport/new-zealand-household-travel-survey
[as22]: https://nhts.ornl.gov/assets/2022/doc/2022%20NextGen%20NHTS%20Annotated%20Survey.pdf
[cb22]: https://nhts.ornl.gov/assets/2022/doc/codebook.pdf
[ec]: https://nhts.ornl.gov/assets/2018_NHTS_Workshop_E-Circular_238.pdf
[ug17]: https://nhts.ornl.gov/assets/NHTS2017_UsersGuide_04232019_1.pdf
[midq]: https://www.mobilitaet-in-deutschland.de/archive/pdf/MiD2017_Fragen%C3%BCbersicht.pdf
[tts]: https://dmg.utoronto.ca/wp-content/uploads/2022/06/2016TTS_Questionnaire_Online.pdf
[nts]: https://www.gov.uk/government/statistics/national-travel-survey-2024-technical-report/chapter-6-glossary-and-definitions
[ukds]: https://datacatalogue.ukdataservice.ac.uk/studies/study/5340
[ell]: https://ideas.repec.org/a/eee/transa/v96y2017icp79-89.html
[balb]: https://ses.library.usyd.edu.au/handle/2123/29338
[rpi]: https://www.metrans.org/assets/upload/1-4%20ramirez-rios%20ppt-0.pdf
[van]: https://assets.publishing.service.gov.uk/government/uploads/system/uploads/attachment_data/file/1065072/van-statistics-2019-to-2020.pdf
[vanp]: https://www.gov.uk/government/statistics/van-statistics-2019-to-2020
[rei]: https://publikationen.bibliothek.kit.edu/1000146435/148779139
