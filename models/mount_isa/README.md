# Mount Isa freight example

A small example model of the commercial vehicles of Mount Isa, Queensland, for simplefreight
(https://github.com/pedrocamargo/simplefreight): 52 zones, an average weekday. It is an AequilibraE project:
simplefreight makes the tours, AequilibraE 2.0 the skims and the assignment, and the code in `run/` joins them.

**Every value in `freight/settings.yml` and `freight/targets.csv` is made up.** Nothing is estimated, calibrated or
validated for Mount Isa. The results only show how the model works.

The model starts from these lists, which `scripts/mount_isa_lists.py` of the simplefreight repository makes:

- `freight/firms.csv`: a row for each firm, with its zone, industry and jobs. The jobs of each zone and industry are those
  of the `zones` table, but the sizes of the firms, and the mine with 2,000 jobs, are made up.
- `freight/households.csv`: a row for each household, with its zone, persons, cars and income in AUD a year, as simpletour's
  `synthesise_population` draws them from Census tables.
- `freight/persons.csv`: a row for each person of these, with their age and whether they work full time (1), part time (2)
  or not (0), at the rates of the city by sex.
- `depot_post` and `depot_express`, columns of the `zones` table: the zone of the depot of each parcel carrier that serves
  the zone. The carriers and depots are made up.

## Running it

With simplefreight installed, from the folder that holds this one:

```
aeq -p mount_isa run freight_model  # skims, vehicles, tours, matrices and assignment
aeq -p mount_isa run calibrate  # writes freight/calibrated.yml
```

A run writes `demand_results/`, `matrices/` and `results_database.sqlite`, which this folder doesn't include.

`project_database.sqlite` is that of the Mount Isa example of simpletour (https://github.com/pedrocamargo/simpletour).

## Road network (ODbL 1.0)

The network database, `project_database.sqlite`, is licensed under the Open Database License (ODbL) 1.0,
https://opendatacommons.org/licenses/odbl/1-0/, **not** under the licence of the simplefreight package. ODbL is
share-alike: a database adapted from it that you use publicly must be offered under the ODbL too.

It comes from the transportation theme of Overture Maps, release 2026-12-16.0, which derives from OpenStreetMap:

- © OpenStreetMap contributors. Available under the Open Database License.
- Data from TomTom.
- Overture Maps Foundation, https://overturemaps.org

It was cut to the study area, converted to an AequilibraE network, given zone centroids with their connectors, and
cleared of the links that no trip would use. Its zone polygons are ABS SA1s (CC BY 4.0, below).

## Zones and households (CC BY 4.0)

Licence: https://creativecommons.org/licenses/by/4.0/. The totals of the `zones` table, and with them the firms, were
processed from:

- Australian Bureau of Statistics: Australian Statistical Geography Standard (ASGS) 2021 and Census 2021. The households
  come from its tables of households by size and income and of persons by age and sex in each zone, and of families by type
  and size for the whole of Mount Isa.
- State of Queensland (Department of Education): state school enrolments 2019, non-state school enrolments 2021, school
  details of May 2020 and the Spinifex State College campus page.
- State of Queensland (Department of Resources): Property address Queensland.
- State of Queensland (Department of Environment and Science): land use mapping (QLUMP).
