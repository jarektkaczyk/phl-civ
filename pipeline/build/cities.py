"""Towns (cities.json): every city of the Philippines (149, the 2024 census lists them as "City of ..." or "... City"),
every provincial capital, and every other municipality of 100,000 people or more, with its 2024 census population.

A town stands at the urban centre of the GHSL Urban Centre Database R2024A that lies in it (the largest one), else
at the centre of its outline. Each town takes the hex under it; when two towns share a hex the smaller moves to the
nearest free land hex of the same province.

Metro Manila, the capital, is one banner for the National Capital Region: its 16 cities and the municipality of
Pateros (MEMBER_PROVINCE) form one built-up area, so the 16 cities have no banner of their own. The banner carries the
sum of their 2024 census populations (`scope` "city", `units` lists the codes, `unit_people` their 2024 people) and stands at the middle of the
built-up hexes, weighted by WorldPop people. `spill` lists the other built-up hexes ([cell, WorldPop people]): hexes
that hold land of the region, whose WorldCover built-up share is URBAN_MIN_PCT or more, joined to the banner hex. The
browser draws them as city tiles (render/art/city.js metroSpill). The 17 units stay admin units in world.json and
counties.json (lenses, hover, search).
"""

from __future__ import annotations

import math

from ..core.geo import MapProjection, Shape, ShapeIndex
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, write_web
from ..sources import ph_admin_units as U
from .grids import aggregate, cell_map
from .phunits import optional
from .world import URBAN_MIN_PCT

REQUIRES = ["_world", "ph_geo_admin", "ph_ghsl_ucdb", "_units", "states.json"]
PRODUCES = ["cities.json"]
MIN_POP = 100_000
CAPITAL_ID = "metro-manila"
CAPITAL_NAME = "Metro Manila"
CAPITAL_FULL = "Metro Manila, National Capital Region"
MEMBER_PROVINCE = "PH13"  # the map province of Metro Manila: 16 cities and Pateros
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
        if m["province"] == MEMBER_PROVINCE:
            continue  # the cities of Metro Manila are one banner (capital_city)
        u = units[m["code"]]
        name = u.get("psa_label") or U.strip_notes(m["name"].replace("(Capital)", ""))
        is_city = U.fold(name, True).startswith("city")
        is_capital = "(Capital)" in m["name"]
        pop = u.get("pop2024")
        if not (is_city or is_capital or (pop or 0) >= MIN_POP):
            continue
        x, y = centre_of.get(m["code"]) or proj(m["lon"], m["lat"])
        towns.append({"id": m["code"], "name": name, "population": pop, "x": x, "y": y, "province": m["province"],
                      "centre": is_capital, "capital": False, "city": is_city})

    # The capital first: its built-up hexes stay free of other banners. A town of another province that stands on
    # one of those hexes by its own position (Cainta) keeps it.
    notes = []
    own_cells = {grid.cell_at(t["x"], t["y"]) for t in towns}
    capital = capital_city(world, grid, proj, [m for m in munis if m["province"] == MEMBER_PROVINCE], units,
                           hex_people(world, grid, proj), own_cells, abbr, notes)
    taken = set()
    out = []
    if capital:
        taken.update(capital["footprint"])
        out.append(capital)

    # Banner cells: the hex under the town (land of the Philippines), unique where possible.
    towns.sort(key=lambda t: (t["population"] is None, -(t["population"] or 0)))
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
    out.sort(key=lambda c: (c["population"] is None, -(c["population"] or 0)))
    for n in notes:
        print(f"    note: {n}")
    if capital:
        print(f"    {CAPITAL_NAME}: {capital['population']:,} people in {len(capital['units'])} cities and municipalities, "
              f"banner hex {capital['cell']}, {len(capital['spill'])} more built-up hexes")
    write_web("cities.json", out)
    print(f"    {len(out)} banners ({sum(1 for c in out if c.get('population_basis') == 'city')} cities, "
          f"{sum(1 for c in out if c['centre'])} provincial capitals, and {CAPITAL_NAME})")


def hex_people(world: dict, grid: HexGrid, proj: MapProjection) -> list[float]:
    """WorldPop 2025 people on each hex (the 1 km cells whose centre lies in it), 0 where there is no figure."""
    wp = (optional("ph_worldpop") or {}).get("data")
    if not wp:
        return [0.0] * grid.size
    return [v or 0.0 for v in aggregate(wp, cell_map(wp, proj, grid), grid.size, "sum")]


def capital_city(world, grid, proj, members, units, people, other_cells, abbr, notes) -> dict | None:
    """The capital banner: one city for the cities and municipalities of Metro Manila (see the module docstring).

    members: the boundary-file units of Metro Manila ({code, name, province}); units: {code: census row};
    people: WorldPop people per hex; other_cells: hexes that other towns stand on by their own position.
    """
    rows = [units.get(m["code"]) for m in members]
    if not members or not all(r and r.get("pop2024") is not None for r in rows):
        notes.append(f"{CAPITAL_NAME}: a city or municipality has no census figure; each keeps its own banner")
        return None
    owner, water = world["owner"], world["water"]
    codes = world["states"]
    member_codes = {m["code"] for m in members}
    in_region = {k for k, c in enumerate(world["counties"]) if c in member_codes}
    samples = world["county_samples"]
    developed = world["pct"]["developed"]

    def holds_land(i):
        return owner[i] >= 0 and (codes[owner[i]] == MEMBER_PROVINCE or any(k in in_region for k in samples[i] or []))

    def is_built(i):
        return holds_land(i) and not water[i] and (developed[i] or 0) >= URBAN_MIN_PCT and i not in other_cells

    built = [i for i in range(grid.size) if is_built(i)]
    if not built:
        notes.append(f"{CAPITAL_NAME}: no built-up hex; each city keeps its own banner")
        return None
    # The built-up area is the group of joined built-up hexes with the most people; the banner stands at its middle
    # (weighted by people), on the hex nearest to it.
    built_set = set(built)
    groups, left = [], set(built)
    while left:
        start = left.pop()
        group, frontier = {start}, [start]
        while frontier:
            nxt = []
            for i in frontier:
                for j in grid.neighbours(i):
                    if j in left:
                        left.discard(j)
                        group.add(j)
                        nxt.append(j)
            frontier = nxt
        groups.append(group)
    built_up = max(groups, key=lambda g: (sum(people[i] for i in g), len(g)))
    weight = {i: max(people[i], 1.0) for i in built_up}
    total = sum(weight.values())
    x = sum(w * grid.center(*grid.col_row(i))[0] for i, w in weight.items()) / total
    y = sum(w * grid.center(*grid.col_row(i))[1] for i, w in weight.items()) / total
    cell = min(built_up, key=lambda i: math.dist(grid.center(*grid.col_row(i)), (x, y)))
    x, y = grid.center(*grid.col_row(cell))
    lon, lat = proj.inverse(x, y)

    spill = sorted(([i, int(round(people[i]))] for i in built_up if i != cell), key=lambda s: -s[1])
    apart = len(built_set) - len(built_up)
    if apart:
        notes.append(f"{CAPITAL_NAME}: {apart} built-up hex(es) of the region are not joined to the banner hex and stay plain")

    def total_of(field):
        vals = [r.get(field) for r in rows]
        return sum(vals) if all(v is not None for v in vals) else None

    pop, pop20, pop15 = total_of("pop2024"), total_of("pop2020"), total_of("pop2015")
    area, urban = total_of("land_km2"), total_of("urban2024")
    return {
        "id": CAPITAL_ID, "name": CAPITAL_NAME, "full": CAPITAL_FULL, "states": [abbr[MEMBER_PROVINCE]],
        "province": MEMBER_PROVINCE, "kind": "capital", "centre": False, "capital": True, "city_view": False, "metro": False,
        "x": round(x, 1), "y": round(y, 1), "cell": cell, "lon": round(lon, 4), "lat": round(lat, 4),
        "population": int(round(pop)), "population_basis": "city", "scope": "city",
        "units": sorted(member_codes),
        "unit_people": {m["code"]: int(round(units[m["code"]]["pop2024"])) for m in members},
        "pop_series": {"2015": pop15, "2020": pop20, "2024": pop},
        "growth": round(pop / pop20 - 1, 4) if pop20 else None, "growth_years": [2020, 2024],
        "area_km2": round(area, 1) if area else None,
        "density": round(pop / area, 1) if area else None,
        "urban": round(urban / pop, 4) if urban is not None and pop else None,
        "yields": {}, "jobs": {},
        "footprint": [cell] + [s[0] for s in spill], "spill": spill,
    }


def check(web_dir) -> list[tuple[str, str]]:
    """The capital banner against the census (pipeline check): one capital, its population is the PSA total of the
    National Capital Region and the sum of its 17 units, no banner of its own inside it, no spill hex under a banner."""
    import json

    path = web_dir / "cities.json"
    if not path.exists():
        return [("NOTE", "cities.json not built")]
    cities = json.loads(path.read_text())
    caps = [c for c in cities if c.get("capital")]
    out = [("PASS" if len(caps) == 1 else "FAIL", f"{len(caps)} capital banner(s)")]
    if len(caps) != 1 or not caps[0].get("units"):
        return out
    cap = caps[0]
    units = optional("_units")
    if units:
        by = {u["code"]: u for u in units["data"]["munis"]}
        parts = int(sum(by[c]["pop2024"] for c in cap["units"] if c in by and by[c].get("pop2024") is not None))
        out.append(("PASS" if parts == cap["population"] else "FAIL",
                    f"{cap['name']}: {cap['population']:,} people against {parts:,} in its {len(cap['units'])} units"))
    psa = optional("ph_psa")
    if psa:
        from .phunits import ProvinceTable

        official = ProvinceTable(psa["data"]["tables"]["pop"]).get("region:13", "2024 Population")
        out.append(("PASS" if official == cap["population"] else "FAIL",
                    f"{cap['name']}: {cap['population']:,} people against {official:,.0f} for the National Capital Region (PSA, 2024)"))
    inside = [c["id"] for c in cities if c is not cap and c.get("id") in set(cap["units"])]
    out.append(("FAIL" if inside else "PASS", f"{len(inside)} banners of its own inside {cap['name']}"))
    spill = {s[0] for s in cap.get("spill") or []}
    clash = [c["id"] for c in cities if c is not cap and c["cell"] in spill]
    out.append(("FAIL" if clash else "PASS", f"{cap['name']}: {len(spill)} built-up hexes, {len(clash)} under another banner"))
    return out
