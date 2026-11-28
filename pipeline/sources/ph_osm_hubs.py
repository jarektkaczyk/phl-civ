"""Airports and seaports of the Philippines as areas, from OpenStreetMap: the outlines of the civil airports with
scheduled service and their runways, and the port areas (`landuse=port`, `industrial=port`), read from the Geofabrik
extract (ph_osm_extract). Military airfields and their runways are left out."""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from ..core.store import load_interim
from ._osm import MILITARY_NAME, ODBL_NOTE, chain_ways, is_military, round_coords, simplify

TOLERANCE_M = 15.0


def airfield_points() -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """(military, civil) (lon, lat) of the airfields of the Philippines in OurAirports. Civil: an airport with scheduled
    passenger service (a shared field such as Clark counts as civil). Military: any other field whose name says so."""
    import csv

    from ..core.paths import RAW

    path = RAW / "ph_ourairports" / "airports.csv"
    if not path.exists():
        return [], []
    mil, civil = [], []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["iso_country"] != "PH":
                continue
            pt = (float(r["longitude_deg"]), float(r["latitude_deg"]))
            if r["scheduled_service"] == "yes" and r["type"] in ("large_airport", "medium_airport", "small_airport"):
                civil.append(pt)
            elif MILITARY_NAME.search(r["name"]):
                mil.append(pt)
    return mil, civil


def _inside(ring, x, y) -> bool:
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        (xi, yi), (xj, yj) = ring[i], ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _rings(el: dict) -> list[list[tuple[float, float]]]:
    if el["type"] == "way":
        g = [(p["lon"], p["lat"]) for p in el.get("geometry") or [] if p]
        return [g] if len(g) >= 3 else []
    parts = []
    for m in el.get("members") or []:
        if m.get("type") == "way" and m.get("role") in ("outer", "") and m.get("geometry"):
            g = [(p["lon"], p["lat"]) for p in m["geometry"] if p]
            if len(g) >= 2:
                parts.append(g)
    # Outer rings are often split over several ways: join them end to end.
    return [r for r in chain_ways(parts) if len(r) >= 3]


class PhOsmHubs(Source):
    info = SourceInfo(
        id="ph_osm_hubs",
        title="Airport and port areas of the Philippines (OpenStreetMap)",
        publisher="OpenStreetMap contributors (Geofabrik extract)",
        homepage="https://www.openstreetmap.org/",
        license="ODbL 1.0. " + ODBL_NOTE,
        description="The outline of every civil airport with scheduled service with its runways, and the port areas, "
        "as mapped in OpenStreetMap "
        "on the extract date. They are drawn as areas when the map is zoomed in.",
        used_for=["Airports and seaports drawn as areas"],
    )

    def fetch(self, force=False):
        pass  # read from the ph_osm_extract interim (process ph_osm_extract first)

    def process(self):
        ext = load_interim("ph_osm_extract")
        aerodromes, runways, ports = [], [], []
        dropped = 0
        for el in ext["layers"].get("hubs", []):
            tags = el.get("tags") or {}
            if is_military(tags):
                dropped += 1
                continue
            name = tags.get("name:en") or tags.get("name") or None
            if tags.get("aeroway") == "runway" and el["type"] == "way":
                line = [(p["lon"], p["lat"]) for p in el.get("geometry") or [] if p]
                if len(line) >= 2:
                    runways.append({"id": f"osm:way/{el['id']}", "ref": tags.get("ref"),
                                    "width_m": float(tags["width"]) if (tags.get("width") or "").replace(".", "").isdigit() else None,
                                    "line": round_coords(line)})
                continue
            raw = _rings(el)
            rings = [round_coords(simplify(r, TOLERANCE_M)) for r in raw]
            rings = [r for r in rings if len(r) >= 3]
            if not rings:
                continue
            item = {"id": f"osm:{el['type']}/{el['id']}", "name": name, "iata": tags.get("iata"),
                    "icao": tags.get("icao"), "rings": rings, "_raw": raw}
            if tags.get("aeroway") == "aerodrome":
                aerodromes.append(item)
            else:
                ports.append(item)
        # Only airports with scheduled civil service are drawn: the outline (unsimplified) must hold an OurAirports
        # airport with scheduled service. A field shared with the air force (Clark, Zamboanga, Puerto Princesa) is a
        # civil airport and keeps its civil name; a field with no scheduled service is left out, whatever its name.
        # A runway is kept only inside a kept outline.
        _mil, civil = airfield_points()
        n_ad = len(aerodromes)
        aerodromes = [a for a in aerodromes if a["name"] and not MILITARY_NAME.search(a["name"])
                      and any(_inside(r, lon, lat) for r in a["_raw"] for lon, lat in civil)]
        for a in aerodromes + ports:
            a.pop("_raw", None)
        dropped += n_ad - len(aerodromes)
        boxes = [(min(x for r in a["rings"] for x, _ in r), min(y for r in a["rings"] for _, y in r),
                  max(x for r in a["rings"] for x, _ in r), max(y for r in a["rings"] for _, y in r), a["rings"])
                 for a in aerodromes]

        def in_civil(line):
            x, y = line[len(line) // 2]
            return any(x0 <= x <= x1 and y0 <= y <= y1 and any(_inside(r, x, y) for r in rings)
                       for x0, y0, x1, y1, rings in boxes)

        n_rw = len(runways)
        runways = [r for r in runways if in_civil(r["line"])]
        stamp = ext.get("timestamp")
        print(f"    {len(aerodromes)} aerodromes, {len(runways)} runways, {len(ports)} port areas; left out: {dropped} "
              f"military or non-scheduled airfields, {n_rw - len(runways)} runways outside a kept airport")
        return {"vintage": f"OpenStreetMap extract {stamp[:10]}" if stamp else "OpenStreetMap", "files_from": "ph_osm_extract",
                "aerodromes": aerodromes, "runways": runways, "ports": ports, "notes": [ODBL_NOTE],
                "_files": []}
