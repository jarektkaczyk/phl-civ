"""2020 Census of Population and Housing, city and municipality tables published on HDX by OCHA Philippines from
the Philippine Statistics Authority: households by main source of drinking water, by kind of toilet facility, and
occupied housing units by the materials of the outer walls and the roof.

Each row keeps the region, province and municipality names as the tables write them; the builders match them to the
boundary file by name (pipeline/sources/ph_admin_units.py).
"""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from ._xlsx import read_xlsx

HDX = "https://data.humdata.org/dataset"
FILES = {
    "water": (f"{HDX}/6a285862-d8de-4def-9563-0d8ac94f4e3c/resource/e6ce2adb-9d2f-4733-b396-f2b967d77dd8/download/"
              "hh-drinking-water-source-admin3-census2020.xlsx", "hh-drinking-water-source-admin3-census2020.xlsx"),
    "toilet": (f"{HDX}/d1cef374-f47f-429d-836f-cf84ce4e48ba/resource/de5cdc44-7154-4666-922b-2e87dc93dcd3/download/"
               "hh-toilet-facility-admin3-census2020.xlsx", "hh-toilet-facility-admin3-census2020.xlsx"),
    "housing": (f"{HDX}/d2098d7b-23f5-4da2-a17d-3c56674fbd49/resource/08b6441c-d3cc-4d36-8c04-fdc37fa274e2/download/"
                "housing_roof_wall_census2020.xlsx", "housing_roof_wall_census2020.xlsx"),
}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _header(row) -> list[str]:
    return [" ".join(str(x or "").split()) for x in row]


class PhCensus2020(Source):
    info = SourceInfo(
        id="ph_census_2020",
        title="2020 Census of Population and Housing: water, toilets and housing materials by city and municipality",
        publisher="Philippine Statistics Authority (PSA); published on HDX by OCHA Philippines",
        homepage="https://data.humdata.org/organization/ocha-philippines",
        license="CC BY 4.0 (HDX)",
        description="Households by main source of drinking water and by kind of toilet facility, and occupied "
        "housing units by the materials of the outer walls and the roof, for every city and municipality, from the "
        "2020 Census of Population and Housing (1 May 2020).",
        used_for=["Piped water, refilling stations, toilets, concrete walls and nipa roofs per city and municipality"],
    )

    def fetch(self, force=False):
        for url, name in FILES.values():
            self.download(url, name, force=force, expect_binary=True)

    def process(self):
        rows: dict[tuple, dict] = {}

        def row_of(r, h):
            key = (str(r[0]).strip(), str(r[1]).strip(), str(r[2]).strip())
            return rows.setdefault(key, {"region": key[0], "province": key[1], "name": key[2],
                                         "code": str(r[3]).strip()})

        w = read_xlsx(self.raw_dir / FILES["water"][1], 0)
        h = _header(w[0])
        tot = next(i for i, x in enumerate(h) if x.startswith("Total Number"))
        col = {x: i for i, x in enumerate(h)}
        for r in w[1:]:
            if not r or not r[2]:
                continue
            t = _num(r[tot])
            o = row_of(r, h)
            o["households"] = t
            o["piped_home"] = _num(r[col["Own Use Faucet, Community Water System"]])
            o["refill"] = sum(_num(r[col[k]]) or 0 for k in ("Water Refilling Station", "Bottled Water"))
        t_rows = read_xlsx(self.raw_dir / FILES["toilet"][1], 0)
        h = _header(t_rows[0])
        col = {x: i for i, x in enumerate(h)}
        for r in t_rows[1:]:
            if not r or not r[2]:
                continue
            o = row_of(r, h)
            o["households_t"] = _num(r[col["Total Number of Households"]])
            o["flush_sewer_septic"] = sum(_num(r[col[k]]) or 0 for k in ("Flush to piped sewer system",
                                                                        "Flush to septic tank"))
            o["no_toilet"] = _num(r[col["No facility/bush/field"]])
        hs = read_xlsx(self.raw_dir / FILES["housing"][1], "Mun")
        h = _header(hs[0])
        col = {x: i for i, x in enumerate(h)}
        mat, total = col["Construction Materials of the Outer Walls"], col["Total Occupied Housing Units"]
        nipa = next(i for i, x in enumerate(h) if x.startswith("Cogon/"))
        for r in hs[1:]:
            if not r or not r[2]:
                continue
            o = row_of(r, h)
            kind = str(r[mat]).strip()
            if kind == "Total":
                o["dwellings"] = _num(r[total])
                o["nipa_roof"] = _num(r[nipa])
            elif kind == "Concrete/brick/stone":
                o["concrete_walls"] = _num(r[total])
        out = list(rows.values())
        print(f"    {len(out)} cities and municipalities")
        return {"vintage": "2020 Census of Population and Housing (reference date 1 May 2020)",
                "_files": [name for _, name in FILES.values()], "rows": out}
