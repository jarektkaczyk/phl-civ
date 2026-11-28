"""The capital banner: one city for Metro Manila (pipeline/build/cities.py capital_city)."""

import json
import unittest

from pipeline.build.cities import CAPITAL_ID, CAPITAL_NAME, MEMBER_PROVINCE, capital_city
from pipeline.build.cities import check as check_capital
from pipeline.build.phunits import ProvinceTable
from pipeline.build.world import URBAN_MIN_PCT
from pipeline.core.hexgrid import HexGrid
from pipeline.core.paths import INTERIM, WEB_DATA


class FlatProjection:
    """lon/lat are map km already (tests only)."""

    def __call__(self, lon, lat):
        return lon, lat

    def inverse(self, x, y):
        return x, y


def unit(pop, pop20, pop15, land, urban):
    return {"pop2024": pop, "pop2020": pop20, "pop2015": pop15, "land_km2": land, "urban2024": urban}


class CapitalCityTest(unittest.TestCase):
    def setUp(self):
        # Row 1 of a 8 x 3 grid. Hexes 0-3 hold NCR land and are built up (hex 3 has another town's banner by its own
        # position); hex 4 is water; hex 5 is built up but holds no NCR land; hex 6 is NCR land, barely built up;
        # hex 7 is NCR land, built up, but cut off from hex 3 by the water.
        self.grid = HexGrid(4.0, 8, 3)
        n = self.grid.size
        self.row = [self.grid.index(c, 1) for c in range(8)]
        owner, water, developed = [-1] * n, [0] * n, [0] * n
        samples = [[] for _ in range(n)]
        for k, i in enumerate(self.row):
            owner[i] = 0 if k in (0, 1, 2, 3, 6, 7) else 1
            developed[i] = 90
            samples[i] = [0] * 7 if k in (0, 1, 2, 3, 6, 7) else [1] * 7
        samples[self.row[2]] = [0] * 5 + [1, 1]  # a hex of another province holding land of the region
        owner[self.row[2]] = 1
        water[self.row[4]] = 1
        developed[self.row[6]] = URBAN_MIN_PCT - 1
        self.world = {"owner": owner, "water": water, "states": ["PH13", "PH04"], "counties": ["A", "B", "C", "X"],
                      "county_samples": [[{0: 0, 1: 3}.get(v, v) for v in s] for s in samples], "pct": {"developed": developed}}
        self.members = [{"code": c, "name": f"Unit {c}", "province": MEMBER_PROVINCE} for c in "ABC"]
        self.units = {"A": unit(100, 90, 80, 10.0, 100), "B": unit(200, 190, 180, 20.0, 200), "C": unit(300, 270, 250, 30.0, 150)}
        self.people = [0.0] * n
        for k, i in enumerate(self.row):
            self.people[i] = 1000.0 * (k + 1)
        self.people[self.row[7]] = 500.0
        self.other = {self.row[3]}

    def build(self, **kw):
        notes = []
        args = dict(world=self.world, grid=self.grid, proj=FlatProjection(), members=self.members, units=self.units,
                    people=self.people, other_cells=self.other, abbr={MEMBER_PROVINCE: "MME"}, notes=notes)
        args.update(kw)
        return capital_city(**args), notes

    def test_population_is_the_sum_of_the_units(self):
        city, _ = self.build()
        self.assertEqual(city["population"], 600)
        self.assertEqual(city["pop_series"], {"2015": 510, "2020": 550, "2024": 600})
        self.assertAlmostEqual(city["growth"], 600 / 550 - 1, places=4)
        self.assertEqual(city["growth_years"], [2020, 2024])
        self.assertEqual(city["area_km2"], 60.0)
        self.assertEqual(city["density"], 10.0)
        self.assertEqual(city["urban"], 0.75)
        self.assertEqual(city["units"], ["A", "B", "C"])
        self.assertEqual((city["id"], city["name"]), (CAPITAL_ID, CAPITAL_NAME))
        self.assertTrue(city["capital"])
        self.assertEqual(city["scope"], "city")
        self.assertEqual(city["states"], ["MME"])

    def test_built_up_hexes_of_the_region_form_the_city(self):
        city, notes = self.build()
        # The banner hex is the people-weighted centre of hexes 0-2 (hex 3 belongs to another town's banner).
        self.assertEqual(city["cell"], self.row[1])
        self.assertEqual({s[0] for s in city["spill"]}, {self.row[0], self.row[2]})
        self.assertEqual(dict(map(tuple, city["spill"]))[self.row[2]], 3000)
        self.assertEqual(city["footprint"][0], self.row[1])
        self.assertEqual(len(notes), 1)  # hex 7 is built up but not joined to the banner hex
        self.assertIn("not joined", notes[0])

    def test_hexes_without_region_land_or_built_up_stay_out(self):
        city, _ = self.build()
        left_out = {self.row[3], self.row[4], self.row[5], self.row[6], self.row[7]}
        self.assertFalse(left_out & set(city["footprint"]))

    def test_a_unit_without_a_census_figure_keeps_the_banners(self):
        self.units["B"]["pop2024"] = None
        city, notes = self.build()
        self.assertIsNone(city)
        self.assertEqual(len(notes), 1)


@unittest.skipUnless((WEB_DATA / "cities.json").exists() and (INTERIM / "ph_psa.json").exists(), "built data needed")
class BuiltCapitalTest(unittest.TestCase):
    def test_population_equals_the_official_ncr_total_and_its_17_units(self):
        cities = json.loads((WEB_DATA / "cities.json").read_text())
        cap = next(c for c in cities if c["capital"])
        psa = json.loads((INTERIM / "ph_psa.json").read_text())["data"]["tables"]["pop"]
        official = ProvinceTable(psa).get("region:13", "2024 Population")
        self.assertEqual(cap["population"], official)
        self.assertEqual(cap["population"], 14_001_751)
        self.assertEqual(len(cap["units"]), 17)
        self.assertFalse([c["id"] for c in cities if c["id"] in cap["units"]])
        self.assertFalse(set(cap["footprint"]) & {c["cell"] for c in cities if c is not cap})

    def test_pipeline_check_passes(self):
        lines = check_capital(WEB_DATA)
        self.assertTrue(lines)
        self.assertFalse([m for level, m in lines if level == "FAIL"], lines)


if __name__ == "__main__":
    unittest.main()
