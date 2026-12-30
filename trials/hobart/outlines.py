"""Floor area by zone and type of building in Hobart, for `floor_area.py`

    python outlines.py

It downloads the outlines of theLIST that are not of homes or sheds (State of Tasmania, CC BY 3.0 AU; 6 MB) into
`work/outlines`, unless they are there. Their totals by zone go to the zones layer of the project databases of both
trial runs, and nowhere else: `outline_<type>`, and `floor_area_<type>` with the floors of the buildings of Overture
Maps (ODbL) in `work/floor_area/raw`.
"""

import json
import urllib.parse
import urllib.request

import geopandas as gpd
import numpy as np
import pandas as pd
import truck_variants as tv  # it sets the paths of the next one

import landuse_db  # isort: skip

WORK = tv.HERE / "work"
OUT = WORK / "outlines"
RUNS = {2021: tv.COPY / "development/freight_2021", 2025: tv.COPY / "development/freight_2025/scenarios/2025"}
URL = "https://services.thelist.tas.gov.au/arcgis/rest/services/Public/OpenDataWFS/MapServer/13/query"
SKIPPED = ("Residential Building", "Shed", "Structure", "Ruin", "Hut")
TYPES = {
    "industrial": ["Industrial Facility"],
    "commercial": ["Commercial Facility", "Accommodation", "Club", "Cultural Centre", "Tourist Feature"],
    "education": ["Education Centre"],
    "health": ["Hospital", "Health Facility", "Care Facility"],
    "government": ["Administration Facility", "Emergency Facility"],
}
CRS = 7855  # GDA2020 / MGA zone 55
STOREY = 3.5  # ASSUMPTION: metres for each floor, where only the height is known


def ask(**query) -> dict:
    data = urllib.parse.urlencode(query | {"outSR": 4326}).encode()
    request = urllib.request.Request(URL, data, {"User-Agent": "data-preparation client"})
    return json.load(urllib.request.urlopen(request, timeout=100))


def fetch(zones: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    path = OUT / "outlines.parquet"
    if not path.exists():
        box = ",".join(f"{v:.5f}" for v in zones.to_crs(4326).total_bounds)
        where = f"BUILD_TY NOT IN {SKIPPED}"
        area = {"geometry": box, "geometryType": "esriGeometryEnvelope", "inSR": 4326}
        ids = sorted(ask(where=where, returnIdsOnly="true", f="json", **area)["objectIds"])
        parts = []
        for i in range(0, len(ids), 500):
            some = ",".join(map(str, ids[i : i + 500]))
            parts += ask(objectIds=some, outFields="OBJECTID,BUILD_TY,BUILD_NAME", f="geojson")["features"]
        if len(parts) != len(ids):
            raise ValueError(f"{len(parts)} outlines of {len(ids)}")
        gpd.GeoDataFrame.from_features(parts, crs=4326).to_parquet(path)
    return gpd.read_parquet(path).to_crs(CRS)


def floors() -> gpd.GeoDataFrame:
    """The buildings of Overture with a known number of floors or height"""
    columns = ["height", "num_floors", "geometry"]
    known = gpd.read_parquet(WORK / "floor_area/raw/building.parquet", columns=columns).to_crs(CRS)
    known = known[(known.height > 0) | (known.num_floors > 0)]
    levels = known.num_floors.fillna(np.maximum(1, np.floor(known.height / STOREY)))
    return known.assign(levels=levels)[["levels", "geometry"]]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    zones = gpd.read_file(WORK / "model_copy/development/zones.gpkg")[["zone_id", "geometry"]].to_crs(CRS)
    outlines = fetch(zones)
    outlines["group"] = outlines.BUILD_TY.map({name: group for group, names in TYPES.items() for name in names})
    outlines = outlines[outlines.group.notna()].reset_index(drop=True)
    points = gpd.GeoDataFrame(geometry=outlines.representative_point())
    zone = gpd.sjoin(points, zones, predicate="within").zone_id
    levels = gpd.sjoin(points, floors(), predicate="within").groupby(level=0).levels.max()
    levels = levels.reindex(outlines.index).fillna(1).where(outlines.group != "industrial", 1)
    table = pd.DataFrame({"group": outlines.group, "outline": outlines.area, "floor_area": outlines.area * levels})
    table["zone_id"] = zone[~zone.index.duplicated()]
    totals = table.pivot_table(index="zone_id", columns="group", aggfunc="sum")
    totals = totals.reindex(np.sort(zones.zone_id)).fillna(0)
    totals.columns = [f"{measure}_{group}" for measure, group in totals.columns]
    what = {
        "outline": "Outlines of the {} buildings of theLIST, m2",
        "floor_area": "The same, times their floors: {}, m2",
    }
    descriptions = {name: what[name.rpartition("_")[0]].format(name.rpartition("_")[2]) for name in totals}
    for year, run in RUNS.items():
        landuse_db.write(run, totals, descriptions)
        print(year, "in thousands of m²:", (totals.sum() / 1000).round().astype(int).to_dict())


if __name__ == "__main__":
    main()
