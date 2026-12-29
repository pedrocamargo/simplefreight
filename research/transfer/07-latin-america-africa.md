# Transferable parameters: Latin America and Africa

Researched 2026-12-28. [read] = source opened; [extract] = search result only. Needs: 1 vehicle-days, 2 start hour and
home, 3 stops per tour, 4 next stop or trip length, 5 delivery tours, 6 minutes at a stop.

## Findings

1. **I found no open tour microdata and no estimated urban tour model** with next-stop or go-home coefficients.
2. **Medellín is the only source found on service vehicles** (freight OD 2017-18 and household OD 2017). It gives
   generation, mode, time at the customer and time window, but no tours.
3. **Gauteng GPS papers publish the best tour-shape numbers** (start hour, stops per chain, stop duration, km), but
   pool light delivery and heavy vehicles, with no purpose or class, and the GPS data is private.

## Medellín service trips [read]

Moreno-Palacio, González-Calderón et al., conference slides, 2019 ("preliminary results"), no licence stated.
https://www.metrans.org/assets/upload/4-3%20moreno%20palacio%20ppt-0.pdf

- Producers: 107 service establishments sampled of 4,429. 4.9 service trips per establishment per day; mean shift
  9.6 h; 2.2 h (132 min) per service; typically 08:00-17:00 (slides 11, 13).
- Mode of service trips: motorcycle 54.4%, car 21.1%, van 6.4%, pick-up 2.1%, small truck 0.6%, other 13.8%
  (slide 13).
- Production per establishment per day (slide 16): employees^0.464; or 0.108 x m2.
- Attraction, 70 receiving establishments (slide 17): 0.005 x employees; 0.058 ln(employees); 0.029 ln(m2). The fits
  are weak (F 3.7 to 15.6).
- Household OD 2017 asked about services and deliveries at home, by type and mode (slide 8). Motorcycles make 39% of
  home services and 51% of home deliveries; pick-ups/vans 2% and 1%.

Feeds needs 1 and 6. The full paper (Transportation Research Part E 160, 102649, 2022) reportedly has over 30
production and attraction models [extract]; its access and coefficients were not seen. Use with caution.

## Gauteng and other South African cities

**Joubert and Axhausen 2011** [read, preprint "in press"]:
https://repository.up.ac.za/handle/2263/12791. "All rights reserved" (Elsevier). 31,053 heavy and light commercial
vehicles, January-June 2008; a stop is ignition off; chains split at stops over about 5 h.
- Stop duration: Weibull, shape 0.4860, scale 37.91 min; 90% are 179 min or less (p. 3-4). Need 6.
- Start hour of stops and of chain ends: histograms only (Fig. 8); about 75% of activities start 08:00-17:00.
- Activities per chain: peak between 5 and 10; 25% have 4 or fewer, about 60% have 5-15 (Fig. 5, abstract). Need 3.
- 89% of chains last 24 h or less.

**Trent and Joubert 2022** [read]: https://doi.org/10.1016/j.jtrangeo.2022.103350. Licence: "This is an open access
article under the CC BY-NC-ND license (http://creativecommons.org/licenses/bync-nd/4.0/)." About 16,000 vehicles,
March 2010-2014. Chains mostly inside the area, 2014: median/mean km 77/123 Gauteng, 52/98 Cape Town, 60/95 eThekwini
(Figs 9-11). In-area km per activity, median/mean: 7.17/13.55 Gauteng, 5.52/9.76 Cape Town (Fig. 12). Need 4, roughly.

I found no data deposit for either.

## Sources

| Source | Unit and size | Service vehicles | Needs | Access; licence |
|---|---|---|---|---|
| Medellín freight OD 2017-18 [read slides] | establishments; 107 + 70 for services | yes | 1, 6 | microdata not found; none stated |
| Medellín household OD 2017 [read slides; portal extract] | households | home services and deliveries | 1 (per household) | portal datosabiertos.metropol.gov.co returned 502; a mirror says "No License Provided" [extract] |
| Medellín freight study [extract] | 2,947 establishments, 2,950 cordon vehicles | goods | 1, 5 | paper; raw data not found |
| Gauteng GPS papers [read] | chains, above | mixed, unlabelled | 2, 3, 4, 6 | papers open to read; data private |
| Bogotá freight characterisation 2015 and 2020 [extract] | intercept interviews, establishments at generators | not established | possibly 2, 5, 6 | reports on observatorio.movilidadbogota.gov.co and simur.gov.co refused or dropped my fetches. A mirror gives CC BY-SA 4.0 for the mobility survey dataset; freight files not confirmed |
| Mexico City freight OD 2017, UNAM [extract] | vehicle interviews | goods; distribution trips by class and hour | 2 | web tables at giitral.iingen.unam.mx (certificate error, not opened); no microdata or licence found |
| Quito freight trip generation, 2020 [extract] | establishments | not established | 1 | journal paper |
| Santiago GPS stops, UAI 2024 [extract] | food delivery trucks | no | 6 | paywalled; 4 min stop-detection threshold |
| Buenos Aires, IDB study [extract] | routes | goods | 2, 3 weakly | 403; mean route 7 h 15 min |
| São Paulo (held already), Brazil generation models | see ../12-brazil.md | goods | 1 | as noted there |

## Found nothing usable

- **Chile:** no SECTRA urban commercial vehicle survey or parameters surfaced.
- **Peru, Uruguay, Rosario:** no tour data or rates.
- **Brazil beyond ../12-brazil.md:** nothing new on Rio, Curitiba, Campinas, Fortaleza or Brasília with tour
  parameters; only theses on vehicle choice, fiscal documents and GPS stops [extract].
- **Cali, Barranquilla:** no freight or service establishment rates.
- **MIT km2:** neighbourhood maps; no downloadable data set found [extract].
- **Kenya, Ghana, Nigeria, Morocco:** driver interviews, counts and descriptive studies; no tour rates [extract].
- **Egypt:** JICA's 2002 Cairo masterplan had truck intercept and cargo company surveys; databases not published as far
  as I saw [extract].

## Not established

- Columns and licence of the Medellín household files; whether service and delivery answers are in them.
- Contents of the Bogotá reports, the likeliest remaining lead in Latin America.
- Whether the Gauteng start-hour histograms exist as tables elsewhere (they can only be read off the figure here).

## Other links

- Medellín freight study: https://doi.org/10.1186/s12544-018-0290-z
- Bogotá: https://observatorio.movilidadbogota.gov.co/movilidad-en-cifras/volumenes-de-carga
- Mexico City: https://giitral.iingen.unam.mx/Estudios/EOD-Carga-02.html
- Santiago: https://pure.uai.cl/en/publications/estimation-of-stops-of-last-mile-delivery-vehicles-an-application/
- Cairo: https://openjicareport.jica.go.jp/pdf/11824547_30.pdf

Lead outside this area: US service trip attraction models, https://doi.org/10.1016/j.tre.2021.102301.
