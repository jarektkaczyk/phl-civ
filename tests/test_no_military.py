"""No military site on the map: the exported airport and port names, and the filters that drop military fields."""

import json
import re
import unittest
from pathlib import Path

from pipeline.sources._osm import is_military
from pipeline.sources.ph_ourairports import civil_name

WEB_DATA = Path(__file__).resolve().parent.parent / "web" / "data"
BANNED = re.compile(r"air ?base|naval|\bPAF\b|\bcamp\b|military", re.I)


def exported_names() -> list[str]:
    names = []
    infra = WEB_DATA / "infrastructure.json"
    if infra.exists():
        names += [a.get("name") or "" for a in json.loads(infra.read_text())["airports"]]
    hubs = WEB_DATA / "hubs.json"
    if hubs.exists():
        doc = json.loads(hubs.read_text())
        names += [a.get("name") or "" for a in doc["aerodromes"] + doc["ports"]]
        names += [r.get("ref") or "" for r in doc["runways"]]
    return names


class ExportTest(unittest.TestCase):
    def test_no_exported_name_is_military(self):
        names = exported_names()
        if not names:
            self.skipTest("web/data has no infrastructure or hubs file")
        self.assertEqual([n for n in names if BANNED.search(n)], [])


class FilterTest(unittest.TestCase):
    def test_shared_fields_keep_the_civil_name(self):
        self.assertEqual(civil_name("Clark International Airport / Clark Air Base"), "Clark International Airport")
        self.assertEqual(civil_name("Puerto Princesa International Airport / PAF Antonio Bautista Air Base"),
                         "Puerto Princesa International Airport")
        self.assertEqual(civil_name("Subic Bay International Airport / Naval Air Station Cubi Point"),
                         "Subic Bay International Airport")
        self.assertIsNone(civil_name("Basa Air Base"))
        self.assertEqual(civil_name("Kalibo International Airport"), "Kalibo International Airport")

    def test_military_tags_and_names(self):
        self.assertTrue(is_military({"aeroway": "aerodrome", "name": "Danilo Atienza Air Base"}))
        self.assertTrue(is_military({"aeroway": "aerodrome", "military": "airfield", "name": "Sibutu"}))
        self.assertTrue(is_military({"landuse": "military"}))
        self.assertTrue(is_military({"aeroway": "aerodrome", "name": "Rajah Buayan Airbase"}))
        self.assertFalse(is_military({"aeroway": "aerodrome", "name": "Mactan-Cebu International Airport"}))


if __name__ == "__main__":
    unittest.main()
