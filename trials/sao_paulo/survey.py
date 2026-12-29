"""Goods tours of São Paulo's firms, estimated from the freight survey of 2015-16 (CET), and the settings they make

python survey.py    # writes settings.yml and targets.csv
python survey.py test    # which formula gives the tours of firms left out of its fit

What the answers mean, and what is assumed, is in README.md. The survey covers goods only: no trades or services.
"""

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import openmatrix as omx
import pandas as pd
import yaml
from scipy.optimize import minimize
from zones import INDUSTRIES, MODEL, PROJECT, WORK

HERE = Path(__file__).parent
SURVEY = MODEL / "data/raw/cet_cargas"
FLEET = ["MOTOCICLETA", "UTILITARIO", "VUC", "TOCO", "TRUCK", "CARRETA", "BITREM", "TREMINHAO", "OUTROVEIC"]
SEGMENTS = {  # its vehicles in the survey, and minutes at a stop, which the survey doesn't ask: an assumption
    "vans": (["MOTOCICLETA", "UTILITARIO", "OUTROVEIC"], "lcv", 15),
    "small_trucks": (["VUC", "TOCO"], "truck_small", 25),
    "medium_trucks": (["TRUCK"], "truck_medium", 40),
    "large_trucks": (["CARRETA", "BITREM", "TREMINHAO"], "truck_large", 60),
}
MOVED_BY = {1: "vans", 2: "vans", 9: "vans", 3: "small_trucks", 4: "small_trucks", 5: "medium_trucks"}
MOVED_BY |= dict.fromkeys([6, 7, 8], "large_trucks")
JOBS = dict(zip("123456789", [2, 7, 14, 32, 70, 160, 350, 700, 1800], strict=True))  # middle of each size band
BANDS = {1: (5, 7), 2: (7, 10), 3: (10, 14), 4: (14, 16), 5: (16, 19), 6: (19, 21), 7: (21, 24), 8: (0, 5)}
PERIODS = {
    "early": (3, 6), "am_peak": (6, 8), "am_shoulder": (8, 10), "midday": (10, 16), "pm_shoulder": (16, 17),
    "pm_peak": (17, 19), "evening": (19, 21), "night": (21, 3),
}  # fmt: skip
CITY = 355030
TRUCKS = [name for name in SEGMENTS if name != "vans"]


def read_survey() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The firms, with their tours a day by segment, and the goods movements"""
    file = SURVEY / "base-od-cargas-08022017-1-.csv"
    data = pd.read_csv(file, sep=";", encoding="latin-1", decimal=",", low_memory=False).copy()
    industry = {sector: name for name, (sectors, _) in INDUSTRIES.items() for sector in sectors}
    data = data.assign(industry=data.SETOR_EMP.map(industry))
    firms = data.drop_duplicates("ID_EMP").set_index("ID_EMP")
    ages = ("ATE_2004", "2004_A_2012", "APOS_2012")
    fleet = pd.DataFrame({v: firms[[f"{v}_{age}_EMP" for age in ages]].sum(axis=1) for v in FLEET})
    size, stated = fleet.sum(axis=1), firms.VEIC_NUMERO_VIAGEM_EMP
    sent = firms.EXP_NUMERO_DIA_EMP * firms.VEIC_PROPRIOS_PERC_EMP / 100  # shipments a day in the firm's own vehicles
    # Trips a day are the fleet's where it is small. Large firms gave those of a vehicle: their shipments say more
    tours = np.where(size <= 5, np.minimum(stated, 10 * size), np.clip(np.maximum(sent, stated), 1, 3 * size))
    tours = np.where((size == 0) | ((stated == 0) & (sent == 0)), 0, tours)
    out = pd.DataFrame(
        {
            "industry": firms.industry,
            "jobs": firms.FAIXA_EMPREGADOS_EMP.str.strip().str[0].map(JOBS).astype(float),
            "weight": firms.FE_EMP,
            "stops": firms.VEIC_PARADA_VIAGEM_EMP.clip(1, 30),
            "km": firms.VEIC_DISTANCIA_VIAGEM_EMP,
            "tours": tours,
        }
    )
    for name, (types, _, _) in SEGMENTS.items():
        out[name] = tours * fleet[types].sum(axis=1) / size.clip(lower=1)
    moves = data[data.FE_MOV.notna() & data.ZONA_MOV.notna() & (data.ZONA_INST <= 49)]
    moves = pd.DataFrame(
        {
            "firm": moves.ID_EMP,
            "industry": moves.industry,
            "segment": moves.TIPO_VEIC_MOV.map(MOVED_BY),
            "sent": moves.TIPO_MOV.str.startswith("Exp"),
            "hours": moves.FAIXA_HORARIA_MOV,
            "at": moves.ZONA_INST.astype(int),
            "other": moves.ZONA_MOV.astype(int),
            "weight": moves.FE_MOV.clip(upper=moves.FE_MOV.quantile(0.99)),
        }
    )
    return out, moves.dropna(subset=["segment"])


def city_and_region_roots() -> tuple[pd.Series, pd.Series]:
    """The sum over establishments of the square root of the jobs, by industry"""
    table = pd.read_parquet(WORK / "establishments.parquet")
    roots = np.sqrt(table.jobs)
    city = table.municipality == CITY
    return tuple(roots[at].groupby(table.industry[at]).sum().reindex(INDUSTRIES) for at in (city, city | ~city))


def survey_zones() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Minutes between the 49 zones of the survey, and their root jobs by industry and households"""
    areas = gpd.read_file(f"zip://{SURVEY}/zonamento_interno.zip").set_crs(4326, allow_override=True)
    zones = gpd.read_file(PROJECT / "project_database.sqlite", layer="zones").sort_values("zone_id")
    centres = gpd.GeoDataFrame(geometry=zones.to_crs(31983).centroid.to_crs(4326).to_numpy(), crs=4326)
    inside = gpd.sjoin(centres, areas[["N_ZonaOD_C", "geometry"]], how="left")
    at = inside[~inside.index.duplicated()].N_ZonaOD_C.fillna(0).to_numpy(int)
    roots = zones[[f"root_jobs_{name}" for name in INDUSTRIES]].to_numpy(float)
    with omx.open_file(str(MODEL / "project/matrices/skims_road_midday_iter03.omx")) as skims:
        minutes = np.array(skims["time"])[: len(zones), : len(zones)]
    minutes[~np.isfinite(minutes)] = 300
    member = np.array([at == zone for zone in range(1, 50)], float)
    share = member * roots.sum(1)
    share /= share.sum(1, keepdims=True)
    return share @ minutes @ share.T, member @ roots, member @ zones.households.to_numpy(float)


def where_to(sent: pd.DataFrame, rates: np.ndarray, zones: tuple) -> tuple[np.ndarray, np.ndarray]:
    """The coefficient of time and the part of the deliveries that households attract, with their 90% range by firm"""
    minutes, roots, households = zones
    start, end = sent["at"].to_numpy() - 1, sent.other.to_numpy() - 1
    weight = 1 / np.sqrt(sent.groupby("firm").weight.transform("size").to_numpy())  # a firm's are alike
    _, firm = np.unique(sent.firm, return_inverse=True)
    trade, homes = roots @ rates / (roots @ rates).sum(), households / households.sum()

    def fit(copies: np.ndarray) -> np.ndarray:
        def loss(p: np.ndarray) -> float:
            part = 1 / (1 + np.exp(-p[1]))
            u = np.log((1 - part) * trade + part * homes) + p[0] * minutes
            u -= np.log(np.exp(u).sum(1, keepdims=True))
            return -(copies[firm] * weight * u[start, end]).sum() + 0.05 * (p[1] + 1) ** 2

        found = minimize(loss, [-0.05, -1], method="Nelder-Mead", options={"maxiter": 120}).x
        return np.array([found[0], 1 / (1 + np.exp(-found[1]))])

    count, draw = firm.max() + 1, np.random.default_rng(1)
    again = [fit(np.bincount(draw.integers(0, count, count), minlength=count)) for _ in range(40)]
    return fit(np.ones(count)), np.quantile(again, [0.05, 0.95], axis=0)


def local_firms(firms: pd.DataFrame, moves: pd.DataFrame, segment: str) -> pd.DataFrame:
    """Firms with mostly vehicles of a segment that send few of their goods beyond the region"""
    sent = moves[moves.sent]
    leaves = (sent.other > 76).groupby(sent.firm).mean().reindex(firms.index).fillna(0)
    return firms[(firms[segment] > 0.5 * firms.tours) & (leaves < 0.25) & firms.km.between(1, 400)]


def by_hour(moves: pd.DataFrame) -> np.ndarray:
    """Share of each clock hour, even within the hours of a band"""
    hours = np.zeros(24)
    for band, total in moves.groupby("hours").weight.sum().items():
        first, last = BANDS[int(band)]
        hours[first:last] += total / (last - first)
    return hours / hours.sum()


def main() -> None:
    firms, moves = read_survey()
    (roots, region_roots), zones = city_and_region_roots(), survey_zones()
    sent, received = moves[moves.sent], moves[~moves.sent]
    arrivals = received.pivot_table(index="industry", columns="segment", values="weight", aggfunc="sum")
    arrivals = arrivals.reindex(INDUSTRIES).fillna(0).div(roots, axis=0)

    inside = sent[sent.other <= 49]
    cars, cars_range = where_to(inside[inside.segment == "vans"], arrivals.vans.to_numpy(), zones)
    lorries = inside[inside.segment != "vans"]  # together: each size alone has too few firms
    trucks, trucks_range = where_to(lorries, arrivals[TRUCKS].sum(axis=1).to_numpy(), zones)
    print("minutes and part of households, vans:", cars.round(3), cars_range.round(3).tolist())
    print("minutes and part of households, trucks:", trucks.round(3), trucks_range.round(3).tolist())

    segments, targets = {}, []
    for name, (_, cls, minutes) in SEGMENTS.items():
        # Where tours start: the firms with their own vehicles. How many: what the region's establishments receive from
        # within it. The fleets state many more, but most of those are of a few large carriers
        tours = firms[name].clip(upper=firms[name].quantile(0.995)) * firms.weight
        rate = tours.groupby(firms.industry).sum().reindex(INDUSTRIES) / roots
        mine = received[received.segment == name]
        near = mine.weight[mine.other <= 76].sum() / mine.weight.sum()  # the rest is external traffic
        time, homes = cars if name == "vans" else trucks
        deliveries = (arrivals[name] * region_roots).sum() * near / (1 - homes)
        local = local_firms(firms, moves, name)
        weight = local.weight * local.tours.clip(upper=20)
        stops = np.average(local.stops, weights=weight)
        km = np.average(local.km / (local.stops + 1), weights=weight * (local.stops + 1))
        stated = (rate * region_roots).sum()
        print(f"{name}: {deliveries:,.0f} deliveries a day in the region, {near:.0%} of what is received comes from it")
        print(f"    {len(local)} local firms, {stops:.1f} stops a tour, {km:.1f} km a trip")
        print(f"    {deliveries / stops:,.0f} tours a day; {stated:,.0f} by what the fleets state")
        rate *= deliveries / stops / stated

        size = arrivals[name] / (arrivals[name] * roots).sum() * (1 - homes)
        pooled = TRUCKS[1:] if name in TRUCKS[1:] else [name]  # few movements by the larger trucks
        start = by_hour(sent[sent.segment.isin(pooled)])
        arrive = by_hour(received[received.segment.isin(pooled)])
        targets += [("stops_per_tour", name, None, stops), ("trip_km", name, None, km)]
        targets += [
            ("km_share", name, p, sum(arrive[h % 24] for h in range(a, b + 24 * (b < a))))
            for p, (a, b) in PERIODS.items()
        ]
        segments[name] = {
            "class": cls,
            "tour": "sequential",
            "vehicle_days": {f"root_jobs_{k}": round(float(v), 5) for k, v in rate.items() if v > 0},
            "start_hours": {h: round(float(v), 4) for h, v in enumerate(start) if v > 0},
            "next_stop": {
                "size": {f"root_jobs_{k}": round(float(1e6 * v), 4) for k, v in size.items() if v > 0}
                | {"households": round(float(1e6 * homes / zones[2].sum()), 4)},
                "time": round(float(time) / 2, 4),
                "time_to_end": round(float(time) / 2, 4),
            },
            "go_on": {"constant": round(float(np.log(max(stops - 1, 0.1))), 3), "hours": -0.05},
            "stop_minutes": minutes,
        }
    settings = {
        "seed": 1,
        "threads": 3,
        "zones": {"database": "project/project_database.sqlite", "table": "zones"},
        "periods": {name: list(hours) for name, hours in PERIODS.items()},
        "classes": [cls for _, cls, _ in SEGMENTS.values()],
        "segments": segments,
    }
    text = yaml.safe_dump(settings, sort_keys=False, allow_unicode=True, width=120, default_flow_style=None)
    (HERE / "settings.yml").write_text(
        "# Written by survey.py from São Paulo's freight survey: goods only. The minutes at a stop and the effect of\n"
        "# hours on going on are assumptions. See README.md.\n" + text,
        encoding="utf-8",
    )
    pd.DataFrame(targets, columns=["measure", "group", "period", "target"]).round(4).to_csv(
        HERE / "targets.csv", index=False
    )


def fit_rates(size: np.ndarray, tours: np.ndarray, weight: np.ndarray) -> np.ndarray:
    """Rates of a Poisson regression without a constant, drawn towards the common one as by five more average firms"""
    total = (weight[:, None] * size).sum(0)
    common = np.full(len(total), (weight * tours).sum() / total.sum())
    rates, prior = common.copy(), 5 * weight.mean() * tours.mean()
    for _ in range(300):
        rates = (rates * (size.T @ (weight * tours / (size @ rates + 1e-12))) + prior) / (total + prior / common)
    return rates


def test() -> None:
    """The part of the deviance that each formula explains, in firms left out of its fit (a tenth at a time)"""
    firms = read_survey()[0].dropna(subset=["jobs"])
    industry = pd.get_dummies(firms.industry).to_numpy(float)
    jobs, weight = firms.jobs.to_numpy()[:, None], firms.weight.to_numpy()
    formulas = {
        "jobs": jobs,
        "a rate per firm, by industry": industry,
        "jobs by industry": industry * jobs,
        "square root of the jobs, by industry": industry * np.sqrt(jobs),
    }
    fold = np.random.default_rng(0).permutation(len(firms)) % 10

    def deviance(y: np.ndarray, mean: np.ndarray) -> float:
        logs = np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / np.maximum(mean, 1e-6)), 0)
        return np.average(logs - y + mean, weights=weight)

    for name, tours in {"vans": firms.vans, "trucks": firms[TRUCKS].sum(axis=1)}.items():
        y = tours.clip(upper=tours.quantile(0.998)).to_numpy()
        flat = deviance(y, np.full(len(y), np.average(y, weights=weight)))
        for text, size in formulas.items():
            mean = np.empty(len(y))
            for k in range(10):
                mean[fold == k] = size[fold == k] @ fit_rates(size[fold != k], y[fold != k], weight[fold != k])
            print(f"{name}, {text}: {1 - deviance(y, mean) / flat:.0%}")


if __name__ == "__main__":
    test() if sys.argv[1:] == ["test"] else main()
