"""Towns (cities.json): every city of the Philippines (149, the 2024 census lists them as "City of ..." or "... City"),
every provincial capital, and every other municipality of 100,000 people or more, with its 2024 census population.

A town stands at the urban centre of the GHSL Urban Centre Database R2024A that lies in it (the largest one), else
at the centre of its outline. Each town takes the hex under it; when two towns share a hex the smaller moves to the
nearest free land hex of the same province.
"""

from __future__ import annotations

import json
import math

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.paths import WEB_DATA
from ..core.store import load_interim, write_web
from ..sources import ph_admin_units as U

REQUIRES = ["_world", "ph_geo_admin", "ph_ghsl_ucdb", "_units", "states.json"]
PRODUCES = ["cities.json"]
MIN_POP = 100_000
CAPITAL = "PH1303901"  # City of Manila
RULE = ("Every city, every provincial capital and every other municipality of 100,000 people or more (2024 census), "
        "placed at its urban centre (GHSL Urban Centre Database R2024A) where it has one.")


def projection(world: dict) -> MapProjection:
    """lon/lat -> map km of the world grid (the Albers parameters are core.geo's defaults)."""
    p = world["projection"]
    return MapProjection(p["min_x"], p["max_y"], p.get("margin", 0))


def build() -> None:
    world = load_interim("_world")
    admin = load_interim("ph_geo_admin")
    ucdb = load_interim("ph_ghsl_ucdb")["centres"]
    units = {u["code"]: u for u in load_interim("_units")["munis"]}
    grid = HexGrid(**world["grid"])
    proj = projection(world)
    owner = world["owner"]
    codes = world["states"]
    abbr = {p["code"]: p["abbr"] for p in admin["provinces"]}
    name_of = {p["code"]: p["name"] for p in admin["provinces"]}
    munis = admin["munis"]
    shapes = [Shape([[proj(lon, lat) for lon, lat in r] for r in m["rings"]]) for m in munis]
    idx = ShapeIndex(shapes, cell_km=10)
    centre_of = {}
    for c in sorted(ucdb, key=lambda c: -(c["population"] or 0)):
        x, y = proj(c["lon"], c["lat"])
        k = idx.locate(x, y)
        if k >= 0:
            centre_of.setdefault(munis[k]["code"], (x, y))

    towns = []
    for m in munis:
        u = units[m["code"]]
        name = u.get("psa_label") or U.strip_notes(m["name"].replace("(Capital)", ""))
        is_city = U.fold(name, True).startswith("city")
        is_capital = "(Capital)" in m["name"]
        pop = u.get("pop2024")
        if not (is_city or is_capital or (pop or 0) >= MIN_POP):
            continue
        x, y = centre_of.get(m["code"]) or proj(m["lon"], m["lat"])
        towns.append({"id": m["code"], "name": name, "population": pop, "x": x, "y": y, "province": m["province"],
                      "centre": is_capital, "capital": m["code"] == CAPITAL, "city": is_city})

    # Banner cells: the hex under the town (land of the Philippines), unique where possible.
    taken = set()
    towns.sort(key=lambda t: (t["population"] is None, -(t["population"] or 0)))
    out = []
    for t in towns:
        cell = grid.cell_at(t["x"], t["y"])
        if cell < 0 or owner[cell] < 0 or cell in taken:
            ring = sorted((i for i in range(max(0, cell - 3 * grid.cols - 3), min(grid.size, cell + 3 * grid.cols + 4))
                           if owner[i] >= 0 and i not in taken),
                          key=lambda i: math.dist(grid.center(*grid.col_row(i)), (t["x"], t["y"])))
            if not ring:
                print(f"    ! {t['name']}: no land hex near it; left out")
                continue
            cell = ring[0]
        taken.add(cell)
        st = codes[owner[cell]]
        out.append({
            "id": t["id"], "name": t["name"],
            "full": f"{t['name']}, {name_of[t['province']]}",
            "states": [abbr[t["province"]]], "province": t["province"], "kind": "town",
            "centre": t["centre"], "capital": t["capital"], "city_view": False, "metro": False,
            "x": round(t["x"], 1), "y": round(t["y"], 1), "cell": cell,
            "population": t["population"], "population_basis": "city" if t["city"] else "municipality",
            "yields": {}, "jobs": {},
        })
        if st != t["province"]:
            out[-1]["hex_province"] = st
    write_web("cities.json", out)
    print(f"    {len(out)} towns ({sum(1 for c in out if c['population_basis'] == 'city')} cities, "
          f"{sum(1 for c in out if c['centre'])} provincial capitals)")
