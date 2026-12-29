# Western Europe: open data and estimated models for van and truck tours

[read] = I read the source. [extract] = search extract only.

## Findings

1. **Switzerland has a published, estimated tour-based van model with nearly our structure.** ARE, *Establishment of the Swiss LCV model*, 18 October 2024, with code and parameter CSVs on GitHub [read].
2. **I found no open trip-level or tour-level microdata** from the seven countries, apart from the German KiD public use files already known. The KBA page lists no wave after 2010 [read].
3. **France's 2011 van survey recorded tours** (two days, stops, stop time); I found no microdata.
4. Nothing usable from Belgium, the Netherlands, Luxembourg or Austria.

## The Swiss model

Data: BFS van survey (LWE) 2013 (a 2023 round exists [extract]). 3,874 vehicles with a detailed one-day diary, 11,473 shipments plus 830 summarised tours [read]. Vans up to 3.5 t owned by firms, service and trades included. Postal and courier firms are modelled separately. Segments are the owner's industry: C manufacturing, F construction, G trade, H transport, N administrative and support services, other.

| Need | What is published (report page) | Values |
|---|---|---|
| 1 Vehicle-days | Vans per 1,000 full-time jobs, 20 industries (Table 4, p15); share active and tours per active van (Table 5, p16) | F 380 vans per 1,000 jobs, G 73, C 138. Weekday active 0.59 to 0.63. Tours 1.30 (H) to 1.75 (other) |
| 2 Start hour, home base | Not given | |
| 3 Go on or go back | Binary logit: constant, two-stops dummy, log(stops), cost back to base (Table 7) | Mean 2.24 trips per tour; rho-squared 0.08 to 0.15. No hours-worked term |
| 4 Next stop | Zone logit: cost (piecewise, break at 50 CHF), extra first-leg term, same-postcode constant, land-use constants, size = population + b x jobs (Table 6, p18) | Cost per 100 CHF -8.9 to -10.5; extra above 50 CHF +4.3 to +7.3; jobs/pop 0.63 to 3.26; 337 to 1,223 observations; rho-squared 0.26 to 0.43 |
| 5 Delivery tours | Separate parcel model (Appendix B and audit report) | Not read |
| 6 Stop minutes | Not found in the technical report's model modules | |

Cautions before transfer:
- Next stop has no term for cost back to the end point.
- Size is total jobs, not jobs by industry.
- Cost is in CHF. The report gives 0.5553 CHF/km and "0.4890 CHF/h" (p11). The hourly figure looks like a per-minute one; I did not confirm which.
- Trips are scaled by 1.12 to 1.44 to match observed daily km (Table 8).

**Access:** direct. **Licence:** none stated (GitHub reports `license: null`; no licence file; none in the report). The federal general terms say "Any reproduction requires the prior written consent of the copyright holder." ([terms](https://www.admin.ch/gov/en/start/terms-and-conditions.html)) [read]. ARE's own terms page did not load. So commercial reuse is not established.

## France: SDES van survey 2011

About 25,000 vans, 62% usable returns [read, quality report]. All vans, trades included. The questionnaire has a two-day diary for professional use: one line per trip or tour with origin, farthest commune, purpose (tools, materials, deliveries, hire-and-reward, site visits, breakdown calls), km, total duration, number of loading/unloading points, loading time, weight [read]. Hire-and-reward users also give stops and mean stop time. Would feed needs 1, 3 and 6 and trip lengths.

Published: six zip files of detailed results, including "Parcours" (77 KB) and "Utilisation" (165 KB) ([page](https://www.statistiques.developpement-durable.gouv.fr/enquete-sur-lutilisation-des-vehicules-utilitaires-legers-en-2011)). Not opened; probably tables, given their size. **Licence:** the site's legal notice says "sous licence ouverte telle que décrite dans le décret n°2017-638" and that material "peuvent être réutilisées à des fins commerciales et sans versement de redevances" unless stated otherwise, with source and update date cited ([mentions légales](https://www.statistiques.developpement-durable.gouv.fr/mentions-legales)) [read].

## Other sources

| Source | Unit, content | Access, licence | Use |
|---|---|---|---|
| Swiss LWE 2013/2023 microdata (BFS) | Vehicle-day diaries with trips | On request under data protection contract [extract] | Would allow full estimation |
| France TRM survey | Truck-week, about 65,000 vehicles; trips, goods [read] | No open microdata found | Heavy goods only |
| France ETMV urban goods surveys | Firm, tour surveys | No open data [extract] | None |
| Austria van survey ([guide](https://statistik.at/fileadmin/pages/2019/LUV_Erlaeuterungen.pdf)) | One day: main purpose, number of trips and stops, km [read]; sample about 10,000 [extract] | None found | Possible stops per trip |
| Dutch CBS | Van km tables by industry, CC BY 4.0; microdata restricted [extract] | | Totals only |
| [MASS-GT tfs-harmony](https://github.com/mass-gt/tfs-harmony) | Service and construction van module: logistic distance decay [read] | GPL-2.0; no parameter values found in the repo listing I filtered | Little |
| Belgium truck OBU GPS | 30 s truck positions, used by UCLouvain | Permission from Viapass [extract] | None open |
| Hamburg firm survey (TUHH thesis, 2021) | 7,153 light vehicles, 345 firms [extract] | [Thesis](https://tore.tuhh.de/handle/11420/10451); data not found | Not read |
| MiD regular business trips | Person trips | Via BASt, fee [extract] | Not vehicle tours |
| Luxembourg STATEC, Swiss GTE | Heavy goods only; totals [extract] | | None |

## Not established

- Contents of the French zip files; microdata access through a research data centre.
- French figures for stops per tour or minutes per stop.
- Dutch goods-tour coefficients (Thoen et al. 2020, [TU Delft](https://repository.tudelft.nl/record/uuid:31c9e57f-d763-40c8-bb35-baa792943835)): not read. A lead for delivery tours.
- Mobilithek's catalogue was not browsed.

## Links

- Report: https://www.are.admin.ch/dam/de/sd-web/cDsqyav-c0qV/lcv-model.pdf
- Code and parameters: https://github.com/AREschweiz/LCV_model
- French questionnaire: https://www.statistiques.developpement-durable.gouv.fr/media/2093/download?inline

- KiD: https://www.kba.de/DE/Statistik/Forschungsdatenzentrum/Datenangebot/Kraftfahrzeugverkehr_in_Deutschland/kraftfahrzeugverkehr_in_deutschland_node.html
