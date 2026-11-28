"""OpenStreetMap extract of the Philippines (Geofabrik, .osm.pbf), read with the standard-library reader in _pbf.py.

The public Overpass servers are busy or unreachable from some networks, so the OSM layers come from the daily
Geofabrik extract. This source keeps the objects the map needs, in the shape of an Overpass answer (`type`, `id`,
`tags`, `geometry`, `members`), for ph_osm_transport and ph_osm_hubs:

* roads: ways with highway=motorway|trunk; rail: railway=rail|light_rail|subway without a service tag;
* hubs: aeroway=aerodrome ways and relations, aeroway=runway ways, landuse=port and industrial=port areas;
* volcanoes: natural=volcano nodes with a name.
"""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from ._osm import ODBL_NOTE
from ._pbf import read_pbf

URL = "https://download.geofabrik.de/asia/philippines-latest.osm.pbf"
FILE = "geofabrik/philippines-latest.osm.pbf"


def kind_of(etype: str, tags: dict) -> str | None:
    """Which layer an OSM object belongs to, or None."""
    if etype == "node":
        if tags.get("natural") == "volcano" and tags.get("name"):
            return "volcanoes"
        return None
    if etype == "way" and tags.get("highway") in ("motorway", "trunk"):
        return "roads"
    if etype == "way" and tags.get("railway") in ("rail", "light_rail", "subway") and "service" not in tags:
        return "rail"
    if tags.get("aeroway") == "aerodrome" or tags.get("landuse") == "port" or tags.get("industrial") == "port":
        return "hubs"
    if etype == "way" and tags.get("aeroway") == "runway":
        return "hubs"
    return None


class PhOsmExtract(Source):
    info = SourceInfo(
        id="ph_osm_extract",
        title="OpenStreetMap extract of the Philippines (Geofabrik)",
        publisher="OpenStreetMap contributors; extract by Geofabrik GmbH",
        homepage="https://download.geofabrik.de/asia/philippines.html",
        license="ODbL 1.0. " + ODBL_NOTE,
        description="The daily OpenStreetMap extract of the Philippines. The map reads its expressways, national "
        "primary roads and railways, the airports with their runways, the port areas and the named volcanoes.",
        used_for=["Roads and railways", "Airport and port areas", "Volcanoes"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        stamp, layers = read_pbf(self.raw_dir / FILE, kind_of, relation_layers={"hubs"})
        print("    " + ", ".join(f"{k} {len(v)}" for k, v in layers.items()) + f"; data of {stamp}")
        return {"vintage": f"OpenStreetMap extract {(stamp or '')[:10]}", "_files": [FILE], "timestamp": stamp,
                "layers": layers}
