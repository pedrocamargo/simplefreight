# simplefreight

Simple tour-based microsimulation of urban commercial vehicles. It starts from a list of the city's firms and one of its
households, and simulates the decisions of each of them on a weekday, down to the stops of every vehicle:

| | Services and trades | Goods deliveries | Parcels | Gig deliveries | On-demand deliveries |
| --- | --- | --- | --- | --- | --- |
| **Who decides** | each firm | each firm and household that gets goods, and their suppliers | each household and firm | people with a car, motorcycle or bike | each household and firm |
| **1** | the vehicles that it owns, by type | the deliveries that it gets today | the parcels that it gets today | who works today, and from which depot or sender | the orders that it gets today, such as meals, and when |
| **2** | which are electric | the supplier of each: a firm with a vehicle that may go there | the carrier, and the depot that serves it | when each leaves home, and for how long | who sends each: a restaurant, a shop, another household |
| **3** | which go out, when and from where | the type of truck | the depot's vans, and which are electric | each order in turn: the worker who is there first, directly to the door | a gig worker brings it, with no stop in between |
| **4** | the next customer: a firm or household | the supplier's tours that join them | tours that join them, and when they start | which of a depot's parcels each takes in between, before the vans | |
| **5** | another stop, or the end of the day | how many of its trucks go out, and when | | | |

- **Segments**: firms by [industry and size](https://pedrocamargo.github.io/simplefreight/concepts/firms.html), households
  by people, income or what else you have, vehicles by type and fuel, and each chain by as many segments as you need.
- **[Policies and electric fleets](https://pedrocamargo.github.io/simplefreight/concepts/policies.html)**: truck bans by
  zone and type of vehicle, delivery windows, daily charges, zones for electric vehicles only, and their range. All are
  inputs to the choice of customers and suppliers and to the tours, and a firm with a truck that is banned in its own zone
  stops the model before the run. The energy that electric vehicles need comes out by zone and hour.
- **[Little random noise](https://pedrocamargo.github.io/simplefreight/concepts/keyed-draws.html)**: the same firm,
  vehicle or household draws the same numbers in a base and in its scenarios.
- **Any level of data**: the lists can come from registers or from a few totals, with
  [synthetic firms](https://pedrocamargo.github.io/simplefreight/synthesis/index.html) and
  [parcel depots](https://pedrocamargo.github.io/simplefreight/synthesis/depots.html).
- **[Calibration](https://pedrocamargo.github.io/simplefreight/concepts/calibration.html)** to totals, zone totals and
  traffic counts.

It gives vehicles, tours and trips, each with its firm and customer, and trip matrices by vehicle class and period.

It is the commercial counterpart of [simpletour](https://github.com/pedrocamargo/simpletour), whose synthetic households
it can use, and like it only makes the demand. The preferred tool around it is
[AequilibraE](https://www.aequilibrae.com) 2.0, for skims, assignment and the feedback loop.

**It has no default parameters**, and those of its example are made up. It does not model commodities, external or
through trucks, or residents' private use of vans.

The [documentation](https://pedrocamargo.github.io/simplefreight/) covers the concepts, every model file, a gallery of
examples on a small model of Mount Isa (Queensland), and the API reference. Its [explorer](https://pedrocamargo.github.io/simplefreight/explore/)
draws the chains of your own model in the browser. The example model has its own licences, stated in its `README.md`:
ODbL 1.0 for the road network, from OpenStreetMap through Overture Maps, and CC BY 4.0 for the zones and households.

## Install

From a checkout, with Python 3.11 to 3.14 and a C++17 compiler with OpenMP:

```
pip install .
```

On macOS, first run `brew install libomp`: simplefreight uses Homebrew's OpenMP runtime, and AequilibraE, which is
compiled during its installation, must use the same one, so don't point `CC` or `CXX` at another compiler.

## Quick start

```python
from aequilibrae.project.project import Project

with Project.open("models/mount_isa") as project:
    model = project.run["freight_model"]()
model.totals()  # vehicles, stops and km by segment
```

The model itself needs no AequilibraE project, only its files and skims as AequilibraE matrices:

```python
from simplefreight import FreightModel

model = FreightModel("freight/settings.yml")
model.skims.set_free_flow(free_flow)  # an AequilibraeMatrix with the cores time (min) and distance (km)
for period in model.periods:
    model.skims.set_road(period.name, road[period.name])
model.run()
model.vehicles, model.tours, model.trips
model.trip_matrices("midday")  # an AequilibraeMatrix with a core per vehicle class
model.write_outputs("demand_results", summary=True)
```

See [setting up a model](https://pedrocamargo.github.io/simplefreight/setup.html).

## Development

On Windows, `scripts\setup_dev.bat` once creates `.venv` with an editable install, and `scripts\dev.bat` runs commands in
it with the MSVC environment:

```
scripts\dev.bat python -m pytest
scripts\dev.bat ruff check
scripts\dev.bat ruff format --check
scripts\dev.bat ty check
```

On Linux and macOS:

```
uv venv
uv pip install meson-python ninja "cython>=3.1" --group lint
uv pip install --no-build-isolation -e ".[test]"
source .venv/bin/activate
```

The [development page](https://pedrocamargo.github.io/simplefreight/development.html) has more on building, the
documentation and releases. `research/` holds the scoping and design notes, and `trials/` the tests of the package on
models of Toowoomba, São Paulo and Chicago.

## Licence

simplefreight is dual-licensed, at your option:

- the [GNU Affero General Public License](https://github.com/pedrocamargo/simplefreight/blob/main/COPYING), version 3
  or later, which allows commercial use, with derivative works that you distribute or offer over a network published
  under the same terms;
- a [commercial licence](https://github.com/pedrocamargo/simplefreight/blob/main/LICENSE-COMMERCIAL.md), for those who
  need other terms.

See [LICENSE](https://github.com/pedrocamargo/simplefreight/blob/main/LICENSE). Please refer to simplefreight in the
documentation of work developed with it.

## Contributing

Contributors transfer the rights in their contributions to the owner of the project, and keep a licence to use them. See
[CONTRIBUTING.md](https://github.com/pedrocamargo/simplefreight/blob/main/CONTRIBUTING.md).
