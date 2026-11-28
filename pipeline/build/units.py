"""Join the statistics to the boundary file: every city and municipality gets its PSA census 2024 row (population
2015, 2020, 2024, land area, urban population) and its 2020 census housing row, and every unit gets the key of its
row in the province-level tables (the province, or the highly urbanized city itself).

Matching is by name (ph_admin_units.fold): inside the province first, then among the cities listed at province
level (highly urbanized cities and Metro Manila), then inside the region. Every unmatched unit is listed in the
interim and fails the check.
"""

from __future__ import annotations

import re
from collections import defaultdict

from ..core.store import load_interim, save_interim
from ..sources import ph_admin_units as U
from ..sources._px import cells

REQUIRES = ["ph_geo_admin", "ph_psa", "ph_census_2020", "ph_gfw"]
PRODUCES = ["_units"]

POP_COLS = {"2015 Population": "pop2015", "2020 Population": "pop2020", "2024 Population": "pop2024",
            "Land Area": "land_km2"}
CENSUS_KEYS = ["households", "piped_home", "refill", "households_t", "flush_sewer_septic", "no_toilet", "dwellings",
               "nipa_roof", "concrete_walls"]


def psa_rows(table: dict, geo_var: str | None = None) -> list[dict]:
    """The rows of a PSA cube along its geography variable, in order, with depth, region and parent province, and
    the other variables' cells as {tuple of texts: value}."""
    vars_ = table["variables"]
    gi = next(i for i, v in enumerate(vars_) if (geo_var and v["name"] == geo_var) or
              (not geo_var and v["name"] in ("Geographic Location", "Geolocation", "Province", "Provinces", "Region")))
    from itertools import product

    labels = vars_[gi]["values"]
    rows = [{"label": lab, "depth": U.depth(lab), "values": {}} for lab in labels]
    idx = product(*[range(len(v["values"])) for v in vars_])
    for pos, val in zip(idx, table["values"]):
        other = tuple(vars_[j]["values"][k] for j, k in enumerate(pos) if j != gi)
        rows[pos[gi]]["values"][other] = val
    out, region, stack = [], None, []
    for r in rows:
        label, d = r["label"], r["depth"]
        rc = U.region_code(label) if d <= 2 else None
        while stack and stack[-1][0] >= d:
            stack.pop()
        if rc:
            region, stack = rc, []
        r["region"] = region
        r["parent"] = stack[-1][1] if stack else None
        if not rc and d > 0:
            stack.append((d, label))
        out.append(r)
    return out


ALIASES = {"baliuag": "baliwag", "drjoseprizal": "rizal", "albuquerque": "alburquerque", "jetafe": "getafe",
           "prescarlospgarcia": "presidentcarlospgarcia", "cordoba": "cordova", "pinamungahan": "pinamungajan",
           "kalookan": "caloocan", "ozamis": "ozamiz", "pozzorubio": "pozorrubio", "datuabdullahsanki": "datuabdullahsangki",
           "piovcorpuz": "piovcorpus", "munoz": "sciencemunoz"}  # other spellings -> the boundary file spelling


def names(name: str, city: bool) -> set[str]:
    """Folded keys of a unit name: 'Bacungan (Leon T. Postigo)' -> {'bacungan', 'leontpostigo'}."""
    import re

    keys = {U.fold(name, city)}
    for inner in re.findall(r"\(([^)]*)\)", name):
        if inner.strip().lower() != "capital":
            keys.add(U.fold(inner, city))
    return {ALIASES.get(k, k) for k in keys}


def match_pop(munis: list[dict], provinces: dict, rows: list[dict]) -> tuple[dict, list]:
    """{muni code: psa row} for the census 2024 table (cities and municipalities at the deepest level, highly
    urbanized cities and Metro Manila one level up)."""
    leaves = []
    for i, r in enumerate(rows):
        nxt = rows[i + 1]["depth"] if i + 1 < len(rows) else -1
        if r["region"] and r["depth"] > 2 and nxt <= r["depth"]:
            leaves.append(r)
    by_prov = defaultdict(list)
    for r in leaves:
        by_prov[U.fold(r["parent"] or "", True)].append(r)
    taken, out, missing = set(), {}, []

    def pick(cands, m):
        for city in (True, False):
            for keys in ({U.fold(m["name"], city)}, names(m["name"], city)):
                hit = [r for r in cands if ALIASES.get(U.fold(r["label"], city), U.fold(r["label"], city)) in keys
                       and id(r) not in taken]
                if len(hit) == 1:
                    return hit[0]
        return None

    for m in munis:
        prov = provinces[m["province"]]
        r = pick(by_prov.get(U.fold(prov["name"], True), []), m)
        r = r or pick([x for x in leaves if x["parent"] is None and x["region"] == m["region"]], m)
        r = r or pick([x for x in leaves if x["region"] == m["region"]], m)
        if r is None:
            missing.append(f"{m['code']} {m['name']} ({prov['name']})")
            continue
        taken.add(id(r))
        out[m["code"]] = r
    return out, missing


def build() -> None:
    admin = load_interim("ph_geo_admin")
    psa = load_interim("ph_psa")["tables"]
    census = load_interim("ph_census_2020")["rows"]
    provinces = {p["code"]: p for p in admin["provinces"]}
    munis = admin["munis"]

    pop_rows = psa_rows(psa["pop"])
    # The urban table repeats municipal names across provinces ("Santo Tomas"): key a row by region, parent and label.
    urban_list = psa_rows(psa["urban"])
    urban_rows = {(r["region"], U.fold(r["parent"] or ""), U.fold(r["label"])): r for r in urban_list}
    label_count = defaultdict(int)
    for r in urban_list:
        label_count[r["label"]] += 1
    urban_unique = {U.fold(r["label"]): r for r in urban_list if label_count[r["label"]] == 1}
    match, missing = match_pop(munis, provinces, pop_rows)
    standalone = {code for code, r in match.items() if r["depth"] <= 4}

    out = []
    for m in munis:
        r = match.get(m["code"])
        row = {k: m[k] for k in ("code", "name", "province", "region", "area_km2", "lon", "lat")}
        row["psa_label"] = U.strip_notes(r["label"].lstrip(".")) if r else None
        if not r and m["name"].startswith("Special Geographic Area - "):
            row["psa_label"] = m["name"].split(" - ", 1)[1] + " cluster"  # the census 2020 name of the part
        row["standalone"] = m["code"] in standalone
        if r:
            for (param,), v in r["values"].items():
                p = param.strip("* ")
                key = next((k for c, k in POP_COLS.items() if p == c or (c == "Land Area" and p.startswith(c))), None)
                if key:
                    row[key] = v
            u = (urban_rows.get((r["region"], U.fold(r["parent"] or ""), U.fold(r["label"])))
                 or urban_unique.get(U.fold(r["label"])))
            if u:
                for (param,), v in u["values"].items():
                    if param.startswith("Urban Population"):
                        row["urban2024"] = v
        out.append(row)

    # 2020 census housing rows: inside the region (the 17 regions of 2020), province first.
    by_code = {r["code"]: r for r in out}
    reg_2023 = {m["code"]: provinces[m["province"]]["region_2023"] for m in munis}
    by_region = defaultdict(list)
    for m in munis:
        by_region[reg_2023[m["code"]]].append(m)
    c_missing = []
    sga = {U.fold(m["name"].split(" - ", 1)[1]): m for m in munis
           if m["name"].startswith("Special Geographic Area - ")}
    for c in census:
        reg = U.region_code(c["region"])
        cands = by_region.get(reg, [])
        hit = None
        # The census 2020 names the parts of the Special Geographic Area "CARMEN CLUSTER", "PIKIT CLUSTER II", ...
        cl = re.fullmatch(r"(.+?) CLUSTER( [IV]+)?", c["name"].strip(), re.I)
        if cl:
            hit = sga.get(U.fold((cl.group(1) + (cl.group(2) or "")).replace("cAW", "kaw").replace("CAW", "KAW")))
        for city in (() if hit else (True, False)):
            same = [m for m in cands if U.fold(c["name"], city) == U.fold(m["name"], city)]
            if not same:
                same = [m for m in cands if names(c["name"], city) & names(m["name"], city)]
            if len(same) > 1:
                pf = U.fold(c["province"])
                same = [m for m in same if U.fold(provinces[m["province"]]["name"]) in pf
                        or pf in U.fold(provinces[m["province"]]["name"])] or same
            if len(same) == 1:
                hit = same[0]
                break
        if hit is None:
            c_missing.append(f"{c['region']} / {c['province']} / {c['name']}")
            continue
        dst = by_code[hit["code"]]
        for k in CENSUS_KEYS:
            if c.get(k) is not None:
                dst[k] = c[k]
    no_census = [f"{r['code']} {r['name']}" for r in out if r.get("households") is None]

    # Global Forest Watch rows (GADM names): inside the province, then anywhere if the name is unique.
    gfw = load_interim("ph_gfw")
    by_pf = defaultdict(list)
    for m in munis:
        by_pf[U.fold(provinces[m["province"]]["name"])].append(m)
    g_missing = []
    for g in gfw["rows"]:
        pf = U.fold(g["province"])
        pf = {"compostelavalley": "davaodeoro", "northcotabato": "cotabato"}.get(pf, pf)
        cands = by_pf.get(pf) or (munis if pf.startswith("metropolitanmanila") or pf == "manila" else [])
        if pf.startswith("metropolitanmanila"):
            cands = [m for m in munis if m["province"] == U.METRO_MANILA[0]]
        # GADM keeps the municipalities of Davao Occidental (made in 2013) under Davao del Sur.
        split = by_pf.get("davaooccidental", []) if pf == "davaodelsur" else []
        hit = None
        for pool in (cands, split, munis):
            for city in (True, False):
                same = [m for m in pool if names(g["name"], city) & names(m["name"], city)]
                if len(same) == 1:
                    hit = same[0]
                    break
            if hit:
                break
        if hit is None:
            g_missing.append(f"{g['province']} / {g['name']}")
            continue
        dst = by_code[hit["code"]]
        dst["tree_2000_ha"] = (dst.get("tree_2000_ha") or 0) + (g["extent_2000_ha"] or 0)
        dst["tree_loss_ha"] = (dst.get("tree_loss_ha") or 0) + sum(v or 0 for v in g["loss_ha"].values())

    print(f"    census 2024: {len(match)} of {len(munis)} matched ({len(standalone)} listed at province level); "
          f"census 2020: {len(munis) - len(no_census)} matched; GFW: {len(gfw['rows']) - len(g_missing)} of "
          f"{len(gfw['rows'])} rows matched")
    for line in (missing + c_missing + g_missing)[:14]:
        print(f"      unmatched: {line}")
    save_interim("_units", {"munis": out, "unmatched_2024": missing, "unmatched_2020": c_missing,
                            "no_census_2020": no_census,
                            "unmatched_gfw": g_missing, "gfw_years": gfw["years"]})
