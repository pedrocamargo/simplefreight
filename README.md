# simplefreight

Simple tour-based microsimulation of urban commercial vehicles: trades and service vans, delivery vans and trucks. It
simulates a weekday of a city, one vehicle at a time. It takes zones and road skims, and gives tours, trips and trip
matrices by vehicle class and period.

It is the commercial counterpart of [simpletour](https://github.com/pedrocamargo/simpletour), and like it only makes the
demand. The preferred tool around it is [AequilibraE](https://www.aequilibrae.com) 2.0, for skims, assignment and the
feedback loop.

- [Sequential tours](https://pedrocamargo.github.io/simplefreight/concepts/sequential-tours.html) for trades and
  services, which choose a stop at a time, and [planned
  tours](https://pedrocamargo.github.io/simplefreight/concepts/planned-tours.html) for deliveries, whose stops are joined
  into rounds.
- [Policies by zone](https://pedrocamargo.github.io/simplefreight/concepts/policies.html): truck bans, delivery windows,
  low-emission zones and daily charges.
- [Little random noise](https://pedrocamargo.github.io/simplefreight/concepts/keyed-draws.html): the same vehicle draws
  the same numbers in a base and in its scenarios.
- [Synthetic firms](https://pedrocamargo.github.io/simplefreight/synthesis/index.html) by zone, industry and size, from a
  full business register or from a few totals and the sizes of firms elsewhere.
- [Calibration](https://pedrocamargo.github.io/simplefreight/concepts/calibration.html) to totals, zone totals and traffic
  counts.

**It has no default parameters**, and those of its example are made up. It does not model commodities, external or
through trucks, or residents' private use of vans.

The [documentation](https://pedrocamargo.github.io/simplefreight/) covers the concepts, every model file, a gallery of
examples on a small model of Mount Isa (Queensland), and the API reference. Its [explorer](https://pedrocamargo.github.io/simplefreight/explore/)
draws the segments of your own model in the browser. The example model has its own licences, stated in its `README.md`:
ODbL 1.0 for the road network, from OpenStreetMap through Overture Maps, and CC BY 4.0 for the zones.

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

The model itself needs no AequilibraE project, only zones and skims as AequilibraE matrices:

```python
from simplefreight import FreightModel

model = FreightModel("freight/settings.yml")
model.skims.set_free_flow(free_flow)  # an AequilibraeMatrix with the cores time (min) and distance (km)
for period in model.periods:
    model.skims.set_road(period.name, road[period.name])
model.run()
model.tours, model.trips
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
