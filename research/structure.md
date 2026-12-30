# Model structure: who delivers, with which trucks, and what a ban changes

30 December 2026. **Agreed and built the same day**. The text below is the proposal, so its
"now" is the version before. [As built](#as-built) says what came out differently. It
settles three open points of the structure together with truck bans in the settings, as one change to the chain of goods
and a few rules for the other two chains.

| Open point | Now | Proposed |
| --- | --- | --- |
| **Who starts a delivery** | The supplier's trucks. Each brings a number of deliveries a day, and customers are drawn for them | The customer. Each firm gets deliveries by its industry and size, and each delivery finds a supplier |
| **Trucks out each day** | A firm sends every truck once before any goes twice | A firm sends as many as its tours of the day need, and the rest stay |
| **Response to a ban** | Trades go elsewhere, suppliers leave stops undone | What customers need stays. Who brings it, with which truck and when may change. Only what nobody can bring is left, and reported |

One idea joins them: **the work comes from customers, and trucks only do it.** The number of trucks that firms own then
no longer sets the traffic. It only limits who can do the work.

## As built

| Part | What is different from the proposal |
| --- | --- |
| **Fuel of a ban** | `combustion` is the only value. A ban of electric vehicles alone has no use that we know. Charges take either fuel |
| **Trades in a zone with a ban** | "Another of the firm's vehicles" and "another firm" are one rule: the visits there go to the electric vans near by, of whichever firm. In a test with 30% of the vans electric, about four fifths of the visits stayed |
| **A supplier without time** | It passes deliveries on, and they find another supplier among those with time left, in rounds. The proposal didn't say what happens to them |
| **Too few trucks** | Asked for later: `max_growth` of a class lets the whole fleet grow until all deliveries have a truck with time, with a warning. Without it the fleet stays, and the run warns of what is not done |
| **Gig deliveries** | Asked for later, and not in the proposal: people of the lists, each like a firm with one car, who take part of the parcels of a segment before its vans. The settings have how many there are, for which carriers, depots and zones, and the conditions on their cars, work or age |
| **Deliveries of a zone's suppliers** | Shared out so that those of each are near each other. In a test of 1,000 zones it cut the km by a fifth |
| **A driver's home in a banned zone** | The home is drawn among the zones where the vehicle may be |

**What the first runs show, on made-up cities:**

- **A ban of combustion vehicles moves the work to suppliers inside it.** Their drawn vehicles are all electric, as the
  ban says. In the small example, with 10% of all other vehicles electric, firms in the centre go from 37% of the stops
  there, without parcels, to 84%. To model firms that move their trucks out instead, put them elsewhere in the
  list.
- **Goods tours are sensitive to small changes, and their km are not.** With 1% more deliveries, half of the tours have
  other stops or another order, and the km grow by 0.9%.
- **It is faster than before:** a day of 4,000 zones and 400,000 firms takes 2.8 s with 4 threads, against 3.7 s. The two
  days don't have the same number of stops, 1.3 against 1.5 million.

**At truck counts it does what the prototype did** (30 December 2026): all marks pass in Chicago and São Paulo, without
zone weights. On São Paulo's 31 highway sites that is by a hair, 1.047 for a mark of 1.05, and four sites decide it. The
number of firms with trucks is the new thing to get right. It decides the stops of a tour, and half or twice as many
miss a mark by one to three points in one city or the other. Small zones share out their trucks together, so that large
ones aren't spread over too many firms.

## Bans in the settings

A ban names its zones and the types of vehicles that are not allowed there. Values here and below are made up.

```yaml
bans:
  centre:                    # no articulated trucks, at any hour
    zones: [101, 102, 103]
    vehicles: [articulated]
  clean_air:                 # no combustion vehicles
    zones: in_clean_air      # a column of the zones, 1 where the ban holds
    vehicles: [lcv, rigid]
    fuel: combustion
  school_streets:            # only in two periods
    zones: in_school_street
    vehicles: [rigid]
    periods: [am2, pm1]
```

| Key | Meaning |
| --- | --- |
| `zones` | zone ids, or the name of a column of the zone table in the project database |
| `vehicles` | the classes that are not allowed |
| `fuel`, optional | `combustion` or `electric`: only those vehicles of the classes. Without it, all of them |
| `periods`, optional | the periods in which it holds. Without it, the whole day |

- Where bans overlap, a vehicle must be allowed by each of them.
- A delivery window is a ban in all other periods.
- **They replace the table of zone rules**, with its columns `closed` and `zero_emission`. Daily charges move to the
  settings with the same keys and a price: `charges: {cordon: {zones: in_cordon, vehicles: [rigid], price: 12}}`. With
  `fuel`, electric vehicles can then go in for free, which today takes a class of their own.
- A scenario is another settings file.
- A ban is for stopping in a zone or being based there. Roads that trucks can't use are part of the assignment, as now.

## What is checked before a run

**A firm can't own a truck that is banned in its zone.** Today nothing checks it: in the small example, 15 rigid trucks
based in a zone closed to them all day still leave it and come back. The check comes when the settings are read, and
again at `run()` if they were changed since.

| Data | Result |
| --- | --- |
| The list of firms gives a firm vehicles of a class that is banned all day in its zone | **Exception** |
| Only combustion is banned there, and the column with the firm's electric share is below 1 | **Exception** |
| A parcel depot is in a zone where the vans of its carrier are banned all day | **Exception** |
| A ban names an unknown zone, column, class, fuel or period, or its column has other values than 0 and 1 | **Exception** |
| The list doesn't say what a firm has, or of which fuel, so that the model draws it | It draws nothing that is banned: no truck of a banned class and, where only combustion is banned, only electric ones |
| The ban holds in some periods only | The firm may own the truck. It leaves and comes back outside those periods |

One message lists the cases, so that they can be corrected together:

```text
ValueError: firms: 2 firms own vehicles that are banned in their own zone
  firm 4021, zone 101: 3 articulated, ban 'centre'
  firm 5177, zone 214: 2 rigid with an electric share of 0.5, ban 'clean_air'
```

The last two rows of the table are choices of ours, to confirm:

- **Drawn vehicles follow the ban without an exception.** Otherwise no model that draws its fleets could test a ban.
  Firms in a clean-air zone then have more electric vehicles than the share in the settings, and the table of vehicles
  shows it.
- **A ban in some periods doesn't forbid owning.** A truck can leave before it starts. The stricter rule, an exception
  for any ban, is simpler, but then no firm in an area with a peak-hour ban could have trucks.

A driver's home gets the same rule: no vehicle is kept overnight in a zone where it is banned.

## Goods, step by step

```mermaid
flowchart TB
  F[("Firms")] --> V["Vehicles that each firm owns,<br/>none banned in its zone"]
  F --> D["1. Deliveries that<br/>each one gets today"]
  H[("Households")] --> D
  B[("Bans and range")] --> V & S & K & T & C
  D --> S["2. Its supplier: a firm with<br/>a vehicle that may go there"]
  V --> S
  S --> K["3. The type of truck"]
  K --> T["4. Join deliveries<br/>into tours"]
  T --> O["5. How many<br/>trucks go out"]
  O --> C["6. Start hours, and<br/>a truck for each tour"]
  C --> R["Tours"]
```

| Step | Who decides | On what | By |
| --- | --- | --- | --- |
| 1. Deliveries today | each firm or household that gets them | its industry and jobs, or any column of the households | segment |
| 2. Supplier | each delivery | the supplier's industry, its vehicles that may go to the customer, and the time between them | segment |
| 3. Type of truck | the supplier | the first type of the segment's list that it owns and that may stop there | segment |
| 4. Tours | the supplier | travel times, most stops and hours, and the range | type, and each firm's own length of round |
| 5. Trucks out | the supplier | its tours of the day | type |
| 6. Start hours and trucks | the supplier | start hours outside the bans, and which truck is free | segment |

```yaml
classes:
  rigid:
    vehicles: {wholesale: 0.9, industrial: 0.3, retail: 0.1}
    jobs_power: 0.5
    electric: 0.05
    tours_a_day: 1.5         # of a truck that goes out
    max_hours: 10            # its whole day
segments:
  shop_deliveries:
    chain: goods
    vehicles: [rigid, lcv]   # in order of preference
    receives:                # deliveries a day
      firms: {retail: 0.8, service: 0.2, industrial: 0.3}
      jobs_power: 0.4
    suppliers:
      firms: {wholesale: 1, industrial: 0.4}
      vehicles_power: 0.7
      time: -0.05
    start_hours: {5: 0.4, 6: 0.6}
    max_stops: {rigid: 12, lcv: 20}
    max_hours: 9
    stop_minutes: 25
```

### Deliveries and their supplier (1 and 2)

`receives` replaces `deliveries`, the number for each truck. It counts what the city's own firms bring. Trucks from
outside the city stay in their own matrices.

A supplier's weight is that of its industry times its vehicles to a power, counting only those that may stop at the
customer. As now, the suppliers of a zone share out what comes to them so that each has customers near each other.

Why the customer should start:

- **There is more data on it.** Studies of the deliveries that a firm receives, by industry and size, exist for New
  York, San Diego, Gothenburg, Medellín and nine cities in Brazil. In most, they grow with its jobs to a power of 0.35
  to 0.7. The deliveries that a truck makes have to be multiplied by the number of trucks, and that is the number we
  know least. For Australia we found neither.
- **It passed our tests without a correction.** In the trials, tours whose deliveries chose their supplier were at
  most 5% worse than the gravity step at truck counts in Chicago and São Paulo. The package, where suppliers choose,
  missed that mark in São Paulo unless each zone got a weight that holds it to its part of the stops. Here a zone gets
  its part by itself.
- **The size of the fleets no longer sets the traffic.** In Toowoomba, firms needed several times the trucks that
  they are likely to own only to match the km of the gravity step.
- **It is how parcels work already.**

What it costs: how many deliveries a supplier makes is now a result, so a known number can only be a target for
calibration.

**Not solved by this:** with trucks based at firms of all industries, instead of only at makers, wholesalers and carriers,
the package missed the mark narrowly even with the weights. That has to be tested again.

### Trucks out (5)

The number that goes out is the tours of the day over `tours_a_day`, rounded up or down by a draw, from one to all those
that may make them. If their day would be longer than `max_hours`, more go out. A supplier with 4 trucks, 5 tours and a
value of 1.5 sends 3 or 4.

- **Not all vehicles go out on a weekday:** 59% to 63% of vans in Switzerland (2013) and 62% of light trucks in Sweden
  (2022). Those that did in Switzerland made 1.3 to 1.75 tours. We have no such figure for larger trucks.
- **Small and large fleets may differ:** a firm with one truck can use it for more than one tour a day, while a firm with
  many leaves some at the depot. Hence `vehicles_power`.
- One number for a class is enough to start with, and `calibrate` can set it from the number of vehicles that go out.

Services keep their own share that goes out, `goes_out`, and one tour a day. Depots keep as many vans as their parcels
take.

## What a ban changes

| Response, in this order | Goods | Services and trades | Parcels |
| --- | --- | --- | --- |
| Another of the firm's own vehicles, smaller or electric | yes, the next type of the list | the firm sends those that may enter | the depot's other vans |
| Outside the hours of the ban | yes | yes | yes |
| Another firm | yes, only firms with a vehicle that may enter can be the supplier | yes, see below | no, a depot serves its zones |
| Nobody can | reported as not done | fewer visits there | reported as not done |

**An example.** Zone 101 bans rigid trucks with a combustion engine all day. Firms A, B and C are outside and deliver to
its shops:

| Firm | Owns | What happens |
| --- | --- | --- |
| A | 3 combustion trucks, 1 electric | The electric one brings them. A gets fewer than before, as only that truck counts |
| B | 2 combustion trucks, 2 vans | The vans bring them, in more tours, as each takes less |
| C | 2 combustion trucks | It can't supply zone 101. Those shops get another supplier, and its other customers stay |
| D, in zone 101 | 2 combustion trucks, in the list of firms | Exception before the run |

**Trades** have no list of visits that each home needs, and no survey that we found gives one. So vans still choose
their customers. To keep the visits inside, customers there count more for the vans that may enter: four times as much
if only one in four of the vans nearby may. This is worked out before any van leaves. If too few may enter, the zone
gets fewer visits. **It is a rule and not an estimate:** we have no data on it.

**Firms don't buy, rent or replace vehicles.** That takes years and depends on prices, and we found no data to estimate
it. The electric share and who has it stay an input of the scenario.

## What it does to the rest

| | |
| --- | --- |
| **Calibration** | `fit_to_counts` and the target `km` scale what customers receive, no longer the trucks. A target for vehicles that go out sets `tours_a_day`. Goods should no longer need zone weights |
| **Noise** | A delivery belongs to its customer. A ban or a new supplier changes the deliveries whose supplier changes, and tours of the suppliers in the same zones, which share out their customers |
| **Speed and memory** | Still one draw for each delivery over all zones, plus one list of suppliers' vehicles for each different set of bans. It should be about as fast as now, but that isn't measured |
| **Results** | The same tables. The reasons for what is not done become `banned`, `range`, `vehicles` and `far` |
| **Settings files** | `deliveries`, `customers` of goods and `zone_rules` go. Existing files must be changed by hand |

## Left out, and why

- **Choosing the type of truck by the size of the load:** needs loads, and so commodities. Use a segment for each kind
  of delivery.
- **Collections, and firms that fetch their own goods:** we have no numbers for them.
- **Hiring a haulier by name:** a haulier is a supplier like any other, if `suppliers` gives its industry a weight.
- **Parcels going to another depot or carrier.** Put electric vans where they are needed instead, through the column of
  shares.

## Order of building

1. **Bans in the settings and the checks**, for all chains.
2. **Goods:** deliveries, suppliers, type of truck, and trucks that go out.
3. **Trades** in zones with a ban.
4. **Documentation and the small example.**

All with tests, on a local branch. City models wait until the structure is settled. The first runs after that would be
those of the trials again, with the same marks: at most 5% worse than the gravity step at truck counts in Chicago
and São Paulo, now without zone weights.

## Sources

Deliveries by size and industry: [firms/02-literature.md](firms/02-literature.md), section 2. Vehicles that go out:
[transfer/05-europe-models.md](transfer/05-europe-models.md) and
[transfer/04-europe-other-data.md](transfer/04-europe-other-data.md). What the tests showed:
[docs/concepts/validation.qmd](../docs/concepts/validation.qmd).
