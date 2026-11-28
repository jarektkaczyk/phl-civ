"""Philippine Statistics Authority (PSA) OpenSTAT: the tables the map reads, through the PXWeb API.

Each table is fetched in two steps: its metadata (GET, JSON) gives the value codes of the variables, then a POST
query returns the selected cells as a PC-Axis file. Both files are cached in data/raw/ph_psa/ with the query.
The interim keeps each table as a cube: its variables (with their value texts) and its cells in file order.
"""

from __future__ import annotations

import datetime as _dt

import json

from ..core.source import Source, SourceInfo
from ._px import parse_px

API = "https://openstat.psa.gov.ph/PXWeb/api/v1/en/DB"

# key -> (table path, {variable: [value texts to keep]}; variables not named are kept whole, title for the Almanac)
TABLES = {
    "pop": ("1A/PO_2024/0221A6DLPD0.px", {}, "2024 Census of Population: population 2015, 2020 and 2024, land area "
            "and density by city and municipality"),
    "urban": ("1A/PO_2024/0241A6DPUP1.px", {}, "2024 Census of Population: urban population by city and "
              "municipality"),
    "households": ("1A/PO_2024/0191A6DTHP8.px", {}, "2024 Census of Population: households and average household "
                   "size by province and highly urbanized city"),
    "age": ("1A/PO_2024/0201A6DPAG0.px", {"Sex": ["Both Sexes"]}, "2024 Census of Population: household population "
            "by age group, province and highly urbanized city"),
    "poverty": ("1F/FY/0041F3DF02A.px", {}, "Official poverty statistics: poverty incidence among the population "
                "by region, province and highly urbanized city, 2018, 2021 and 2023"),
    "gdp": ("2A/PPA/0012A5FPPA0.px", {}, "Provincial Product Accounts: gross domestic product by province and "
            "highly urbanized city, 2018-2025"),
    "gdp_pc": ("2A/PPA/0092A5FPPA8.px", {}, "Provincial Product Accounts: per capita gross domestic product by "
               "province and highly urbanized city, 2018-2025"),
    "agri": ("2B/AA/VP/PR/0012B5EPP01.px", {"Type of Valuation": ["Current Prices"]}, "Value of production in "
             "agriculture and fisheries by province, 2018-2025"),
    "palay": ("2E/CS/0012E4EVCP0.px", {"Ecosystem/Croptype": ["Palay", "Corn"], "Period": ["Annual"],
                                       "Year": ["2023", "2024", "2025"]},
              "Palay and corn: volume of production by region and province"),
    "vehicles": ("3S/C13/0052H2BRTF0.px", {}, "Philippine Statistical Yearbook, Table 13.5: motor vehicles "
                 "registered by type, fuel and region, 2023 and 2024"),
    "airports": ("3S/C13/0102H2BACP0.px", {}, "Philippine Statistical Yearbook, Table 13.10a: aircraft, cargo and "
                 "passenger movement by airport, 2023 and 2024"),
}


class PhPsa(Source):
    info = SourceInfo(
        id="ph_psa",
        title="PSA OpenSTAT: census 2024, poverty, provincial product accounts, farm output, vehicles, airports",
        publisher="Philippine Statistics Authority (PSA)",
        homepage="https://openstat.psa.gov.ph/",
        license="Creative Commons Attribution 4.0 (CC BY 4.0), under the PSA OpenSTAT terms of use (https://openstat.psa.gov.ph/Terms)."
        " Source: Philippine Statistics Authority. Changes: tables joined to the map's areas and turned into rates per area.",
        description="Official statistics read from the PSA OpenSTAT database: the 2024 Census of Population (people, "
        "land area and urban population per city and municipality; households and age per province), poverty "
        "incidence 2018-2023, gross domestic product per province 2018-2025, the value of farm and fishery output, "
        "palay and corn production, registered motor vehicles by fuel per region, and passengers per airport.",
        used_for=["Population, density, growth and urban lenses", "Province lenses: income, poverty, farm output",
                  "Vehicles and electric vehicles per region", "Airport passengers", "Top bar figures"],
    )

    def _meta(self, key: str, force: bool) -> dict:
        path = TABLES[key][0]
        p = self.download(f"{API}/{path}", f"{key}.meta.json", force=force)
        return json.loads(p.read_text(encoding="utf-8"))

    def fetch(self, force=False):
        for key, (path, keep, _) in TABLES.items():
            meta = self._meta(key, force)
            query = []
            for var in meta["variables"]:
                want = keep.get(var["code"]) or keep.get(var.get("text"))
                if want:
                    texts = [t.strip() for t in var["valueTexts"]]
                    codes = [var["values"][texts.index(w)] for w in want]
                    query.append({"code": var["code"], "selection": {"filter": "item", "values": codes}})
                else:
                    query.append({"code": var["code"], "selection": {"filter": "all", "values": ["*"]}})
            body = json.dumps({"query": query, "response": {"format": "px"}}).encode()
            self.download(f"{API}/{path}", f"{key}.px", force=force, data=body,
                          headers={"Content-Type": "application/json"})

    def process(self):
        tables, files, updated = {}, [], {}
        for key, (path, _, title) in TABLES.items():
            meta = json.loads((self.raw_dir / f"{key}.meta.json").read_text(encoding="utf-8"))
            cube = parse_px((self.raw_dir / f"{key}.px").read_bytes())
            tables[key] = {"path": path, "title": title, "psa_title": meta.get("title"), **cube}
            files += [f"{key}.meta.json", f"{key}.px"]
            print(f"    {key}: {len(cube['values'])} cells, " +
                  " x ".join(f"{v['name']} {len(v['values'])}" for v in cube["variables"]))
        return {"vintage": f"PSA OpenSTAT, read {_dt.date.today().isoformat()}: 2024 Census of Population "
                           "(1 July 2024), poverty 2023, provincial GDP 2025, palay and corn 2025, vehicles 2023, "
                           "airports 2024",
                "_files": files, "tables": tables}
