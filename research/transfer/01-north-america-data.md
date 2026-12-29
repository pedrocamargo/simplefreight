# US and Canadian open data on a commercial vehicle's day

28 December 2026. [read] = source read, [extract] = search extract only. Not legal advice.

## Findings

1. **No open, downloadable set of urban commercial vehicle diaries with industry, tours and stops was found in either
   country.** This is a bounded search, not proof.
2. **The best thing to read is SEMCOG's 2017 survey report (Detroit).** It publishes trip rates per employee by industry
   and describes a stop-level file (arrive and depart times, place type, activity, return to base) that SEMCOG holds.
3. **Fleet DNA gives open vehicle-day files** with stop counts and durations for delivery vans, service vans and trucks,
   under a permissive notice. It has no industry, jobs or zones.
4. **Texas reports** give trips per vehicle, destination land use and trip length, cargo and service vehicles apart.

Needs: 1 vehicle-days, 2 start time, 3 stops per tour, 4 next stop or trip length, 5 delivery tours, 6 stop minutes.

## Sources

| Source | Place, year; sample; unit | Needs | Access and licence |
|---|---|---|---|
| [SEMCOG CVS report][sem] [read] | 7 counties, 2017; 2,848 establishments, 1,769 truck diaries with trips, 10,456 stops, 500 GPS | 1 (Tables 49-50, p.61-62), 3 (Table 53, p.64), 4 (Table 52, trip minutes, p.63; authors say not to use directly), 2 (Fig. 31, trip starts, chart only) | Report open; no licence stated. Records not posted; [forecast page][semp] offers a request form for model data |
| [Fleet DNA CSVs][fdna] [read page, dictionary] | US fleets; 94 delivery vans (974 days), 36 delivery trucks (553 days) [extract]; vehicle-day | 3, 6, start and end time, daily distance. [Dictionary][dict] defines a vehicle-day table with `total_stops`, stop-duration statistics, `start_ts`; I did not open the CSVs to see which columns they keep | Direct download. [Notice][nlr]: "The user is granted the right, without any fee or cost, to use or copy the Data, provided that this entire notice appears in all copies of the Data", with credit to DOE/NLR/ALLIANCE. Commercial use not excluded; derived parameters not mentioned |
| [TxDOT technical summaries][tx] [read Waco] | 22 areas, 2003-2023; Waco: 75 firms, 326 vehicles (93 cargo, 233 service) | 1 per vehicle only (4.4 and 3.3 trips a day), 4 (trip length tables; destination land use, Table 4) | Reports open; no licence stated (disclaimer only). No microdata posted. Waco has no start time or stop duration table |
| [Seattle delivery activities][sea] [read metadata] | One downtown tower, 20 days; truck visit | 6 only: dwell, parcels per truck | Harvard Dataverse, "Creative Commons Zero v1.0 Universal". Commercial use and derived parameters allowed. Very narrow |
| [Phoenix courier logger data][phx] [read record] | Courier fleets, 2010-16; 1-second GPS | 3, 6 for couriers, after processing | Sample downloadable; full set via API still "being developed"; no licence stated |
| [California Vehicle Survey, TSDC][cvs] [extract] | 2013-2024; 1,700-2,900 businesses a round | Vehicles owned per business, not tours | Free registration; terms not read |
| [NYC synthetic truck tours][nyc] [read] | Tour per row with stop times | None for estimation: synthetic model output | CC BY 4.0 |
| Atlanta 1996 and Triangle 2010 surveys [extract] / [read][tri] | Older diaries | Unknown | No public records found; the Triangle one lacks both trip ends |

The Amazon routes and SANDAG are already known.

## Estimated models

[CMAP Commercial Services Vehicle Model report][cmap] (Chicago, 2023) prints coefficient tables, estimated from SEMCOG
2017 data and then calibrated with a small local survey.

## Not useful or not found

- **TSDC:** categories are household, transit and spatial; no commercial establishment diaries seen.
- **LiveWire:** needs an account; I found only Fleet DNA summaries and fleet test data relevant.
- **CA-VIUS:** vehicle inventory; access under a non-disclosure agreement [extract].
- **Canada:** no public trip file from the Canadian Vehicle Use Study [extract]; Ontario's Commercial Vehicle Survey is
  roadside intercity trucking; nothing for Montreal or Alberta; the Peel commercial travel survey report returned 403.
- **data.transportation.gov, ROSA P, METROFREIGHT, VREF, CIVIC:** no urban diary data turned up.
- **Portland, Seattle (PSRC), Phoenix, Florida, Ohio, Colorado:** no posted records found. Colorado's 2015-16 survey
  exists [extract]; whether it can be requested is not established.

## Not established

- SEMCOG's release terms. It gave the file to a consultant for Chicago, so it can be shared for some uses.
- Table 53's row labels are scrambled in text extraction, so read the PDF page before quoting stops per tour.
- Whether the public Fleet DNA CSVs are one row per vehicle-day, and how "stop" is defined. A stop in engine data may
  include traffic stops, so filter by duration.
- Whether fleets in Fleet DNA are representative: they are participating fleets, not a sample.
- Texas reports other than Waco.

[sem]: https://www.semcog.org/wp-content/uploads/2025/08/2017CommercialVehicleSurveyFinalReport20190319.pdf
[semp]: https://www.semcog.org/regional-planning-and-projects/transportation-mobility/travel-forecast/
[fdna]: https://www.nlr.gov/transportation/fleettest-fleet-dna
[dict]: https://docs.nlr.gov/docs/fy14osti/62572.pdf
[nlr]: https://www.nlr.gov/disclaimer
[tx]: https://www.txdot.gov/projects/planning/texas-travel-survey/interactive-visualizations-and-past-surveys.html
[sea]: https://doi.org/10.7910/DVN/UHYGAW
[phx]: https://www.osti.gov/dataexplorer/biblio/dataset/1863082
[cvs]: https://www.nrel.gov/transportation/secure-transportation-data/tsdc-cleansed-data/2024-california-vehicle-survey
[nyc]: https://zenodo.org/records/8000176
[tri]: https://raw.githubusercontent.com/Triangle-Modeling-and-Analytics/TRMG2/master/docs/commercial_vehicles.html
[cmap]: https://cmap.illinois.gov/wp-content/uploads/CMAP_CSVM_Final-Report.pdf
