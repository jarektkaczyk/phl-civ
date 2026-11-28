"""Natural Earth 1:10m around the Philippines: the outlines of the neighbouring countries (shown under fog), lakes
and rivers.

Natural Earth's disputed-area features (the Spratly Islands, Scarborough Reef) are left out: the map draws no claim
of any country. The islands of the Philippines come from the OpenStreetMap land polygons and the PSA boundaries.
"""

from ..core.geo import PH_LAT, PH_LON, bbox_intersects, geojson_lines, geojson_rings, load_geojson
from ..core.source import Source, SourceInfo

TAG = "v5.1.2"  # pinned release, so the content (and sha256) cannot change under the same URL
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{TAG}/geojson"
PAD = 1.5  # degrees around the map window, so outlines that cross its edge are kept whole
BBOX = (PH_LON[0] - PAD, PH_LAT[0] - PAD, PH_LON[1] + PAD, PH_LAT[1] + PAD)
COUNTRIES = "ne_10m_admin_0_countries"
FILES = [COUNTRIES, "ne_10m_lakes", "ne_10m_rivers_lake_centerlines"]
SKIP_ISO = {"PHL", "PGA", "SCR"}  # the Philippines itself; the Spratly Islands and Scarborough Reef features

class PhGeoNe(Source):
    info = SourceInfo(
        id="ph_geo_ne",
        title="Natural Earth 1:10m (neighbouring countries, lakes, rivers)",
        publisher="Natural Earth",
        homepage="https://www.naturalearthdata.com/",
        license="Public domain",
        description="Outlines of the neighbouring countries (Malaysia, Indonesia, Taiwan; shown under fog), the larger "
        f"lakes and the river names outside the Philippines. Files are pinned to the natural-earth-vector release {TAG}.",
        used_for=["Neighbouring countries", "Lake names"],
    )

    def _path(self, name):
        return f"{TAG}/{name}.geojson"

    def fetch(self, force=False):
        for name in FILES:
            self.download(f"{BASE}/{name}.geojson", self._path(name), force=force)

    def _features(self, name):
        return load_geojson(self.raw_dir / self._path(name))

    def process(self):
        countries = []
        for f in self._features(COUNTRIES):
            p = f["properties"]
            iso = p.get("ADM0_A3")
            if iso in SKIP_ISO:
                continue
            rings = [r for r in geojson_rings(f["geometry"]) if bbox_intersects(r, BBOX)]
            if rings:
                countries.append({"iso": iso, "name": p.get("ADMIN"), "rings": rings})
        lakes = []
        for f in self._features("ne_10m_lakes"):
            if not f.get("geometry"):
                continue
            rings = geojson_rings(f["geometry"])
            if rings and bbox_intersects(rings[0], BBOX):
                p = f["properties"]
                lakes.append({"name": p.get("name"), "name_en": p.get("name"),
                              "featurecla": p.get("featurecla"), "rings": rings})
        rivers = []
        for f in self._features("ne_10m_rivers_lake_centerlines"):
            if not f.get("geometry"):
                continue
            p = f["properties"]
            for line in geojson_lines(f["geometry"]):
                if bbox_intersects(line, BBOX):
                    rivers.append({"name": p.get("name"), "name_en": p.get("name"),
                                   "rank": p.get("scalerank"), "featurecla": p.get("featurecla"), "line": line})
        print(f"    {len(countries)} countries, {len(lakes)} lakes, {len(rivers)} river lines")
        return {
            "vintage": f"Natural Earth {TAG} (1:10m)",
            "_files": [self._path(n) for n in FILES],
            "countries": countries,
            "lakes": lakes,
            "rivers": rivers,
        }
