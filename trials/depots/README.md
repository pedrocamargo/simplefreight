# Parcel depots: can they be made where they are not known?

The test behind `synthesise_depots` and the territories of planned tours. It hides the real depots of parcel networks, makes them
again, and compares the van km. It came before both, and chose their rule.

**Answer:** yes, roughly, when the number of depots of each network is known. Territories come first, though: without them, tours
from the real depots are 19 to 28% too long, and tours from the depots of the rule, with territories, are 2 to 8% too short.

## The rule

Each network has its number of depots. They go in the quarter of zones with the most industrial jobs, where the sum over zones of
parcels × √minutes to the nearest depot is least (`least time, power 0.5`). Each zone is then served by the nearest one. It has no
draws, so there is no random noise. The square root cares less for the farthest zones, and has more depots where parcels are dense,
as the real networks do.

## Data

- **Real depots:** the French register of firms (Sirene, December 2026, Licence Ouverte 2.0) by company number: sites of post,
  freight agents and road freight (NAF 49, 52, 53) with 10 jobs or more, one by town. For La Poste, 50 jobs or more: the register
  does not tell its sorting centres from its post offices.
- **Parcels:** half by households and half by jobs, or 80% by households for La Poste and Mondial Relay. Assumed. With all by
  households, or all by jobs, the km below change by 0.05 at most (checked with a power of 1).
- **Territories of the real depots:** the nearest depot serves each zone. Assumed: the register does not have them.
- **Left out:** UPS, GLS, DPD and Colis Privé have one site each in Lyon's region. DHL Express has none near Lyon, where its sites
  are registered as offices. France Express is another company in each region. Depots of subcontractors are not known.

## Lyon's region: km on the roads (`depots.py place`)

3,500 zones. The drive from the depot to the zone and back, against the one from the real depots. "By zone" adds the differences in
km over the zones crossed, whatever their sign.

| Network (depots) | Drawn by industrial jobs, as firms are | | Least time, power 0.5 | |
| --- | --- | --- | --- | --- |
| | km | by zone | km | by zone |
| La Poste (84) | 1.47 | 118% | 0.85 | 60% |
| TNT (13) | 1.37 | 110% | 0.79 | 54% |
| Chronopost (13) | 1.40 | 116% | 0.81 | 57% |
| Mondial Relay (5) | 1.41 | 126% | 0.87 | 45% |
| The four together | 1.32 | 99% | 0.83 | 40% |

Drawing by the real jobs in transport is no better than by industrial jobs. The power of 0.5 was chosen here.

## The rest of France: 37 networks in 11 regions that had no part in the choice (`france.py test`)

Between towns, in straight lines. A town is half its width from itself, so real depots are 2.5 km from themselves.

| | km | Error of the distance to the depot | Mean km from a real depot to one made |
| --- | --- | --- | --- |
| Drawn by jobs with goods | 1.34 | 74% | 31 |
| Least km, power 1 | 0.83 | 37% | 12 |
| **Least km, power 0.5** | **0.84** | **35%** | **11** |
| Least km, power 0.25 | 0.85 | 33% | 12 |

- Power 0.5 has a smaller error than the draw in 36 of the 37, and than power 1 in 26.
- **Real networks are not the best possible:** the km are about 15% short everywhere. That is stable enough to correct for.
- A limit on what each depot handles (1.2, 1.5 or 2 times the mean) left the error at 35%. Dropped.

## Whole tours (`depots.py tours`)

The package's planned tours, with 50,000 stops a day for each network, 100 stops a tour and 2 minutes a stop. All three are made up.
The territories are those of the key `depot`, and the depots of the last row are from the package.

| Km a day, against real depots with territories | La Poste | TNT | Chronopost | Mondial Relay |
| --- | --- | --- | --- | --- |
| **Real depots, no territories** | 1.20 | 1.28 | 1.28 | 1.19 |
| Drawn, two seeds | 1.08, 1.09 | 1.12, 1.05 | 1.13, 1.06 | 1.41, 1.33 |
| `synthesise_depots` | 0.98 | 0.92 | 0.93 | 0.94 |

Without territories, 40 to 49% of the stops are in the territory of another depot of the same network, even with a coefficient of
time that gives the same mean minutes (`depots.py territories`).

## How many depots (`france.py number`, `depots.py number`)

From the network's depots in the other regions and the people of this one, the number is off by a third on average for TNT,
Chronopost and Mondial Relay, and by 16% for La Poste. Lyon's region has more than its share: 13 of TNT and of Chronopost, where
about 9 and 10 are expected. So the number is better given than guessed.

## Not tested

- Real volumes, market shares or territories, and any country but France.
- Traffic counts: parcel vans are too few to show in them.

## The package (`depots.py package`)

`synthesise_depots` finds the same 115 depots as the search in `depots.py`, one by one. The four networks take 2.8 seconds, where
La Poste alone took 8.
