# Zone 284 in two

**The split puts 88 households on the road they use. It does not fix the count on Carrington Road, and I found no zoning
change that the land supports which does.**

## What was wrong

Zone 284 (SA1 31701145820, 2.3 km², 1,091 industrial jobs) has one centroid, among the industry of its east, with
connectors to Rielly and Hillman Streets. Its western third is a residential estate (Strathdorr Drive, Corfield Drive
and others, 2.1 km of streets) whose only way out is the roundabout on Hursley Road. Network cleaning had removed all
its streets, so its households started their trips in the industrial estate.

The land west of count site 32014 is this estate, not industry, and it does not reach Carrington Road. North of the road,
zone 285 is houses too. The count point is 239 m west of the middle of the link that the earlier screen used: 23% of zone
284 is west of it, not 31% to 40%.

## What changes

New zone 351 is the land west of easting 390,060 (0.77 km²), with connectors to nodes 115273 and 115271 of the
roundabout. It takes all 88 households, 285 persons and 95 dwellings, and 23 of the 1,245 jobs (those that notebook 01's
method puts on homes; `HOMES_WEST` 1 and `BUSINESS_WEST` 0 in `zone_split.py`). Zone 284 keeps the rest. No total
changes, no other zone changes, and the synthesis gives every zone the same survey households as before.

## Evidence

All 34 sites, assigned to a gap of 1e-4 (model / count, R², RMSE). `before`, `split` and `rural` carry the trips of the
saved run; the run with feedback makes its own (3 iterations, as the saved run).

| | before | split | split, run with feedback | split and `rural` |
|---|---|---|---|---|
| light vehicles | 1.052, 0.894, 2,188 | 1.052, 0.894, 2,190 | 1.052, 0.894, 2,189 | 1.060, 0.895, 2,193 |
| rigid trucks | 0.840, 0.581, 338 | 0.841, 0.581, 338 | 0.841, 0.582, 337 | 0.850, 0.591, 336 |
| articulated trucks | 1.558, 0.466, 260 | 1.559, 0.466, 260 | 1.559, 0.466, 260 | 1.585, 0.516, 261 |

At 32014, light vehicles go from 0.49 of the count to 0.46 without feedback and 0.48 with it; rigid trucks stay at 0.24.

Other large cases of the screen (`cases.py`, shares moved across the count, skim paths): none is clear. Hume Street
(zones 211, 254), Taylor Street (337) and Anzac Avenue (62) get worse; zones 61, 64, 180 and 39 barely move; zone 283 to
Holt Drive gains a little (RMSE of light vehicles 2,162 to 2,135), but its houses do not reach Bridge Street. A
connector for 30% of zone 284 on Carrington Road would take light vehicles there to 0.75 and rigid trucks to 0.38:
nothing on the ground supports it.

`rural` (highways of 90 km/h and more with the delay of motorways) is separate and not applied. It mends sites 32044
(light vehicles 1.44 to 0.97) and 32020 (0.71 to 1.10), and worsens 32664 (rigid trucks 0.92 to 0.70) and 32634 (light
vehicles 1.24 to 1.45).

## Assumed

- The estate is all homes and no business. This computer has the areas of the ABS Mesh Blocks, not their shapes: 0.15
  to 0.4 km² of land without roads could be industrial rather than residential. Their boundaries would settle it.
- The dividing line, and connectors at 30 km/h as notebook 02 makes them.
- A new synthesis gives each zone the same households but draws incomes and ages afresh, so a run of the applied model
  also differs from the saved one by that. The run with feedback here kept the saved households, the estate's moved.

It was not applied to the model.
