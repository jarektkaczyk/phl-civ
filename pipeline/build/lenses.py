"""Lenses for the Philippines: one value per hex for each measure, grouped for the lens dock, and counties.json (the
1,642 cities and municipalities with the measures that exist for them).

Every statistical measure is computed per city or municipality and paints the hexes of that unit (world `county`):
* `municipality` measures come from the unit's own census row (2024 census, 2020 census housing tables, GFW);
* `province` measures from the PSA province tables: the unit's own row when it is a highly urbanized city (or a
  city of Metro Manila), else its province's row;
* `region` measures from the vehicle registrations (17 regions as the LTO reports them).
A gridded measure is computed per hex by its own builder (`_grid_lenses`). Land lenses read the hex's own
WorldCover shares. Domains are the 2nd to 98th percentile of hexes.
"""

from __future__ import annotations

from collections import Counter

from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from ..sources import ph_admin_units as U
from ..sources._px import cells as px_cells
from .phunits import ProvinceTable, optional, unit_key

REQUIRES = ["_world", "ph_geo_admin", "ph_psa", "_units", "_grid_lenses"]
PRODUCES = ["lenses.json", "counties.json"]

GROUPS = [
    {"id": "people", "name": "People"},
    {"id": "prosperity", "name": "Prosperity"},
    {"id": "farm", "name": "Farm and sea", "icon": "i-agriculture"},
    {"id": "life", "name": "Home and water"},
    {"id": "vehicles", "name": "Vehicles", "icon": "l-commute"},
    {"id": "climate", "name": "Climate and hazards", "icon": "g-hazards"},
    {"id": "land", "name": "Land"},
]

R = {  # ramps, dark to light
    "plum": ["#1b1035", "#4b2377", "#9a3b8a", "#e0645e", "#f9b24a", "#fff3a8"],
    "gold": ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"],
    "teal": ["#0b2a2e", "#165a5c", "#2f8f83", "#7cc29a", "#d4ecb0", "#ffffe0"],
    "fire": ["#03051a", "#4c1d4b", "#a11a5b", "#e83f3f", "#f69c73", "#faebdd"],
    "cividis": ["#00224e", "#35456c", "#666970", "#948e77", "#c8b866", "#fee838"],
    "mako": ["#0b0405", "#382a54", "#395d9c", "#3497a9", "#60ceac", "#def5e5"],
    "blue": ["#08203e", "#0f4c81", "#2a7fc1", "#5fa8e0", "#a6d1f2", "#eaf5ff"],
    "violet": ["#1a0a2e", "#3f1d6b", "#6a3fa0", "#9a72c9", "#c9a9e6", "#f3e8ff"],
    "rose": ["#2b0b1e", "#5e1742", "#93275f", "#c84f7c", "#ea8fa8", "#fbd9e1"],
    "olive": ["#1c1a05", "#45410f", "#76701d", "#a8a033", "#d4ce62", "#f8f6c4"],
    "rust": ["#1a0505", "#4a0f0f", "#80201a", "#b8452b", "#e07b54", "#f9c9a8"],
    "dusk": ["#1a1033", "#3d2466", "#6b3d8f", "#a5649c", "#d99a8f", "#f7dca0"],
    "forest": ["#0b1f0f", "#14401c", "#1f6b2b", "#3a9443", "#7fc07a", "#d5efcd"],
    "farm": ["#141d05", "#2f4510", "#557019", "#84a02a", "#b8cf55", "#eef7b8"],
    "built": ["#121218", "#2c2c3c", "#4b4b66", "#727294", "#a3a3c2", "#e2e2f0"],
    "sea": ["#061a2b", "#0b3552", "#13607e", "#2a91a3", "#74c3bf", "#d8f1e6"],
    "rain": ["#1d1405", "#4a3a12", "#4f6b2a", "#2f8f6b", "#3aa6c4", "#cfeefa"],
    "heat": ["#0d1b3a", "#24508a", "#6d9ec0", "#efe0b0", "#e08a4a", "#a3261f"],
    # Diverging around zero: teal below, parchment at zero, amber above.
    "div": ["#0f5257", "#3c8c8a", "#9cc9bf", "#efe4c6", "#e8b86a", "#c9822a", "#8a4f12"],
}
# Icons (web/js/icons.js) of lenses that name none.
ICONS = {"fertility": "l-age", "migration": "l-commute", "migration_2019": "l-commute", "life": "l-uninsured",
         "doctors": "l-uninsured", "grdp_growth": "l-income", "hdi": "l-degrees", "unemployment": "l-poverty",
         "productivity": "i-manufacturing", "fdi": "i-finance", "aquaculture": "i-agriculture",
         "fishery": "i-agriculture", "water": "l-amenities", "nightlights": "l-developed",
         "nightlights_growth": "l-developed", "rain": "l-disasters", "typhoons": "l-disasters",
         "forest_loss": "l-forest", "quakes": "l-disasters", "density": "l-people", "households": "l-people",
         "elderly": "l-age", "young": "l-age", "gdp_pc": "l-income", "gdp_growth": "l-income", "poverty": "l-poverty",
         "poverty_change": "l-poverty"}
GROUP_ICON = {"people": "l-people", "prosperity": "l-income", "farm": "i-agriculture", "life": "l-amenities",
              "vehicles": "l-commute", "climate": "l-disasters", "land": "l-forest"}
DOMAIN_NOTE = "Colours span the 2nd to 98th percentile of hexes; values beyond are drawn at the end colours."
PSA = "ph_psa"
VEHICLE_YEAR = "2023"


def nice(v: float, up: bool) -> float:
    import math

    if v == 0:
        return 0
    mag = 10 ** (math.floor(math.log10(abs(v))) - 1)
    return round((math.ceil if up else math.floor)(v / mag) * mag, 10)


def percentile_domain(values: list, log: bool) -> list[float] | None:
    vals = sorted(v for v in values if v is not None and (v > 0 or not log))
    if not vals:
        return None
    lo, hi = vals[int(0.02 * (len(vals) - 1))], vals[int(0.98 * (len(vals) - 1))]
    lo, hi = nice(lo, False), nice(hi, True)
    return [lo, hi] if hi > lo else [lo, nice(vals[-1], True)]


def unit_lenses(units: list[dict], provinces: dict, T: dict, veh: dict) -> list:
    """(spec, {unit code: value}, digits) for every statistical measure."""
    L = []

    def add(lid, group, level, name, unit, fmt, ramp, higher, per, src=PSA, desc="", scale="linear", short=None,
            icon=None, emoji=None, digits=4, note=None):
        L.append(({"id": lid, "group": group, "name": name, "short_name": short, "unit": unit, "format": fmt,
                   "scale": scale, "ramp": R[ramp], "higher_is": higher, "source": src, "description": desc,
                   "icon": icon, "emoji": emoji, "level": level, "note": note}, per, digits))

    def per_unit(fn):
        out = {}
        for u in units:
            try:
                v = fn(u)
            except (TypeError, ZeroDivisionError):
                v = None
            out[u["code"]] = v
        return out

    def share(num, den):
        return per_unit(lambda u: None if u.get(num) is None or not u.get(den) else u[num] / u[den])

    def prov(table, *other):
        """The unit's province-level row value (its own row for a highly urbanized city)."""
        return per_unit(lambda u: T[table].first(unit_key(u, provinces[u["province"]]["name"]), *other)[1])

    # --- people (2024 census) ---
    add("density", "people", "municipality", "Population density", "people per km\u00b2", "int", "plum", "neutral",
        per_unit(lambda u: u["pop2024"] / u["land_km2"] if u.get("pop2024") is not None and u.get("land_km2") else None),
        desc="Residents per square kilometre of land, 1 July 2024.", scale="log", icon="l-people", emoji="\U0001f465",
        digits=1)
    add("pop_growth", "people", "municipality", "Population growth 2020-2024", "", "pct", "div", "neutral",
        per_unit(lambda u: u["pop2024"] / u["pop2020"] - 1 if u.get("pop2024") is not None and u.get("pop2020") else None),
        desc="Change in the number of residents from 1 May 2020 to 1 July 2024.", short="Growth 2020-2024",
        icon="l-people", emoji="\U0001f4c8")
    add("urban", "people", "municipality", "Urban population", "share of residents", "pct", "built", "neutral",
        share("urban2024", "pop2024"), desc="Share of the residents who live in urban barangays, 2024.",
        icon="l-developed", emoji="\U0001f3d9\ufe0f")
    add("households", "people", "province", "Household size", "people per household", "float", "rose", "neutral",
        prov("households", "Average Household Size"), desc="Average number of people per household, 2024.",
        emoji="\U0001f3e0", digits=2)
    def age_share(groups):
        def fn(u):
            keys = unit_key(u, provinces[u["province"]]["name"])
            k, tot = T["age"].first(keys, "All Ages", "Both Sexes")
            if not tot:
                return None
            return sum(T["age"].get(k, g, "Both Sexes") or 0 for g in groups) / tot
        return per_unit(fn)
    add("young", "people", "province", "Children under 15", "share of residents", "pct", "teal", "neutral",
        age_share(["Under 5", "5 - 9", "10 - 14"]), desc="Share of the household population aged under 15, 2024.",
        emoji="\U0001f9d2")
    add("elderly", "people", "province", "People aged 60 and over", "share of residents", "pct", "mako", "neutral",
        age_share(["60 - 64", "65 - 69", "70 - 74", "75 - 79", "80 - 84", "85 and over"]), short="Aged 60+",
        desc="Share of the household population aged 60 and over, 2024.", emoji="\U0001f9d3")

    # --- prosperity ---
    add("gdp_pc", "prosperity", "province", "GDP per person", "pesos per resident", "php", "gold", "good",
        prov("gdp_pc", "At Current Prices", "2025"), desc="Gross domestic product per resident, 2025.",
        scale="log", emoji="\U0001f4b0", digits=0)
    def growth(u):
        keys = unit_key(u, provinces[u["province"]]["name"])
        k, a = T["gdp"].first(keys, "At Constant 2018 Prices", "2025")
        b = T["gdp"].get(k, "At Constant 2018 Prices", "2024")
        return None if a is None or not b else a / b - 1
    add("gdp_growth", "prosperity", "province", "GDP growth 2025", "", "pct", "div", "good", per_unit(growth),
        desc="Real growth of gross domestic product in 2025 over 2024.", emoji="\U0001f4c8")
    pov = prov("poverty", "Poverty Incidence among Population (%)", "2023")
    add("poverty", "prosperity", "province", "Poverty incidence", "share of residents", "pct", "rust", "bad",
        {k: None if v is None else v / 100 for k, v in pov.items()},
        desc="Share of the population whose income is below the poverty threshold, 2023.", emoji="\U0001f4c9")
    pov18 = prov("poverty", "Poverty Incidence among Population (%)", "2018")
    add("poverty_change", "prosperity", "province", "Poverty change 2018-2023", "percentage points", "float", "div",
        "bad", {k: None if pov[k] is None or pov18[k] is None else pov[k] - pov18[k] for k in pov},
        desc="Change in the poverty incidence among the population from 2018 to 2023, in percentage points.",
        short="Poverty change", emoji="\U0001f4c9", digits=1)

    # --- farm (province tables; the boundary file's provinces, before the Maguindanao split for farm output) ---
    # The farm accounts still have one "Maguindanao" row (the province split in 2022): both new provinces use it,
    # per resident of the two together.
    def agri_key(u):
        k = U.fold(provinces[u["province"]]["name"], True)
        if k not in T["agri"].rows and k.startswith("maguindanaodel"):
            return "maguindanao"
        return k

    def agri(sub):
        return per_unit(lambda u: T["agri"].get(agri_key(u), "Current Prices", sub, "2025"))
    agri_tot, agri_fish = agri("Agriculture and Fisheries"), agri("Fisheries")
    key_pop = {}
    for u in units:
        key_pop[agri_key(u)] = key_pop.get(agri_key(u), 0) + (u.get("pop2024") or 0)
    add("farm_output", "farm", "province", "Farm and fishery output per person", "pesos per resident", "php", "farm",
        "neutral", {u["code"]: None if agri_tot[u["code"]] is None or not key_pop[agri_key(u)] else
                    agri_tot[u["code"]] * 1e6 / key_pop[agri_key(u)] for u in units},
        desc="Value of crops, livestock, poultry and fisheries produced per resident of the province, 2025.", short="Farm output per person", emoji="\U0001f33e", digits=0)
    add("fish_share", "farm", "province", "Fisheries share of farm output", "share of the value", "pct", "sea",
        "neutral", {k: None if agri_tot[k] in (None, 0) or agri_fish[k] is None else agri_fish[k] / agri_tot[k]
                    for k in agri_tot}, desc="Fisheries as a share of the value of farm and fishery output, 2025.",
        short="Fisheries share", emoji="\U0001f41f")
    prov_area = {}
    for u in units:
        prov_area[u["province"]] = prov_area.get(u["province"], 0) + (u.get("land_km2") or 0)
    for crop, lid, name, emoji in (("Palay", "palay", "Palay per km\u00b2", "\U0001f33e"),
                                   ("Corn", "corn", "Corn per km\u00b2", "\U0001f33d")):
        vals = per_unit(lambda u, c=crop: T["palay"].get(U.fold(provinces[u["province"]]["name"], True), c, "2025",
                                                          "Annual"))
        add(lid, "farm", "province", name, "tonnes per km\u00b2", "float", "farm", "neutral",
            {u["code"]: None if vals[u["code"]] is None or not prov_area[u["province"]] else
             vals[u["code"]] / prov_area[u["province"]] for u in units},
            desc=f"{crop} harvested in 2025 per square kilometre of the province's land.", emoji=emoji, digits=1)

    # --- home and water (2020 census) ---
    add("piped_water", "life", "municipality", "Piped water at home", "share of households", "pct", "blue", "good",
        share("piped_home", "households"), src="ph_census_2020", desc="Households whose main drinking water is their own faucet on a "
        "community water system, 2020.", emoji="\U0001f6b0")
    add("refill", "life", "municipality", "Drinking water from refilling stations", "share of households", "pct",
        "teal", "neutral", share("refill", "households"), short="Refilling stations",
        src="ph_census_2020", desc="Households whose main drinking water comes from a water refilling station or bottled water, 2020.",
        emoji="\U0001f4a7")
    add("flush_toilet", "life", "municipality", "Flush toilet to sewer or septic tank", "share of households", "pct",
        "violet", "good", share("flush_sewer_septic", "households_t"), short="Flush toilets",
        src="ph_census_2020", desc="Households with a flush toilet connected to a sewer or a septic tank, 2020.", emoji="\U0001f6bd")
    add("no_toilet", "life", "municipality", "No toilet", "share of households", "pct", "rust", "bad",
        share("no_toilet", "households_t"), src="ph_census_2020", desc="Households with no toilet facility, 2020.", emoji="\U0001f6ab")
    add("concrete", "life", "municipality", "Concrete walls", "share of homes", "pct", "built", "neutral",
        share("concrete_walls", "dwellings"), src="ph_census_2020", desc="Occupied homes whose outer walls are concrete, brick or stone, "
        "2020.", emoji="\U0001f9f1")
    add("nipa", "life", "municipality", "Nipa, cogon or anahaw roofs", "share of homes", "pct", "olive", "neutral",
        share("nipa_roof", "dwellings"), short="Nipa roofs",
        src="ph_census_2020", desc="Occupied homes roofed with cogon, nipa or anahaw leaves, 2020.", emoji="\U0001f6d6")

    # --- vehicles (17 regions, LTO registrations as PSA Table 13.5 gives them) ---
    if veh:
        reg_pop = {}
        for u in units:
            r = provinces[u["province"]]["region_2023"]
            reg_pop[r] = reg_pop.get(r, 0) + (u.get("pop2024") or 0)

        def by_region(fn):
            vals = {r: fn(r) for r in reg_pop}
            return {u["code"]: vals.get(provinces[u["province"]]["region_2023"]) for u in units}

        def v(r, mv, fuel):
            return veh.get((r, mv, fuel))
        yr = veh["year"]
        add("vehicles", "vehicles", "region", "Registered vehicles", "per 1,000 residents", "int", "violet", "neutral",
            by_region(lambda r: None if v(r, "Grand Total", "Grand Total") is None else
                      v(r, "Grand Total", "Grand Total") * 1000 / reg_pop[r]),
            desc=f"Motor vehicles registered in the region per 1,000 residents, {yr}.", emoji="\U0001f697",
            digits=1)
        add("motorcycles", "vehicles", "region", "Motorcycles and tricycles", "share of registered vehicles", "pct",
            "rose", "neutral", by_region(lambda r: None if not v(r, "Grand Total", "Grand Total") or
                                         v(r, "MC", "Gas") is None else
                                         sum(v(r, "MC", f) or 0 for f in ("Gas", "Diesel", "Electric", "Hybrid", "Others"))
                                         / v(r, "Grand Total", "Grand Total")),
            desc=f"Motorcycles and tricycles as a share of the motor vehicles registered in {yr}.", short="Motorcycles",
            emoji="\U0001f6f5")
        add("ev", "vehicles", "region", "Electric and hybrid vehicles", "per 100,000 residents", "float", "teal", "good",
            by_region(lambda r: None if v(r, "Grand Total", "Grand Total") is None else
                      ((v(r, "Total", "Electric") or 0) + (v(r, "Total", "Hybrid") or 0)) * 1e5 / reg_pop[r]),
            desc=f"Electric and hybrid motor vehicles registered per 100,000 residents, {yr}.",
            short="EVs and hybrids", emoji="\U0001f50c", digits=1)
        add("ev_share", "vehicles", "region", "Electric and hybrid share", "per 10,000 registered vehicles", "float",
            "teal", "good", by_region(lambda r: None if not v(r, "Grand Total", "Grand Total") else
                                      ((v(r, "Total", "Electric") or 0) + (v(r, "Total", "Hybrid") or 0)) * 1e4
                                      / v(r, "Grand Total", "Grand Total")),
            desc=f"Electric and hybrid vehicles per 10,000 motor vehicles registered in {yr}.", short="EV share",
            emoji="\u26a1", digits=1)

    # --- tree cover loss (GFW, per city and municipality) ---
    add("forest_loss", "climate", "municipality", "Tree cover loss 2001-2025", "share of the tree cover of 2000",
        "pct", "rust", "bad", per_unit(lambda u: None if not u.get("tree_2000_ha") else
                                       min(1.0, u["tree_loss_ha"] / u["tree_2000_ha"])),
        src="ph_gfw", desc="Tree cover lost from 2001 to 2025 as a share of the tree cover of 2000.",
        short="Tree cover loss", icon="l-forest", emoji="\U0001fa93")
    return L


def vehicle_cells(table: dict, year: str) -> dict:
    """{(region code, vehicle type, fuel): count} of one year of PSA Table 13.5, plus {"year": year}."""
    out = {"year": year}
    for (reg, yr, mv, fuel), val in px_cells(table):
        code = U.VEHICLE_REGION.get(reg)
        if code and yr == year:
            out[(code, mv, fuel)] = val
    return out


def build() -> None:
    world = load_interim("_world")
    admin = load_interim("ph_geo_admin")
    grid = HexGrid(**world["grid"])
    owner, county = world["owner"], world["county"]
    tables = load_interim("ph_psa")["tables"]
    T = {k: ProvinceTable(tables[k]) for k in ("households", "age", "gdp", "gdp_pc", "poverty", "agri", "palay")}
    T["agri"] = ProvinceTable(tables["agri"], "Province")
    units = load_interim("_units")["munis"]
    provinces = {p["code"]: p for p in admin["provinces"]}
    # The 2024 rows of Table 13.5 put the National Capital Region's registrations under the Central Office and
    # shift the next rows; 2023 is the newest year whose rows are consistent.
    veh = vehicle_cells(tables["vehicles"], VEHICLE_YEAR)
    unit_of = {u["code"]: u for u in units}
    county_codes = world["counties"]

    lenses = []
    per_unit_values = {}
    for spec, per, digits in unit_lenses(units, provinces, T, veh):
        per = {k: (None if v is None else round(v, digits)) for k, v in per.items()}
        if not any(v is not None for v in per.values()):
            print(f"    lens {spec['id']}: no data")
            continue
        per_unit_values[spec["id"]] = per
        vals = [per.get(county_codes[k]) if o >= 0 and k >= 0 else None for o, k in zip(owner, county)]
        lenses.append({**{k: v for k, v in spec.items() if v is not None}, "values": vals})

    grid_lenses = (optional("_grid_lenses") or {}).get("data") or {}
    for lens in grid_lenses.get("lenses", []):
        lenses.append(lens)

    pct = world.get("pct")
    cover = world.get("cover")
    for lid, keys, name, icon, emoji, ramp, desc in [
        ("forest", ["forest"], "Tree cover", "l-forest", "\U0001f332", "forest",
         "Share of the land with tree cover, 2021."),
        ("farmland", ["crop"], "Farmland", "l-farmland", "\U0001f69c", "farm",
         "Share of the land in cropland and rice paddies, 2021."),
        ("developed", ["developed"], "Built-up", "l-developed", "\U0001f3d9\ufe0f", "built",
         "Share of the land that is built up, 2021."),
    ]:
        vals = [round(sum(pct[k][i] for k in keys) / 100, 2) if owner[i] >= 0 and cover[i] else None
                for i in range(grid.size)]
        lenses.append({"id": lid, "group": "land", "name": name, "icon": icon, "emoji": emoji, "unit": "share of land",
                       "format": "pct", "scale": "linear", "ramp": R[ramp], "higher_is": "neutral",
                       "source": "ph_geo_worldcover", "description": desc, "level": "hex", "values": vals})

    for lens in lenses:
        lens.setdefault("icon", ICONS.get(lens["id"]) or GROUP_ICON.get(lens["group"], "l-people"))
        lens.setdefault("emoji", "")
        if lens.get("unit") is None:
            lens["unit"] = ""
        if "domain" not in lens:
            if lens["format"] == "category":
                lens["domain"] = [0, len(lens["categories"]) - 1]
            else:
                lens["domain"] = percentile_domain(lens["values"], lens["scale"] == "log")
                lens["scale_note"] = DOMAIN_NOTE
        if (lens["ramp"] == R["div"] or lens.get("diverging")) and lens["domain"]:
            m = max(abs(lens["domain"][0]), abs(lens["domain"][1]))
            if lens["format"] == "pct":
                m = min(m, 1.0)  # a change can not fall below -100%: keep the scale at +-100%, larger rises at the end colour
            lens["domain"] = [-m, m]
    groups = [g for g in GROUPS if any(l["group"] == g["id"] for l in lenses)]
    # Values are stored for the land hexes of the Philippines only (`cells`, in order); the browser spreads them back
    # over the whole grid (null elsewhere). Every lens is null off Philippine land.
    land = [i for i, o in enumerate(owner) if o >= 0]
    for lens in lenses:
        stray = sum(1 for i, o in enumerate(owner) if o < 0 and lens["values"][i] is not None)
        if stray:
            raise ValueError(f"lens {lens['id']}: {stray} values off Philippine land")
        lens["values"] = [lens["values"][i] for i in land]
    write_web("lenses.json", {"vintage": (optional(PSA) or {}).get("vintage") or "", "groups": groups,
                              "cells": land, "lenses": lenses})
    print(f"    {len(lenses)} lenses: " + ", ".join(l["id"] for l in lenses))

    # counties.json: the 1,642 cities and municipalities with their own figures and the lens values they carry.
    stat_lenses = [l for l in lenses if l["id"] in per_unit_values]
    fields = [
        {"key": "population", "label": "Population 2024", "format": "int", "unit": "people", "higher_is": "neutral",
         "source": PSA, "description": "Residents on 1 July 2024 (2024 Census of Population).", "level": "municipality",
         "group": "people"},
        {"key": "population_2020", "label": "Population 2020", "format": "int", "unit": "people",
         "higher_is": "neutral", "source": PSA, "description": "Residents on 1 May 2020 (2020 census).",
         "level": "municipality", "group": "people"},
    ] + [{"key": l["id"], "label": l["name"], "format": l["format"], "unit": l.get("unit") or "",
          "higher_is": l["higher_is"], "source": l["source"], "description": l["description"], "level": l["level"],
          "group": l["group"]} for l in stat_lenses]
    abbr = {p["code"]: p["abbr"] for p in admin["provinces"]}
    cells = Counter(k for k in county if k >= 0)
    rows = []
    for k, code in enumerate(county_codes):
        u = unit_of[code]
        name = u.get("psa_label") or u["name"]
        rows.append([code, name, "city" if U.fold(name, True).startswith("city") else "municipality", u["province"],
                     abbr[u["province"]], u.get("land_km2") or u.get("area_km2"), u.get("pop2024"), u.get("pop2020")]
                    + [per_unit_values[l["id"]].get(code) for l in stat_lenses] + [cells.get(k, 0)])
    write_web("counties.json", {"vintage": (optional(PSA) or {}).get("vintage") or "", "fields": fields,
                                "columns": ["geoid", "name", "type", "province", "state", "area_km2", "population",
                                            "population_2020"] + [l["id"] for l in stat_lenses] + ["cells"],
                                "rows": rows})
