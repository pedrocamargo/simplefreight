"""What service vehicles do in a day, from household travel surveys that record people's work away from the workplace

python work_tours.py toowoomba   # with the Python of the Toowoomba model, which reads Access files
python work_tours.py chicago
python work_tours.py france
python work_tours.py summary

A tour leaves the home or the workplace, makes one or more work stops elsewhere and ends at the next home or workplace.
Only drivers count. Goods drivers are few in these surveys, so this is about trades, sales, care and other services.

- Toowoomba: Queensland Household Travel Survey 2019-20, Department of Transport and Main Roads, CC BY 4.0.
- Chicago: My Daily Travel 2018-19, CMAP; its terms are still to be checked before publishing a value from it.
- France: Enquête mobilité des personnes 2018-19, SDES, Licence Ouverte 2.0. It leaves out the rounds of professional
  drivers and gives a round of visits as one trip with its number of stops.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path(__file__).parent / "work"
MODELS = Path("D:/OL/AequilibraE/Models")
TRADES = {
    "toowoomba": {"3": "trades", "7": "drivers and labourers", "8": "drivers and labourers", "1": "managers",
                  "2": "professionals", "4": "care", "5": "sales and office", "6": "sales and office"},
    "chicago": {**dict.fromkeys((47, 49, 51, 37, 45), "trades"), 53: "drivers and labourers", 11: "managers",
                **dict.fromkeys((13, 15, 17, 19, 21, 23, 25, 27, 29), "professionals"),
                **dict.fromkeys((31, 33, 35, 39), "care"), 41: "sales and office", 43: "sales and office"},
}  # fmt: skip


def toowoomba() -> pd.DataFrame:
    """A row per movement: person, order, kind of place at its end, times in minutes of the day, minutes and km"""
    import pyodbc

    path = MODELS / "Toowoomba/data/raw/hts/qts_2019_20/2019-20twbqtserv11.accdb"
    base = pyodbc.connect(f"DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={path};ReadOnly=1;")
    stops, people, vehicles, homes = (
        pd.read_sql(f"SELECT * FROM [{table}]", base)
        for table in ("4_QTS_STOPS", "2_QTS_PERSONS", "3_QTS_VEHICLES", "1_QTS_HOUSEHOLDS")
    )
    people = people.merge(homes[["HHID", "TRAVDOW", "HOME_SA1_2016", "STRATA_LGA"]], on="HHID")
    places = {"Go home": "home", "Work (my workplace)": "workplace", "Work (other work reason)": "visit"}
    out = stops.sort_values(["PERSID", "STOPNO"]).merge(vehicles[["VEHID", "TYPE"]], on="VEHID", how="left")
    place = out.DESTPURP.map(places).fillna("other").where(out.DESTPLACE != "My home", "home")
    place = place.mask((place == "visit") & (out.DESTPLACE == "My workplace"), "workplace")
    out = pd.DataFrame(
        {
            "person": out.PERSID, "place": place, "origin": out.ORIGSA1_2016, "destination": out.DESTSA1_2016,
            "from_home": out.ORIGPURP.isin(["At Home", "Go home"]) | (out.ORIGPLACE == "My home"),
            "drives": out.MODE.isin(["Car driver", "Truck driver"]),
            "vehicle": np.where(out.MODE == "Truck driver", "truck", out.TYPE.fillna("not of the household")),
            "leaves": out.STARTIME + 240, "arrives": out.ARRTIME + 240,  # from 4 am in the survey
             "stays": out.DURATION, "minutes": out.TRAVTIME,
            "km": out.DISTANCE,
        }
    )  # fmt: skip
    people = people.rename(columns={"PERSID": "person", "PERSWGT19": "weight", "INDUSTRY": "industry"})
    people["trade"] = people["ANZSCO_1-digit"].map(lambda code: f"{code:.0f}").map(TRADES["toowoomba"])
    people["works"] = people.WORKSTATUS
    people.to_parquet(WORK / "toowoomba_people.parquet")
    return out.merge(people[["person", "weight", "industry", "trade", "TRAVDOW", "HOME_SA1_2016"]], on="person")


def chicago() -> pd.DataFrame:
    folder = MODELS / "Chicago/data/raw/survey/cmap_datahub/MyDailyTravel_2018_2019/MyDailyTravelData"
    columns = ["sampno", "perno", "placeno", "locno", "arrtime", "deptime", "travtime", "actdur", "distance", "mode",
               "vehno", "tpurp"]  # fmt: skip
    place = pd.read_csv(folder / "place.csv", usecols=columns, low_memory=False)
    people = pd.read_csv(folder / "person.csv", low_memory=False).rename(columns={"wtperfin": "weight"})
    spots = pd.read_csv(folder / "location.csv", low_memory=False)
    spots = spots.drop_duplicates(["sampno", "locno"])[["sampno", "locno", "home", "latitude", "longitude"]]
    vehicles = pd.read_csv(folder / "vehicle.csv", usecols=["sampno", "vehno", "body"])
    place = place.merge(spots, on=["sampno", "locno"], how="left").merge(vehicles, on=["sampno", "vehno"], how="left")
    place = place.sort_values(["sampno", "perno", "placeno"])
    kind = place.tpurp.map({4: "visit", 5: "visit", 3: "workplace"}).fillna("other").where(place.home != 1, "home")
    person = place.sampno.astype(str) + "/" + place.perno.astype(str)
    arrives, leaves = pd.to_datetime(place.arrtime), pd.to_datetime(place.deptime)
    day = arrives.groupby(person).transform("min").dt.normalize()
    clock = lambda times: (times - day).dt.total_seconds() / 60  # noqa: E731
    before = person.groupby(person)
    out = pd.DataFrame(
        {
            "person": person, "place": kind, "latitude": place.latitude, "longitude": place.longitude,
            "from_latitude": place.latitude.groupby(person).shift(),
            "from_longitude": place.longitude.groupby(person).shift(),
            "from_home": kind.groupby(person).shift() == "home",
            "drives": place["mode"] == 202,
            "vehicle": place.body.map({1: "car", 3: "car", 2: "van", 4: "pickup", 5: "truck"})
            .fillna("not of the household"),
            "leaves": clock(leaves.groupby(person).shift()), "arrives": clock(arrives), "stays": place.actdur,
            "minutes": place.travtime, "km": place.distance * 1.609344,
        }
    )[before.cumcount() > 0]  # fmt: skip
    people["person"] = people.sampno.astype(str) + "/" + people.perno.astype(str)
    people["trade"], people["industry"] = people.occup.map(TRADES["chicago"]), people.indus.astype(str)
    people["works"] = people.jobs
    people[["person", "weight", "trade", "industry", "works", "wplace"]].to_parquet(WORK / "chicago_people.parquet")
    return out.merge(people[["person", "weight", "industry", "trade", "wplace"]], on="person")


def france() -> pd.DataFrame:
    folder = MODELS / "Lyon/data/raw/surveys/emp2019/v4"
    moves = pd.read_csv(folder / "5. k_deploc_public_V4.csv", encoding="latin1", low_memory=False)
    people = pd.read_csv(folder / "tcm_ind_kish_public_V3.csv", sep=";", encoding="latin1", low_memory=False)
    trades = dict.fromkeys((21, 47, 48, 62, 63, 67, 68), "trades") | {
        64: "drivers and labourers",
        65: "drivers and labourers",
    }
    trades |= dict.fromkeys((43, 52, 56), "care") | dict.fromkeys((22, 46, 54, 55), "sales and office")
    trades |= dict.fromkeys((23, 31, 33, 34, 35, 37, 38, 42, 45), "professionals")
    moves = moves.sort_values(["IDENT_IND", "num_dep"])
    clock = lambda times: pd.to_timedelta(times, errors="coerce").dt.total_seconds() / 60  # noqa: E731
    place = moves.MMOTIFDES.map({1.1: "home", 9.1: "workplace", 9.2: "visit", 9.3: "visit", 9.4: "visit", 9.5: "visit"})
    vehicle = moves.MVEHEXT.map({"4": "company vehicle", "7": "van"}).fillna("not of the household")
    out = pd.DataFrame(
        {
            "person": moves.IDENT_IND.astype(str), "place": place.fillna("other"), "from_home": moves.MORIDOM == 1,
            "drives": moves.mtp == 3.1, "vehicle": vehicle.mask(moves.MVEH.str.match(r"0\d"), "household vehicle"),
            "leaves": clock(moves.MORIHDEP), "arrives": clock(moves.MDESHARR), "stays": moves.DURACT,
            "minutes": moves.DUREE, "km": moves.MDISTTOT_fin, "weight": moves.POND_JOUR, "round": moves.MNBARRETT,
        }
    )  # fmt: skip
    about = people.set_index(people.ident_ind.astype(str)).CS42
    before = out.place.groupby(out.person).shift()
    out["from_home"] = np.where(before.isna(), out.from_home, before == "home")
    return out.assign(trade=out.person.map(about).map(trades), industry=None)


def tours(moves: pd.DataFrame) -> pd.DataFrame:
    """The movements of the tours with work stops, each with its tour and its rank there"""
    moves = moves.reset_index(drop=True)
    ends = moves.place.isin(["home", "workplace"])
    moves["tour"] = moves.person + "#" + (ends.groupby(moves.person).cumsum() - ends).astype(str)
    of_tour = moves.groupby("tour")
    drives = of_tour.drives.transform("mean") > 0.5
    moves = moves[of_tour.place.transform(lambda place: (place == "visit").any()) & drives].copy()
    moves["rank"] = moves.groupby("tour").cumcount()
    moves["closed"] = moves.groupby("tour").place.transform("last").isin(["home", "workplace"])
    return moves


def summary() -> None:
    rows, starts = [], {}
    for survey in ("toowoomba", "chicago", "france"):
        moves = pd.read_parquet(WORK / f"{survey}.parquet")
        first = moves[moves["rank"] == 0].set_index("tour")
        visits = moves[moves.place == "visit"]
        table = first[["vehicle", "trade", "weight", "leaves", "from_home", "person"]].copy()
        by_tour = moves.groupby("tour")
        table["stops"] = moves[~moves.place.isin(["home", "workplace"])].groupby("tour").size()
        table["visits"] = visits.groupby("tour").size()
        table["km"], table["minutes"] = by_tour.km.sum(), by_tour.minutes.sum()
        table["ends_home"] = by_tour.place.last() == "home"
        van = table.vehicle.isin(["van", "pickup", "company vehicle"])
        groups = {
            "all": table.weight > 0,
            "vans, utes, pickups, company vehicles": van,
            "cars": table.vehicle == "car",
            "not of the household": table.vehicle == "not of the household",
            "trucks": table.vehicle == "truck",
        }
        groups |= {trade: table.trade == trade for trade in sorted(table.trade.dropna().unique())}
        groups["trades by van"] = van & (table.trade == "trades")
        for name, at in groups.items():
            here, mine = table[at], visits[visits.tour.isin(table.index[at])]
            if len(here) < 15:
                continue
            mean = lambda values, weight=here.weight: np.average(values, weights=weight)  # noqa: E731
            legs = moves[moves.tour.isin(here.index)]
            rows.append(
                {"survey": survey, "group": name, "people": here.person.nunique(), "tours": len(here),
                 "visits a tour": mean(here.visits), "one visit": mean(here.visits == 1),
                 "stops a tour": mean(here.stops), "minutes at a visit": mine.stays.median(),
                 "mean": np.average(mine.stays.fillna(0), weights=mine.weight),
                 "minutes a trip": legs.minutes.median(), "km a trip": legs.km.median(), "km a tour": here.km.median(),
                 "from home": mean(here.from_home), "ends home": mean(here.ends_home),
                 "median start": f"{here.leaves.median() // 60:.0f}:{here.leaves.median() % 60:02.0f}"}
            )  # fmt: skip
        hour = (table.leaves // 60 % 24).astype(int)
        starts[survey] = table.weight.groupby(hour).sum() / table.weight.sum()
        starts[f"{survey}, vans"] = table.weight[van].groupby(hour[van]).sum() / table.weight[van].sum()
    print(pd.DataFrame(rows).round(2).to_string(index=False))
    print(pd.DataFrame(starts).fillna(0).round(3).to_string())


if __name__ == "__main__":
    if sys.argv[1] == "summary":
        summary()
    else:
        found = tours({"toowoomba": toowoomba, "chicago": chicago, "france": france}[sys.argv[1]]())
        found.to_parquet(WORK / f"{sys.argv[1]}.parquet")
        print(sys.argv[1], found.tour.nunique(), "tours,", (found.place == "visit").sum(), "work stops,",
              f"{found.groupby('tour').closed.first().mean():.0%} end at a home or workplace")  # fmt: skip
