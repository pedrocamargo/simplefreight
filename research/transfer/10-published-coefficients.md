# Published coefficients for urban commercial vehicle tours

28 December 2026. [read] = source text read; [extract] = search extract only; [mine] = my arithmetic.

## Findings

1. **The best set is the Swiss LCV model (ARE, 2024)** [S1]. Vans, six industries, and almost exactly our form: a next-stop logit with log(population + g x jobs), a continue-or-return logit, and vehicle and tour rates. It gives needs 1, 3 and 4.
2. **Atlanta and Birmingham (GPS heavy trucks)** print full ALOGIT tables [S2]. **The Netherlands** prints heavy-goods tour formation [S3].
3. **Time coefficients disagree by about an order of magnitude**: about -0.005 to -0.09 per minute. Do not average them.
4. **None of these three has a smooth term for time back to base in next-stop choice.** It appears in Swiss end-of-tour and as detour or stop-to-destination time in Atlanta and Birmingham.
5. **Transfer evidence is thin.** I found no coefficient-level test of a next-stop model moved between cities.

## Next stop

| Source, vehicle | Variable | Coefficient as printed | About per minute [mine] |
|---|---|---|---|
| Swiss vans, by industry | generalised cost /100 CHF, to 50 CHF | -8.9 to -10.5 | -0.08 to -0.09 (a) |
| Atlanta trucks | main destination, minutes | -0.0152 | same |
| Atlanta trucks | intermediate stop, detour minutes | -0.0079 | same |
| Birmingham trucks | main destination, minutes | -0.0094 | same |
| Birmingham, round trips | origin to stop, minutes | -0.0049 | same |
| Birmingham, interzonal | origin to stop; stop to destination | +0.058; -0.067 | same |
| Dutch trucks | added generalised cost, EUR (45.12/h, 0.45/km) | -0.005 to -0.010 | -0.005 to -0.011 (b) |

(a) Cost is printed as 0.5553 CHF/km plus "0.4890 CHF/h" (p. 11). I assume per minute, and 40 km/h. (b) 40 km/h; chooses a shipment, not a zone.

### Swiss Table 6 (p. 18) [read]

C manufacturing, F construction, G trade, H transport (not post), N administrative services.

| | C | F | G | H | N | Other |
|---|---|---|---|---|---|---|
| Cost /100 CHF | -9.03 | -9.07 | -9.56 | -8.90 | -9.21 | -10.48 |
| Added above 50 CHF | 5.91 | 4.29 | 5.41 | 5.86 | 5.11 | 7.31 |
| Added, first trip | 0 | 0 | 1.35 | 1.27 | 0 | 0 |
| Jobs per resident weight (g) | 3.07 | 0.84 | 1.86 | 3.26 | 0.63 | 1.24 |
| Same postcode | 0 | -0.44 | -0.41 | -1.10 | 0 | 0 |
| Low density | 2.25 | 1.59 | 1.46 | 2.07 | 0.94 | 1.29 |
| Residential | 1.27 | 0.55 | 0.71 | 0.92 | 0.53 | 0.62 |
| Intermediate | 1.27 | 0.46 | 0.77 | 0.80 | 0.61 | 0.70 |
| Observations | 877 | 1223 | 1171 | 561 | 337 | 742 |

Reference: employment centre. Several g are not significant. They replace note 07's preliminary g.

## Go on or go back

**Swiss Table 7** (p. 20), utility of continuing [read]:

| | C | F | G | H | N | Other |
|---|---|---|---|---|---|---|
| Constant | -2.09 | -0.03 | 0.60 | 0.73 | -0.26 | 0.23 |
| Dummy, 2 stops counting base | 0 | -1.00 | -0.97 | -1.09 | -1.03 | -1.24 |
| ln(stops) | 1.48 | 0 | 0 | 0 | 0 | 0 |
| Cost back to base (presumably /100 CHF) | 0 | 0 | 0.42 | 0.51 | 1.42 | 0 |

No hours-worked term.

**Dutch trucks**, utility of ending, after the first shipment (Table 5) and later ones (Table 6), models A/B [read]:

| Term | First | Later |
|---|---|---|
| Constant | 1.68 | -2.53 |
| sqrt(tour hours) | -1.70 | 0.39 |
| Load share (squared first, linear later) | 5.47 | 3.29 |
| Distance to nearest unassigned shipment, km | - | 0.009 |
| ln(stops) | - | -0.91 |

## Stops, minutes, rates

| Measure | Value | Source |
|---|---|---|
| Swiss vans | 2.24 trips per tour (about 1.2 stops) | S1 p. 20 |
| Atlanta, Birmingham internal tours | 3.00, 2.26 stops per tour | S2 Tables 9-10 |
| Dutch trucks over 2 t capacity | 92% of tours direct | S3 Table 2 |
| San Diego establishment survey | 4.0 stops per tour; 38 min per stop; 226 min per tour; 0.25 tours per employee a day | S4 Table 1 |
| Swiss tours per active van a day | 1.30 to 1.75 | S1 Table 5 |
| Swiss share active, weekday | 0.59 to 0.63 | S1 Table 5 |

**Swiss vans per 1,000 full-time jobs** (Table 4), by NOGA/NACE section: A 38, B 138, C 63, D 172, E 158, F 380, G 73, H(49-52) 88, H53 247, I 12, J 14, K 14, L 60, M 28, N 126, O 75, P 5, Q 5, R 20, S 22.

## Transfer

| Test | Result |
|---|---|
| Calgary framework to Toronto-Hamilton (Ferguson 2012) [read, abstract page] | Partly re-built; flows "favorably correlated"; no statistics seen |
| Atlanta against Birmingham, separate estimates [read] | Main-destination time -0.0152 against -0.0094; stop models needed different terms |
| Dutch, estimated on half the carriers, applied to the rest [read] | Stop and distance distributions still match (coincidence ratio above 80%); same country |
| Service trip attraction across two US metros (Holguin-Veras and Kalahasthi 2021) [read, abstract page] | Transfer assessed; result and coefficients not seen |

## Sources

| | Place, year, unit | Access | Licence |
|---|---|---|---|
| S1 [Swiss LCV report](https://www.are.admin.ch/dam/de/sd-web/cDsqyav-c0qV/lcv-model.pdf) | Switzerland; 2013 vehicle survey; vans up to 3.5 t, goods and service | open PDF | none stated that I found |
| S2 [Georgia DOT 12-23](https://rosap.ntl.bts.gov/view/dot/31153/dot_31153_DS1.pdf) | Atlanta, Birmingham; ATRI truck GPS 2011; 55,606 and 25,766 main-destination observations | open PDF | none seen |
| S3 [Thoen et al. 2020](https://repository.tudelft.nl/file/File_1914ea58-8097-45b8-9b0a-8f9387ca0a62?preview=1) | Netherlands; carrier survey 2013-15; 515,810 shipment records | open PDF | "(c) 2020 Elsevier Ltd. All rights reserved." |
| S4 [SANDAG survey report](https://www.sandag.org/-/media/SANDAG/Documents/PDF/data-and-research/applied-research-and-performance-monitoring/surveys/commercial-vehicle-survey-report-2022.pdf) | San Diego 2022 | open PDF | not checked |

## Not established

- **Calgary (Hunt and Stefan) coefficients**, the most wanted: [Stefan's 2012 thesis](https://prism.ucalgary.ca/handle/1880/105794) and the Library and Archives Canada copy of a Calgary thesis refused me (403). A person with a browser can likely open them.
- Refused, unreachable or paywalled: Wang's Denver thesis (next stop and termination tables), Hunt's 2003 paper, Ruan et al., Khan and Machemehl, Gliebe et al. (Ohio), Sharman and Roorda stop durations, Nuzzolo and Comi.
- Start-hour and stop-duration models: none read.
- Leads: the Swiss 2013 LCV microdata (files LWE_2013_vehicle.csv and LWE_2013_transport.csv; access not checked); SEMCOG's commercial vehicle touring model files.
