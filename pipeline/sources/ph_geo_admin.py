"""Boundaries of the 1,642 cities and municipalities of the Philippines (HDX COD-AB v03, level 3).

The common operational dataset of OCHA Philippines (from NAMRIA and the Philippine Statistics Authority, valid
2025-02-13, CC BY-IGO) has the two Maguindanao provinces of 2022 and the Special Geographic Area of BARMM, but keeps
the Negros Island Region (2024) in Regions VI and VII; ph_admin_units.region_of() moves it. The four districts of
Metro Manila become one map province.

The outlines are thinned to a vertex every ~300 m: the land mask is the OpenStreetMap coast, so the outlines only say
whose land a hex is. The island parts of Kalayaan (Palawan) are kept whole as island marks.
"""

from __future__ import annotations

import zipfile

from ..core.geo import read_dbf, read_shp
from ..core.source import Source, SourceInfo
from . import ph_admin_units as U

COD_URL = ("https://data.humdata.org/dataset/caf116df-f984-4deb-85ca-41b349d3f313/resource/"
           "4e4067d6-3fc8-4d2c-91ea-330c3d4f8e8e/download/phl_admin_boundaries.shp.zip")
COD_FILE = "hdx/phl_admin_boundaries.shp.zip"
STEP_DEG = 0.003
KALAYAAN = "PH1705321"


def _thin(ring, step):
    out = [ring[0]]
    for p in ring[1:]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= step:
            out.append(p)
    return [(round(x, 5), round(y, 5)) for x, y in out] if len(out) >= 4 else []


def _abbr(names: list[str]) -> list[str]:
    """Unique 3-letter ASCII codes: initials of the words, padded with the first word's letters."""
    out, used = [], set()
    for n in names:
        words = [w for w in "".join(c if c.isalnum() else " " for c in U.strip_notes(n).upper()).split()
                 if w not in ("OF", "DEL", "DE", "CITY")]
        base = "".join(w[0] for w in words)
        cands = [(base + words[0][1:])[:3], words[0][:3], (words[0][:2] + words[-1][-1])]
        cands += [words[0][:2] + c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
        a = next(c for c in cands if len(c) == 3 and c not in used)
        used.add(a)
        out.append(a)
    return out


class PhGeoAdmin(Source):
    info = SourceInfo(
        id="ph_geo_admin",
        title="Boundaries of the cities and municipalities of the Philippines",
        publisher="OCHA Philippines, from the National Mapping and Resource Information Authority (NAMRIA) and the "
        "Philippine Statistics Authority (HDX COD-AB)",
        homepage="https://data.humdata.org/dataset/cod-ab-phl",
        license="CC BY-IGO",
        description="Outlines of the 1,642 cities and municipalities, with their province and region (common "
        "operational dataset v03, valid 13 February 2025). The Negros Island Region of 2024 is formed from "
        "Negros Occidental, Negros Oriental and Siquijor; the four districts of Metro Manila are drawn as one.",
        used_for=["Provinces and cities and municipalities on the map", "The island marks of Kalayaan"],
    )

    def fetch(self, force=False):
        self.download(COD_URL, COD_FILE, force=force, expect_binary=True)

    def process(self):
        with zipfile.ZipFile(self.raw_dir / COD_FILE) as z:
            rows = read_dbf(z.read("phl_admin3.dbf"))
            shapes = list(read_shp(z.read("phl_admin3.shp")))
        if len(rows) != len(shapes):
            raise ValueError(f"admin3: {len(rows)} attribute rows, {len(shapes)} shapes")
        provinces: dict[str, dict] = {}
        munis, islands = [], []
        for r, (_, parts) in zip(rows, shapes):
            pcode, name = r["adm2_pcode"].strip(), r["adm2_name"].strip()
            reg = r["adm1_pcode"].strip()[2:]
            kind = "province"
            if name.startswith(U.NCR_DISTRICTS):
                pcode, name, kind = U.METRO_MANILA[0], U.METRO_MANILA[1], "metro"
            elif name.startswith("City of Isabela"):
                kind = "city"
            elif name.startswith("Special Geographic Area"):
                kind = "area"
            name = U.PROVINCE_NAME_FIX.get(name, name)
            region = U.region_of(U.fold(name), reg)
            provinces.setdefault(pcode, {"code": pcode, "name": name, "type": kind, "region": region,
                                         "region_2023": reg})
            code = r["adm3_pcode"].strip()
            if code == KALAYAAN:
                for ring in parts:
                    lon = sum(x for x, _ in ring) / len(ring)
                    lat = sum(y for _, y in ring) / len(ring)
                    xs, ys = [x for x, _ in ring], [y for _, y in ring]
                    islands.append({"lon": round(lon, 5), "lat": round(lat, 5), "w_deg": round(max(xs) - min(xs), 5),
                                    "h_deg": round(max(ys) - min(ys), 5)})
            rings = [t for t in (_thin(p, STEP_DEG) for p in parts) if t]
            if not rings:  # a unit made of islets only keeps its largest part whole
                big = max(parts, key=len)
                rings = [[(round(x, 5), round(y, 5)) for x, y in big]]
            munis.append({"code": code, "name": r["adm3_name"].strip(), "province": pcode, "region": region,
                          "area_km2": round(float(r["area_sqkm"] or 0), 2) or None,
                          "lon": float(r["center_lon"]), "lat": float(r["center_lat"]), "rings": rings})
        plist = sorted(provinces.values(), key=lambda p: ([c for c, _, _ in U.REGIONS].index(p["region"]), p["name"]))
        for p, a in zip(plist, _abbr([p["name"] for p in plist])):
            p["abbr"] = a
        print(f"    {len(munis)} cities and municipalities in {len(plist)} provinces; Kalayaan: {len(islands)} island parts")
        return {
            "vintage": "HDX COD-AB Philippines v03 (valid 2025-02-13); Negros Island Region (Republic Act 12000, 2024)",
            "_files": [COD_FILE],
            "regions": [{"code": c, "short": s, "name": n} for c, s, n in U.REGIONS],
            "provinces": plist,
            "munis": munis,
            "kalayaan": {"code": KALAYAAN, "islands": islands},
        }
