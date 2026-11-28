"""The 85 map provinces (the `states` slot of the contracts) and the national figures (nation.json).

Each province: code, name, kind, region, a label anchor, land-cover shares and the economic shape. Population,
area and urban population are the sums of its cities and municipalities in the 2024 census (PSA), so the provinces
add up to the country. Gold is gross domestic product (PSA Provincial Product Accounts, 2025, current prices): the
province's row plus the rows of the highly urbanized cities inside it. Food is palay (rice) production in 2025.
"""

from __future__ import annotations

from collections import defaultdict

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from ..sources import ph_admin_units as U
from .phunits import ProvinceTable, label_anchor, land_shares, optional, unit_key

REQUIRES = ["_world", "ph_geo_admin", "ph_psa", "_units"]
PRODUCES = ["states.json", "nation.json"]
YEAR = "2025"
POP_YEAR = 2024
# 2024 Census of Population, Proclamation No. 973 (2025): 112,729,484 people, of whom 1,708 at Philippine embassies,
# consulates and missions abroad. The OpenSTAT table gives the provinces only (112,727,776).
POP_OFFICIAL_2024 = 112_729_484
POP_ABROAD_2024 = 1_708

YIELDS = [
    {"key": "gold", "icon": "y-gold", "emoji": "\U0001f4b0", "label": "Gold", "color": "#e8c34a", "unit": "php", "banner": False,
     "description": "Gross domestic product: the value of everything produced in the year, 2025."},
    {"key": "food", "icon": "y-food", "emoji": "\U0001f33e", "label": "Palay", "color": "#7fbf3f", "unit": "t", "banner": False,
     "description": "Palay (unmilled rice) harvested in the year, tonnes (2025)."},
]


def province_rows(state_name: str, units: list[dict]) -> list[str]:
    """Keys of the PSA province-level rows that make up a map province: its own row and the rows of the cities
    listed apart (highly urbanized cities, the cities of Metro Manila)."""
    keys = [U.fold(state_name, True)]
    keys += [unit_key(u, state_name)[0] for u in units if u.get("standalone")]
    return list(dict.fromkeys(keys))


def shape(units: list[dict], keys: list[str], T: dict) -> dict:
    """The economic shape of a province (or of the country, given all units and the national key)."""
    def total(field):
        vals = [u.get(field) for u in units]
        return round(sum(v for v in vals if v is not None)) if any(v is not None for v in vals) else None

    pop = total("pop2024")
    pop20, pop15 = total("pop2020"), total("pop2015")
    area = sum(u.get("land_km2") or 0 for u in units) or None
    urban = total("urban2024")
    gdp_rows = [(T["gdp"].get(k, "At Current Prices", YEAR), T["gdp_pc"].get(k, "At Current Prices", YEAR)) for k in keys]
    gdp_rows = [(g, pc) for g, pc in gdp_rows if g is not None]
    gdp = round(sum(g for g, _ in gdp_rows) * 1000) if gdp_rows else None
    implied = sum(g * 1000 / pc for g, pc in gdp_rows if pc)
    gdp_pc = round(gdp / implied) if gdp and implied else None
    real = [(T["gdp"].get(k, "At Constant 2018 Prices", YEAR), T["gdp"].get(k, "At Constant 2018 Prices", "2024"))
            for k in keys]
    real = [(a, b) for a, b in real if a is not None and b]
    growth_real = round(sum(a for a, _ in real) / sum(b for _, b in real) - 1, 4) if real else None
    pov = [(T["poverty"].get(k, "Poverty Incidence among Population (%)", "2023"), w) for k, w in keys_weights(keys, units)]
    pov = [(v, w) for v, w in pov if v is not None and w]
    poverty = round(sum(v * w for v, w in pov) / sum(w for _, w in pov) / 100, 4) if pov else None
    palay = [T["palay"].get(k, "Palay", YEAR, "Annual") for k in keys]
    palay = round(sum(v for v in palay if v is not None)) if any(v is not None for v in palay) else None
    return {
        "population": pop,
        "pop_series": {"2015": pop15, "2020": pop20, "2024": pop},
        "growth": round(pop / pop20 - 1, 4) if pop and pop20 else None,
        "growth_years": [2020, 2024],
        "area_km2": round(area, 1) if area else None,
        "density": round(pop / area, 1) if pop and area else None,
        "urban": round(urban / pop, 4) if urban is not None and pop else None,
        "gdp": gdp, "gdp_year": 2025, "gdp_estimated": False,
        "gdp_per_capita": gdp_pc,
        "grdp_growth": growth_real,
        "yields": {"gold": gdp, "food": palay},
        "jobs": {},
        "poverty": poverty,
    }


def keys_weights(keys: list[str], units: list[dict]) -> list[tuple[str, float]]:
    """(row key, 2024 population of the units it covers) for population-weighted means over a province's rows."""
    own = {unit_key(u, "")[0]: u.get("pop2024") or 0 for u in units if u.get("standalone")}
    rest = sum(u.get("pop2024") or 0 for u in units if not u.get("standalone"))
    return [(k, own.get(k, rest)) for k in keys]


def add_ranks(states: list[dict]) -> None:
    for key in ("population", "gdp", "gdp_per_capita", "growth", "food"):
        val = (lambda s, k=key: s["yields"].get("food") if k == "food" else s.get(k))
        ranked = sorted((s for s in states if val(s) is not None), key=lambda s: -val(s))
        for r, s in enumerate(ranked, 1):
            s.setdefault("ranks", {})["gold" if key == "gdp" else key] = r


def build() -> None:
    world = load_interim("_world")
    admin = load_interim("ph_geo_admin")
    psa_pay = optional("ph_psa")
    tables = load_interim("ph_psa")["tables"]
    T = {k: ProvinceTable(tables[k]) for k in ("gdp", "gdp_pc", "poverty", "palay", "pop")}
    units = load_interim("_units")["munis"]
    grid = HexGrid(**world["grid"])
    owner = world["owner"]
    by_code = {p["code"]: p for p in admin["provinces"]}
    units_of = defaultdict(list)
    for u in units:
        units_of[u["province"]].append(u)
    states = []
    for i, code in enumerate(world["states"]):
        p = by_code[code]
        us = units_of[code]
        # Units without a census row (the eight parts of the Special Geographic Area): the province row stands in.
        if any(u.get("pop2024") is None for u in us):
            row = T["pop"].rows.get(U.fold(p["name"], True)) or {}
            stand = {"pop2015": row.get(("2015 Population",)), "pop2020": row.get(("2020 Population",)),
                     "pop2024": row.get(("2024 Population",)),
                     "land_km2": next((v for (k,), v in row.items() if k.strip("* ").startswith("Land Area")), None)}
            us = [u for u in us if u.get("pop2024") is not None] + [stand]
        cells = sum(1 for o in owner if o == i)
        st = {"fips": code, "abbr": p["abbr"], "name": p["name"], "type": p["type"], "region": p["region"],
              "region_name": U.REGION_NAME[p["region"]], "cells": cells, "land": land_shares(world, i),
              "label": label_anchor(grid, owner, i, p["name"]), "energy": None}
        st.update(shape(us, province_rows(p["name"], units_of[code]), T))
        states.append(st)
    add_ranks(states)
    write_web("states.json", states)

    # The country: the sum of the provinces, so the parts add up to the whole.
    def ssum(key, sub=None):
        vals = [(st[key] if sub is None else st[key].get(sub)) for st in states]
        return sum(v for v in vals if v is not None)

    nat_pop = ssum("population")
    nat = {
        # The official national count (Proclamation No. 973, 2025) adds the people at Philippine embassies,
        # consulates and missions abroad, who belong to no province, to the sum of the provinces.
        "population": nat_pop + POP_ABROAD_2024,
        "population_areas": nat_pop,
        "population_abroad": POP_ABROAD_2024,
        "pop_series": {y: sum(st["pop_series"][y] or 0 for st in states) for y in ("2015", "2020", "2024")},
        "area_km2": round(ssum("area_km2"), 1),
        "gdp": ssum("gdp"), "gdp_year": 2025, "gdp_estimated": False,
        "yields": {"gold": ssum("yields", "gold"), "food": ssum("yields", "food")},
        "jobs": {},
    }
    if nat["population"] != POP_OFFICIAL_2024:
        print(f"    ! provinces {nat_pop:,} + abroad {POP_ABROAD_2024:,} differ from the official {POP_OFFICIAL_2024:,}")
    nat["growth"] = round(nat_pop / nat["pop_series"]["2020"] - 1, 4)
    nat["growth_years"] = [2020, 2024]
    nat["density"] = round(nat_pop / nat["area_km2"], 1)
    nat["urban"] = round(sum(st["urban"] * st["population"] for st in states if st["urban"] is not None) / nat_pop, 4)
    implied = sum(st["gdp"] / st["gdp_per_capita"] for st in states if st["gdp"] and st["gdp_per_capita"])
    nat["gdp_per_capita"] = round(nat["gdp"] / implied) if implied else None
    real = [(st["gdp"], st["grdp_growth"]) for st in states if st["gdp"] and st["grdp_growth"] is not None]
    nat["grdp_growth"] = round(sum(g * r for g, r in real) / sum(g for g, _ in real), 4) if real else None
    pov = [(st["poverty"], st["population"]) for st in states if st["poverty"] is not None]
    nat["poverty"] = round(sum(v * w for v, w in pov) / sum(w for _, w in pov), 4) if pov else None
    write_web("nation.json", {
        "vintage": (psa_pay or {}).get("vintage") or "",
        "year": 2025,
        "population_date": "2024-07-01",
        # The national GDP is the sum of the provinces and highly urbanized cities (current prices).
        "gdp_vintage": "PSA Provincial Product Accounts 2025",
        "years": {"population": POP_YEAR, "gdp": 2025, "poverty": 2023, "rice": 2025},
        "nation": nat,
        "yields": YIELDS,
        "industries": {},
    })
    print(f"    {len(states)} provinces; the Philippines {nat['population']:,} people (2024), GDP "
          f"{(nat['gdp'] or 0) / 1e12:.2f} trillion PHP (2025)")
