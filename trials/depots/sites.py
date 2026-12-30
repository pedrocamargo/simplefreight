"""The sites of parcel and express carriers in the Lyon model's region, from the business register (Insee's Sirene)

python sites.py extract   # sites of post, couriers and express freight, and others with a carrier's name on the sign
"""

import re
import sys
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.dataset as ds

HERE = Path(__file__).resolve().parent
WORK, INSEE = HERE / "work", Path("D:/OL/AequilibraE/Models/Lyon/data/raw/insee")
REGION = ["01", "03", "07", "15", "26", "38", "42", "43", "63", "69", "73", "74"]
NAMES = {
    "siren": "siren",
    "siret": "siret",
    "trancheEffectifsEtablissement": "band",
    "activitePrincipaleEtablissement": "naf",
    "enseigne1Etablissement": "sign",
    "denominationUsuelleEtablissement": "usual",
    "libelleCommuneEtablissement": "town",
    "codeCommuneEtablissement": "commune",
}
CARRIERS = (
    r"CHRONOPOST|\bDPD\b|EXAPAQ|\bGLS\b|\bUPS\b|\bDHL\b|FEDEX|\bTNT\b|COLIS PRIVE|MONDIAL RELAY|RELAIS COLIS"
    r"|AMAZON|COLISSIMO|FRANCE EXPRESS|CIBLEX"
)


def extract() -> None:
    field = pc.field
    signed = pc.match_substring_regex(field("enseigne1Etablissement"), CARRIERS) | pc.match_substring_regex(
        field("denominationUsuelleEtablissement"), CARRIERS
    )
    trade = field("activitePrincipaleEtablissement").isin(["53.10Z", "53.20Z", "52.29A"])
    table = ds.dataset(INSEE / "StockEtablissement_2026-12.parquet").to_table(
        columns=list(NAMES), filter=(field("etatAdministratifEtablissement") == "A") & (trade | signed)
    )
    every = table.to_pandas().rename(columns=NAMES)
    text = every.sign.fillna("") + " " + every.usual.fillna("")
    every["carrier"] = [m[0] if (m := re.findall(CARRIERS, t)) else None for t in text]
    every.to_parquet(WORK / "register.parquet")
    print(len(every), "sites in France")


if __name__ == "__main__":
    {"extract": extract}[sys.argv[1]]()
