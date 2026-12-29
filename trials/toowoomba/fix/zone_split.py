"""Splits zone 284 (SA1 31701145820) of the Toowoomba model in two, at the end of notebook 06

    python zone_split.py ../project    # from notebooks/, on a project that has the zone whole

The west of the zone is a residential estate whose streets leave by one entrance on Hursley Road; the east is an
industrial estate, where both of the zone's connectors are. Zone 351 is the estate, with connectors to that entrance.
What is already split is left as it is. Ids of zones and totals of every table stay; the results of earlier runs have
350 zones and go out of date.
"""

import argparse
import contextlib
import sqlite3
from pathlib import Path

import geopandas as gpd
import pandas as pd
import road_network
import shapely
import zoning
from aequilibrae.project.project import Project

ZONE, NEW = 284, 351
# the share of the zone in the estate: of its households and their persons, dwellings and home-based jobs, and of the
# land of its other jobs. The zone's residential streets are there (2.1 of 2.2 km) and no road of an industrial estate
HOMES_WEST = 1.0
BUSINESS_WEST = 0.0
EAST_EDGE = 390_060  # of the estate, easting in MGA zone 56: between its streets and the first industrial service road
CENTRE = (151.88240, -27.54740)  # the mean location of the ends of its streets
ENTRANCE = [(151.88176, -27.55135), (151.88186, -27.55139)]  # where its two one-way legs meet the roundabout
UTM = "EPSG:7856"


def split_polygon(shape):
    """The estate and the rest of a polygon in longitude and latitude"""
    metres = gpd.GeoSeries([shape], crs=4326).to_crs(UTM).iloc[0]
    west = shapely.box(0, 0, EAST_EDGE, 1e8)
    parts = gpd.GeoSeries([metres.intersection(west), metres.difference(west)], crs=UTM).to_crs(4326)
    return [shapely.MultiPolygon(shapely.get_parts(part)) for part in parts]


def west_shares(data: Path, households: pd.Series, sa1: str) -> pd.Series:
    """The share of each job column of the zone that is in the estate, by the method of notebook 01 with the zone's
    Mesh Block categories in two rows: its households for `Residential` and its land for the others"""
    sua = pd.read_excel(data / "raw/abs/SUA_2021_AUST.xlsx", dtype=str)
    sa2 = sua[sua.SUA_NAME_2021 == "Toowoomba"].SA2_CODE_2021
    mb = pd.read_excel(data / "raw/abs/MB_2021_AUST.xlsx", dtype={"SA1_CODE_2021": str, "SA2_CODE_2021": str})
    mb = mb[mb.SA2_CODE_2021.isin(sa2)]
    land = zoning.land_by_category(mb, households)
    share = pd.Series(BUSINESS_WEST, land.columns)
    share["Residential"] = HOMES_WEST
    two = pd.DataFrame({"west": land.loc[sa1] * share, sa1: land.loc[sa1] * (1 - share)}).T
    land = pd.concat([land.drop(sa1), two])
    sa2_of = mb.groupby("SA1_CODE_2021").SA2_CODE_2021.first()
    sa2_of["west"] = sa2_of[sa1]
    w09 = zoning.place_of_work(data / "raw/abs/2021_WPP_SA2_for_QLD_short-header.zip").loc[sa2]
    jobs, by_division = zoning.employment(land, w09, sa2_of.loc[land.index])
    jobs["jobs_agriculture_mining_construction"] = sum(by_division[d] for d in ["AgFF", "Min", "Const"])
    jobs["jobs_manufacturing_transport_wholesale"] = sum(by_division[d] for d in ["Mnf", "EGWWS", "WST", "TPW"])
    return jobs.loc["west"] / (jobs.loc["west"] + jobs.loc[sa1])


def split_network(project: Project) -> None:
    """The polygons, the centroid of the new zone and its connectors"""
    zones = project.tables.zones.data.set_index("zone_id")
    if NEW in zones.index:
        return
    estate, rest = split_polygon(zones.geometry[ZONE])
    with project.db_connection as connection:
        connection.execute(
            "UPDATE zones SET geometry=GeomFromWKB(?, 4326) WHERE zone_id=?", [shapely.to_wkb(rest), ZONE]
        )
    new = {"zone_id": [NEW], "name": [zones["name"][ZONE]]}
    project.tables.zones.insert_from(gpd.GeoDataFrame(new, geometry=[estate], crs=4326))
    centre = shapely.Point(CENTRE)
    centroid = gpd.GeoDataFrame({"node_id": [NEW], "is_centroid": [1]}, geometry=[centre], crs=4326)
    project.tables.nodes.insert_from(centroid)

    links = project.tables.links.data
    nodes = gpd.GeoSeries(project.tables.nodes.data.set_index("node_id").geometry, crs=4326)
    car = links[links.modes.str.contains("c") & (links.link_type != "centroid_connector")]
    ends = road_network.nearest_nodes(nodes[nodes.index.isin(pd.concat([car.a_node, car.b_node]))], ENTRANCE, UTM)
    lines = gpd.GeoSeries([shapely.LineString([centre, nodes[node]]) for node in ends], crs=4326)
    like = links[(links.a_node == ZONE) & (links.link_type == "centroid_connector")].iloc[0]
    like = like.drop(["link_id", "a_node", "b_node", "distance", "geometry", "free_flow_time"]).dropna()
    connectors = gpd.GeoDataFrame(
        [like.to_dict()] * len(lines), geometry=lines, crs=4326
    )  # at 30 km/h, as those of notebook 02
    connectors["free_flow_time"] = (lines.to_crs(UTM).length / 500).clip(lower=0.1)
    project.tables.links.insert_from(connectors)


def split_landuse(folder: Path, data: Path) -> None:
    """The columns of the zones layer"""
    with Project.open(folder) as project:
        split_network(project)
    with contextlib.closing(sqlite3.connect(folder / "project_database.sqlite")) as database:
        table = pd.read_sql("SELECT * FROM zones", database, index_col="zone_id").drop(columns="geometry")
    if not pd.isna(table.households[NEW]):
        return
    table = table.drop(index=NEW)
    jobs = west_shares(data, table.set_index("name").households, table["name"][ZONE])
    share = pd.Series(HOMES_WEST, ["households", "persons", "dwellings"])
    old = table.loc[ZONE]
    estate = old.drop(["ogc_fid", "area", "name"]).copy()
    for column in share.index:
        estate[column] = round(old[column] * share[column])
    for column in jobs.index:
        estate[column] = old[column] * jobs[column]
    for column in ("enrol_primary", "enrol_secondary", "enrol_tertiary"):
        if old[column]:
            raise ValueError("the zone has a school: say in which part it is")
    rest = old.drop(["ogc_fid", "area", "name"]).copy()
    for column in [*share.index, *jobs.index]:
        rest[column] = old[column] - estate[column]
    with Project.open(folder) as project:
        areas = gpd.GeoSeries(project.tables.zones.data.set_index("zone_id").geometry, crs=4326).to_crs(UTM).area
        # the area of the SA1 is kept as notebook 01 measured it, in the proportions of the two polygons
        estate["area_km2"] = old.area_km2 * areas[NEW] / (areas[NEW] + areas[ZONE])
        rest["area_km2"] = old.area_km2 - estate.area_km2
        with project.db_connection as connection:
            for zone, row in ((ZONE, rest), (NEW, estate)):
                row["density"] = row.households / row.area_km2
                fields = ", ".join(f'"{column}"=?' for column in row.index)
                values = [value.item() if hasattr(value, "item") else value for value in row]
                connection.execute(f"UPDATE zones SET {fields} WHERE zone_id=?", [*values, zone])


def split_population(folder: Path) -> None:
    """The tables of the population synthesis: everyone lives where the households are"""
    for name in ("zone_controls", "zone_ages", "zone_incomes", "zone_industries"):
        path = folder / f"inputs/population/{name}.csv"
        table = pd.read_csv(path)
        if NEW in table.zone_id.to_numpy():
            continue
        at = table.zone_id == ZONE
        values = table.columns.drop(["zone_id", "sa1_code", "sex"], errors="ignore")
        estate = table[at].assign(zone_id=NEW)
        estate[values] = estate[values] * HOMES_WEST
        if "households" in values:
            estate["households"] = estate.households.round().astype(int)
        table[values] = table[values].astype(estate[values].dtypes)
        table.loc[at, values] = table.loc[at, values].to_numpy() - estate[values].to_numpy()
        pd.concat([table, estate]).to_csv(path, index=False)


def split_files(folder: Path) -> None:
    """The zone count of the district, and the zones layer of notebook 01 that maps and reports read"""
    districts = pd.read_csv(folder / "inputs/districts.csv")
    with contextlib.closing(sqlite3.connect(folder / "project_database.sqlite")) as database:
        district = pd.read_sql("SELECT district FROM zones", database).district
    districts["zones"] = districts.district.map(district.value_counts())
    districts.to_csv(folder / "inputs/districts.csv", index=False)
    # the notebooks write it in the project; the model's copy is beside the project now
    for path in (folder / "development/zones.gpkg", folder.resolve().parent / "development/zones.gpkg"):
        if not path.exists():
            continue
        zones = gpd.read_file(path, layer="zones")
        if NEW in zones.zone_id.to_numpy():
            continue
        at = zones.zone_id == ZONE
        lonlat = zones[at].geometry.to_crs(4326).iloc[0]
        estate, rest = gpd.GeoSeries(split_polygon(lonlat), crs=4326).to_crs(zones.crs)
        new = zones[at].assign(zone_id=NEW, geometry=[estate])
        zones.loc[at, "geometry"] = gpd.GeoSeries([rest], index=zones.index[at], crs=zones.crs)
        pd.concat([zones, new]).to_file(path, layer="zones", driver="GPKG")


def apply(project: Path, data: Path) -> None:
    """Splits the zone in the project's database and inputs; `data` is the folder of the notebooks' data"""
    split_landuse(project, data)
    split_population(project)
    split_files(project)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project", type=Path)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[1] / "data")
    args = parser.parse_args()
    apply(args.project, args.data)


if __name__ == "__main__":
    main()
