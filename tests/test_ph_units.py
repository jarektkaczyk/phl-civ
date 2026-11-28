"""The Philippine units: name folding, PSA labels, the PC-Axis reader and the census 2024 name matching."""

import unittest

from pipeline.build import units
from pipeline.sources import ph_admin_units as U
from pipeline.sources._px import cells, parse_px


class FoldTest(unittest.TestCase):
    def test_footnote_marks_are_dropped(self):
        self.assertEqual(U.strip_notes("City of Makati 1/"), "City of Makati")
        self.assertEqual(U.strip_notes("Negros Occidental  4/*"), "Negros Occidental")

    def test_city_words_meet(self):
        self.assertEqual(U.fold("CITY OF MANILA"), "manila")
        self.assertEqual(U.fold("City of Manila 1/"), "manila")
        self.assertEqual(U.fold("Cebu City", city=True), U.fold("City of Cebu", city=True))
        self.assertNotEqual(U.fold("Cebu City", city=True), U.fold("Cebu", city=True))

    def test_abbreviations_are_spelled_out(self):
        self.assertEqual(U.fold("Sto. Tomas"), U.fold("Santo Tomas"))

    def test_depth_counts_leading_dots(self):
        self.assertEqual(U.depth("....Abra"), 4)
        self.assertEqual(U.depth("PHILIPPINES"), 0)


class RegionTest(unittest.TestCase):
    def test_region_labels(self):
        self.assertEqual(U.region_code("..Region I (Ilocos Region)"), "01")
        self.assertEqual(U.region_code("NATIONAL CAPITAL REGION (NCR)"), "13")
        self.assertEqual(U.region_code("..Negros Island Region (NIR)  3/"), "18")
        self.assertIsNone(U.region_code("Atlantis"))

    def test_negros_island_region_and_sulu(self):
        self.assertEqual(U.region_of("negrosoriental", "07"), "18")
        self.assertEqual(U.region_of("cebu", "07"), "07")
        self.assertEqual(U.region_of("sulu", "19"), "09")

    def test_eighteen_regions(self):
        self.assertEqual(len(U.REGIONS), 18)
        self.assertEqual(len(set(U.VEHICLE_REGION.values())), 17)


PX = (b'CHARSET="ANSI";\nCODEPAGE="utf-8";\nTITLE="Population";\nSTUB="Area";\nHEADING="Year";\n'
      b'VALUES("Area")="A","B";\nVALUES("Year")="2020","2024";\nSOURCE="PSA";\nDATA=\n1 2\n".." 4;\n')


class PxTest(unittest.TestCase):
    def test_cells_in_file_order_and_missing_is_none(self):
        cube = parse_px(PX)
        self.assertEqual(cube["title"], "Population")
        got = dict(cells(cube))
        self.assertEqual(got[("A", "2024")], 2.0)
        self.assertIsNone(got[("B", "2020")])
        self.assertEqual(got[("B", "2024")], 4.0)

    def test_wrong_cell_count_raises(self):
        with self.assertRaises(ValueError):
            parse_px(PX.replace(b"1 2\n", b"1\n"))


class ProvinceTableTest(unittest.TestCase):
    def test_repeated_province_rows_merge_without_losing_values(self):
        # Negros Occidental listed under Region VI (empty for 2025) and again under the Negros Island Region.
        px = (b'CODEPAGE="utf-8";\nSTUB="Geolocation";\nHEADING="Year";\n'
              b'VALUES("Geolocation")="..Region VI (Western Visayas)","....Negros Occidental",'
              b'"..Negros Island Region (NIR)","....Negros Occidental";\nVALUES("Year")="2024","2025";\n'
              b'DATA=\n1 2\n3 ".."\n4 5\n6 7;\n')
        from pipeline.build.phunits import ProvinceTable
        t = ProvinceTable(parse_px(px))
        self.assertEqual(t.get("negrosoccidental", "2024"), 3.0)
        self.assertEqual(t.get("negrosoccidental", "2025"), 7.0)


class NamesTest(unittest.TestCase):
    def test_other_name_in_brackets_and_aliases(self):
        self.assertEqual(units.names("Bacungan (Leon T. Postigo)", False), {"bacungan", "leontpostigo"})
        self.assertIn("baliwag", units.names("Baliuag", False))
        self.assertEqual(units.names("Tagbilaran (Capital)", False), {"tagbilaran"})


if __name__ == "__main__":
    unittest.main()
