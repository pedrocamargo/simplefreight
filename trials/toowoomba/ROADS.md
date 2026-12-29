# Why cars and rigid trucks miss the counts

28 December 2026, `roads.py`, on `runs/gravity_types` (copy: `runs/roads`), same demand, no feedback. "Cars" are all
light vehicles. Model / count is for light and rigid; rigid counts are less scheduled buses.

## What it is

- **No matching error.** All 34 sites are on the right road and in both directions, and the posted speeds agree with
  the census within 6 km/h. But 11 sites have a "2021" count taken in 2020.
- **Rigid trucks: mostly demand.** They are too few on the outer roads (north 0.70, south 0.62, west 0.62) and too many
  at the west edge of the city (Bridge, Taylor and James together 1.24). Light vehicles there are 0.96, 1.03, 0.75 and
  1.05. The screenlines are sums of counted roads, not full cuts.
- **Cars: mostly the split between roads**, except in the west (short) and south-west of the centre (Anzac Avenue and
  Ruthven Street 1.20).
- **No clear network error explains the big misses.** No one-way or connectivity error was seen, and without turn bans
  the fit is the same.
- **Connectors don't explain the misses** (`connectors.py`, then [fix/FIX.md](fix/FIX.md)). 16 of the 56 zones that a count
  cuts have 40 or more rigid trucks a day on another side of it than their land suggests, but moving them there doesn't
  help. Carrington Road looked the clearest, as about 30% of zone 284 is west of the count and joins the road east of it.
  That land is a housing estate that leaves by Hursley Road only (checked on the raw map), so its trips wouldn't pass the
  count either. The zone was split in a copy, for 88 households: the fit is the same. Not applied to the model.
- **Streets that are not in the network don't matter here.** 41% of the km of residential streets are missing, but as links
  that no trip would use, taken out after the connectors were placed (the model's notebook 03).

| Site | Light, rigid | Likely cause and evidence | How sure |
| --- | --- | --- | --- |
| 38585 Cecil Plains Rd | 1.51, 1.40 | Count year, in part. The 2021 value is of 2020; 2022: 0.99, 0.88. But cars were as few in 2018 and 2019 (1.28, 1.44), so 2022 may be the odd one | Medium |
| 32014 Carrington Rd | 0.49, 0.28 | Not the connectors of zone 284 (above). Route for cars: ways into town differ by a minute; a probe gives 1.20. Trucks: demand (probe 0.62; the west is short; Wellcamp and Charlton zones have few jobs) | Medium, low |
| 32078 Taylor St | 0.66, 0.51 | Split (the city's west edge adds up for cars). Its supply matters: one lane or two gives 0.66 or 1.31. No lane data | Low to medium |
| 30074, 37608 Tor St | 1.52, 2.17; 1.50, 1.26 | Route choice onto the trunk road; no error found. Trucks are trips within the city (`mcv` alone 989 at 30074, counted 560), not through trips. Parallel streets are not counted | Low |
| 30071 James St | 1.18, 2.20 | Trips within the city (`mcv` alone 1,348, counted 849): generation or distribution. Through trucks: 18 a day | Medium |
| 37732 Anzac Ave, 32686 James St | 1.46, 1.01; 1.40, 1.33 | Too much in and south-west of the centre, or uncounted streets taking it in reality | Low |
| 32661, 30034, 30015, 32634 (south) | rigid 0.50 to 0.59 | Demand: rigid trucks are short from the south (screenline 0.62), cars are not (1.03) | Medium |
| 32074 Troys Rd | 0.76, 0.38 | Demand near Charlton, route in part (probe 1.15, 0.64) | Low |
| 32045 New England Hwy north | 0.67, 0.95 | Split: the model has 3,700 on Highfields Rd and 3,000 on Old Goombungee Rd beside it, neither counted | Low |

## Corrections, all 34 sites, whole day

- `taylor`: the two carriageways of Taylor Street (state road 324) as `primary`, like Carrington Road, which it
  continues. **Weak evidence**: Overture has no lane counts.
- `rural`: trunk and primary roads of 90 km/h and more get motorway capacity and delay, at the same free-flow time. They
  had the delay of urban signals: at midday 1.6 km of the Warrego Highway (link 11850) took 16.8 minutes, now 1.2. The
  saved run of the Toowoomba model itself has the same fault, 15.6 minutes.

| Model / count, R², RMSE | Light | Rigid | Articulated |
| --- | --- | --- | --- |
| Before | 1.06, 0.894, 2,251 | 1.02, 0.579, 366 | 0.98, 0.690, 153 |
| `taylor` | 1.08, 0.885, 2,347 | 1.05, 0.648, 341 | 0.99, 0.710, 148 |
| `rural` | 1.07, 0.896, 2,254 | 1.03, 0.594, 367 | 1.00, 0.716, 148 |
| Both (in `runs/roads`) | 1.09, 0.888, 2,350 | 1.06, 0.663, 343 | 1.01, 0.735, 142 |
| Before, 2022 counts at the 11 sites | 1.04, 0.890, 2,290 | 1.00, 0.541, 383 | 0.89, 0.576, 189 |
| Both, 2022 counts at the 11 sites | 1.07, 0.890, 2,317 | 1.04, 0.646, 348 | 0.92, 0.624, 178 |

**Neither is a clear win.** Trucks gain and cars lose.

- `taylor` helps rigid trucks at Taylor Street (0.51 to 0.94) and Bridge Street 30075 (1.50 to 1.33), and Carrington
  Road a little (0.49 to 0.62 for cars). Cars get worse: Taylor Street overshoots (1.31), Tor Street 37608 goes from
  1.50 to 1.59 and 38585 from 1.51 to 1.61. Check the lanes before taking it.
- `rural` repairs a real fault, but barely moves the fit. Cambooya Connection Road (0.70 to 1.09) and Karara Road 32044
  (1.46 to 0.99) gain; 30034 (1.16 to 1.28), Drayton Connection Road 32634 (1.24 to 1.44) and 32664 (0.79 to 0.71) lose.

Probes, screened on 7-8, 9-15 and 16-19 h: road 324 made 30% faster (not a correction) lifts Carrington Road to 1.20
for cars and 0.62 for rigid trucks.

## Unexplained, and not checked

- Tor Street, James Street and Anzac Avenue: the model has no junction delays, there are no counts on the streets beside
  them, and no travel times to test route choice.
- Lanes, signals and where jobs are within a census area (no Mesh Block shapes here) could not be checked.
- The network has no truck restrictions, and none are proposed for trucks smaller than B-doubles. It also lacks the
  rule that heavy vehicles over 4.5 t crossing the range use the bypass, unless they go locally or by the New England Highway
  ([Queensland Government](https://www.qld.gov.au/transport/safety/tolls/toowoomba-bypass-tolling-info)). The model can't
  break it: the bypass is an entry of its own to the network, so no trip chooses between it and the old road.
- The effect of the corrections on demand (feedback) was not run. `rural` changes travel times, so it could.
