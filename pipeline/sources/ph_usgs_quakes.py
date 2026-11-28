"""USGS earthquake catalogue (ComCat): every earthquake of magnitude 5 or more around the Philippines since 1976,
through the FDSN event web service (CSV)."""

from __future__ import annotations

import csv
import io

from ..core.source import Source, SourceInfo

BOX = (112.0, 2.0, 130.0, 24.0)  # lon0, lat0, lon1, lat1
FROM = "1976-01-01"
TO = "2026-11-28"
MIN_MAG = 5.0
URL = ("https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&orderby=time-asc"
       f"&starttime={FROM}&endtime={TO}&minmagnitude={MIN_MAG:g}"
       f"&minlongitude={BOX[0]:g}&minlatitude={BOX[1]:g}&maxlongitude={BOX[2]:g}&maxlatitude={BOX[3]:g}")
FILE = f"quakes_m{MIN_MAG:g}_{FROM}_{TO}.csv"


class PhUsgsQuakes(Source):
    info = SourceInfo(
        id="ph_usgs_quakes",
        title="USGS earthquake catalogue: earthquakes of magnitude 5 or more since 1976",
        publisher="U.S. Geological Survey, Earthquake Hazards Program (ComCat)",
        homepage="https://earthquake.usgs.gov/earthquakes/search/",
        license="Public domain (U.S. Government work)",
        description="Time, place, depth and magnitude of every earthquake of magnitude 5.0 or more recorded in the "
        "box around the Philippines from 1976 to November 2026.",
        used_for=["Earthquakes lens"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force)

    def process(self):
        text = (self.raw_dir / FILE).read_text(encoding="utf-8")
        quakes = []
        for r in csv.DictReader(io.StringIO(text)):
            if r.get("type") not in (None, "", "earthquake"):
                continue
            try:
                quakes.append({"time": r["time"][:10], "lon": round(float(r["longitude"]), 3),
                               "lat": round(float(r["latitude"]), 3), "depth_km": round(float(r["depth"] or 0), 1),
                               "mag": round(float(r["mag"]), 1)})
            except (KeyError, ValueError):
                continue
        print(f"    {len(quakes)} earthquakes of M{MIN_MAG:g}+ from {quakes[0]['time']} to {quakes[-1]['time']}")
        return {"vintage": f"USGS ComCat, M{MIN_MAG:g}+, {FROM} to {quakes[-1]['time']}", "_files": [FILE],
                "min_mag": MIN_MAG, "from": FROM, "quakes": quakes}
