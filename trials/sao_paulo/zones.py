"""Jobs of the São Paulo region by zone and by the industries of its freight survey

python zones.py    # into the zone table of a copy of the model's project database, in project/

From the model's downloads: the register of establishments RAIS 2023, placed by postcode with the addresses of the 2022
census (CNEFE), as the model's prep/02_landuse.py does. RAIS has formal jobs only.
"""

import os
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "3")

import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).parent
MODEL = Path("D:/OL/AequilibraE/Models/Sao_Paulo")
PROJECT = HERE / "project"  # only the database of the model's project, with the new columns
WORK = HERE / "work"
INDUSTRIES = {  # sectors of the survey, name of the columns: its description
    "construction": ([1, 2], "mining and construction"),
    "manufacturing": ([3, 4, 5], "manufacturing"),
    "repair": ([6], "repair of vehicles and machines"),
    "utilities_waste": ([7], "water, sewage, waste and other utilities"),
    "wholesale": ([8, 9, 10], "wholesale trade"),
    "supermarkets": ([11], "supermarkets and general stores"),
    "other_retail": ([12], "other retail trade"),
    "road_freight": ([13], "road freight transport"),
    "storage_other_transport": ([14], "storage, post, couriers and other transport but of passengers"),
    "food_lodging": ([15], "restaurants and hotels"),
    "services": ([16, 17], "other services"),
}
ELSEWHERE = [78, 80, 81, 82, 84]  # register their jobs where few of them work, as the model has it: left out


def industry(cnae: pd.Series) -> pd.Series:
    """The industry of an establishment by its CNAE 2.0 subclass, of 7 digits; empty for those left out"""
    group, division = cnae.str[:3].astype(int), cnae.str[:2].astype(int)
    repair = (division == 33) | (group == 452) | (cnae.str[:4] == "4543") | (group == 951)
    passengers = division.eq(49) & ~group.isin([493, 494])
    return pd.Series(
        np.select(
            [
                repair,
                passengers | division.isin(ELSEWHERE) | division.isin([1, 2, 3]),
                division.between(5, 9) | division.between(41, 43),
                division.between(10, 32),
                division.between(35, 39),
                division == 46,
                group == 471,
                division.isin([45, 47]),
                group == 493,
                division.between(49, 53),
                division.isin([55, 56]),
            ],
            ["repair", "", "construction", "manufacturing", "utilities_waste", "wholesale", "supermarkets"]
            + ["other_retail", "road_freight", "storage_other_transport", "food_lodging"],
            "services",
        ),
        cnae.index,
    )


def establishments(municipalities: set[int]) -> pd.DataFrame:
    folder = WORK / "rais"
    if not list(folder.glob("*ESTAB*")):
        folder.mkdir(parents=True, exist_ok=True)
        archive = MODEL / "data/raw/rais/RAIS_ESTAB_PUB.7z"
        subprocess.run([f"{os.environ['SYSTEMROOT']}/System32/tar.exe", "-xf", archive, "-C", folder], check=True)
    file = next(folder.glob("*ESTAB*"))
    header = pd.read_csv(file, encoding="latin-1", nrows=0).columns
    patterns = {r"^Munic": "municipality", r"^CNAE 2\.0 Sub": "cnae", r"Ativos$": "jobs", r"^CEP Estab": "cep"}
    names = {next(c for c in header if re.search(p, c)): name for p, name in patterns.items()}
    names[next(c for c in header if c.startswith("Natureza"))] = "nature"
    parts = []
    for chunk in pd.read_csv(file, encoding="latin-1", usecols=list(names), dtype={"CEP Estab": str}, chunksize=10**6):
        chunk = chunk.rename(columns=names)
        parts.append(chunk[chunk.municipality.isin(municipalities) & (chunk.jobs > 0)])
    return pd.concat(parts, ignore_index=True)


def postcodes() -> pd.DataFrame:
    """The mean position of the addresses of each postcode"""
    path = WORK / "postcodes.parquet"
    if path.exists():
        return pd.read_parquet(path)

    def read(archive: Path) -> pd.DataFrame:
        columns = ["CEP", "LATITUDE", "LONGITUDE"]
        with zipfile.ZipFile(archive) as z, z.open(z.namelist()[0]) as file:
            table = pd.read_csv(file, sep=";", usecols=columns, dtype={"CEP": str}, engine="pyarrow").dropna()
        return table.groupby("CEP").agg(["sum", "count"])

    with ThreadPoolExecutor(3) as pool:
        both = pd.concat(pool.map(read, sorted((MODEL / "data/raw/cnefe").glob("*.zip")))).groupby(level=0).sum()
    mean = pd.DataFrame({name: both[name, "sum"] / both[name, "count"] for name in ("LATITUDE", "LONGITUDE")})
    mean.to_parquet(path)
    return mean


def main() -> None:
    PROJECT.mkdir(exist_ok=True)
    for name in ("project_database.sqlite", "parameters.yml"):
        shutil.copy(MODEL / "project" / name, PROJECT / name)
    municipalities = {int(path.name[:7]) // 10 for path in (MODEL / "data/raw/cnefe").glob("*.zip")}
    places, table = postcodes(), establishments(municipalities)
    table["industry"] = industry(table.cnae.astype(str).str.strip().str.zfill(7))
    table = table[table.industry.ne("") & (table.nature // 1000 != 1)]  # not the public administration
    cep = table.cep.str.strip().str.zfill(8)
    near = [cep, cep.str[:5] + "000"]  # a large user's own postcode is not in the census: its street's, or its area's
    where = [places.reindex(by).set_axis(table.index) for by in near]
    where.append(places.groupby(places.index.str[:5]).mean().reindex(cep.str[:5]).set_axis(table.index))
    print(f"postcode found for {where[0].LATITUDE.notna().mean():.1%} of {len(table):,} establishments")
    where = where[0].fillna(where[1]).fillna(where[2])
    points = gpd.GeoDataFrame(table, geometry=gpd.points_from_xy(where.LONGITUDE, where.LATITUDE), crs=4674)
    areas = gpd.read_file(PROJECT / "project_database.sqlite", layer="zones")[["zone_id", "geometry"]]
    points = points[where.LATITUDE.notna()].to_crs(31983)
    placed = gpd.sjoin_nearest(points, areas.to_crs(31983), max_distance=2000)
    placed = placed[~placed.index.duplicated()]
    print(f"{len(placed) / len(table):.1%} of them, {placed.jobs.sum() / table.jobs.sum():.1%} of the jobs, in a zone")
    placed.drop(columns="geometry").to_parquet(WORK / "establishments.parquet")

    placed["root_jobs"] = np.sqrt(placed.jobs)  # what the tours of an establishment follow (survey.py)
    new, about = pd.DataFrame(index=np.sort(areas.zone_id)), {}
    whats = {"jobs": "Formal jobs in {}", "root_jobs": "Sum of the square roots of the formal jobs of each site in {}"}
    for kind, what in whats.items():
        table = placed.pivot_table(index="zone_id", columns="industry", values=kind, aggfunc="sum", fill_value=0)
        for name, (_, text) in INDUSTRIES.items():
            new[f"{kind}_{name}"] = table[name].reindex(new.index, fill_value=0).astype(float)
            about[f"{kind}_{name}"] = f"{what.format(text)} (RAIS 2023, placed by postcode)"
    sys.path.insert(0, "D:/OL/AequilibraE/Models/Toowoomba/notebooks")
    import landuse_db

    landuse_db.write(PROJECT, new.rename_axis("zone_id"), about)
    print(new.sum().astype(int).to_string())


if __name__ == "__main__":
    main()
