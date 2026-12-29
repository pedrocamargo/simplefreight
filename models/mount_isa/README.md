# Mount Isa freight example

A small example model of the commercial vehicles of Mount Isa, Queensland, for simplefreight
(https://github.com/pedrocamargo/simplefreight): 52 zones, an average weekday. It is an AequilibraE project:
simplefreight makes the tours, AequilibraE 2.0 the skims and the assignment, and the code in `run/` joins them.

**Every value in `freight/` is made up**, those of the targets included. Nothing is estimated, calibrated or validated for
Mount Isa. The results only show how the model works.

## Running it

With simplefreight installed, from the folder that holds this one:

```
aeq -p mount_isa run freight_model  # skims, tours, matrices and assignment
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

## Zones (CC BY 4.0)

Licence: https://creativecommons.org/licenses/by/4.0/. The totals of the `zones` table were processed from:

- Australian Bureau of Statistics: Australian Statistical Geography Standard (ASGS) 2021 and Census 2021.
- State of Queensland (Department of Education): state school enrolments 2019, non-state school enrolments 2021, school
  details of May 2020 and the Spinifex State College campus page.
- State of Queensland (Department of Resources): Property address Queensland.
- State of Queensland (Department of Environment and Science): land use mapping (QLUMP).
