"""English and Filipino: the catalogue lookup, plurals, number and date formats, ISO dates in data, the missing-key check.

The browser half (web/js/i18n.js) runs under node when it is installed.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pipeline.build import i18n as i18n_check
from pipeline.core import i18n

ROOT = Path(__file__).resolve().parent.parent
I18N_JS = ROOT / "web" / "js" / "i18n.js"
NBSP = "\u00a0"
CAT = {
    "Median age": "Panggitnang edad",
    "{name} in {year}": "{name} noong {year}",
    "{n} towns": "{n} bayan",
    "Population on {date}": "Populasyon noong {date}",
}
FIL_DAY = "Hunyo 30, 2026"
FIL_MONTH = "Oktubre 2026"


class IsoDatesTest(unittest.TestCase):
    def test_english_dates_become_iso(self):
        self.assertEqual(i18n.iso_dates("GUS population 30 June 2026; students 31 Dec 2025"),
                         "GUS population 2026-06-30; students 2025-12-31")
        self.assertEqual(i18n.iso_dates("GUS, October 2026, May 2026, and December 2025"),
                         "GUS, 2026-10, 2026-05, and 2025-12")
        self.assertEqual(i18n.iso_dates("June 30, 2026"), "2026-06-30")
        self.assertEqual(i18n.iso_dates("closed 31 Sept 2025"), "closed 31 Sept 2025")  # not a real date

    def test_other_text_is_left_alone(self):
        for s in ["Varso Tower", "Sejm 2023", "2015 to 2025", "Plac 3 Maja", "May I help", "2017-2021"]:
            self.assertEqual(i18n.iso_dates(s), s)

    def test_deep_skips_links_and_ids(self):
        doc = {"note": "as of 1 January 2026", "ref": "https://x/1 January 2026", "items": [{"vintage": "May 2026"}]}
        self.assertEqual(i18n.iso_dates_deep(doc),
                         {"note": "as of 2026-01-01", "ref": "https://x/1 January 2026", "items": [{"vintage": "2026-05"}]})


class FormatTest(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(i18n.fmt_date("2026-06-30", "en"), "30 June 2026")
        self.assertEqual(i18n.fmt_date("2026-06-30", "fil"), FIL_DAY)
        self.assertEqual(i18n.fmt_date("2026-10", "fil"), FIL_MONTH)
        self.assertEqual(i18n.fmt_date("2025", "fil"), "2025")

    def test_dates_inside_text(self):
        self.assertEqual(i18n.localize_dates("PSA, 2026-06-30 and 2026-10.", "fil"), f"PSA, {FIL_DAY} and {FIL_MONTH}.")
        for s in ["https://x.ph/2026-04/a", "regional/2026-01/x.xlsx", "2017-2021", "rounds 2015-2025", "?d=2026-10-01"]:
            self.assertEqual(i18n.localize_dates(s, "fil"), s)

    def test_numbers(self):
        self.assertEqual(i18n.fmt_num(1866929, 0, "en"), "1,866,929")
        self.assertEqual(i18n.fmt_num(1866929, 0, "fil"), "1,866,929")
        self.assertEqual(i18n.fmt_num(12.5, 1, "fil"), "12.5")
        self.assertEqual(i18n.fmt_pct(0.163, 1, "fil"), "16.3%")
        self.assertEqual(i18n.fmt_pct(0.163, 1, "en"), "16.3%")


class CatalogueTest(unittest.TestCase):
    def test_lookup_and_placeholders(self):
        self.assertEqual(i18n.t("Median age", "fil", CAT), CAT["Median age"])
        self.assertEqual(i18n.t("Median age", "en", CAT), "Median age")
        self.assertEqual(i18n.t("{name} in {year}", "fil", CAT, name="Bohol", year="2025"), "Bohol noong 2025")
        self.assertEqual(i18n.t("Not there", "fil", CAT), "Not there")  # falls back to English
        self.assertEqual(i18n.t("Population on {date}", "fil", CAT, date="2026-06-30"), f"Populasyon noong {FIL_DAY}")
        self.assertEqual(i18n.t("{name} in {year}", "en", CAT, name="X", year=2024), "X in 2024")  # no "2,024"

    def test_filipino_plural_has_one_form(self):
        self.assertEqual({i18n.plural_category(n, "fil") for n in [0, 1, 2, 5, 1.5]}, {"other"})
        forms = {"one": "{n} town", "other": "{n} towns"}
        self.assertEqual([i18n.plural(n, forms, "fil", CAT) for n in (1, 5)], ["1 bayan", "5 bayan"])
        self.assertEqual([i18n.plural(n, forms, "en", CAT) for n in (1, 2)], ["1 town", "2 towns"])


class ExtractTest(unittest.TestCase):
    def make_site(self, cat):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "js" / "ui").mkdir(parents=True)
        (tmp / "data").mkdir()
        (tmp / "i18n").mkdir()
        (tmp / "js" / "ui" / "a.js").write_text(
            'const a = t("Open the map");\n'
            "const b = t('It\\'s here', {x: 1});\n"
            "// t(\"In a comment\")\n"
            "const c = t(`Plain template`);\n"
            "const d = t(`Has ${x}`);\n"
            'const e = t.plural(n, { one: "{n} town", other: "{n} towns" });\n'
            "const f = t(lens.name);\n"
            'const g = format("not a key");\n', encoding="utf-8")
        (tmp / "data" / "lenses.json").write_text(json.dumps(
            {"vintage": "PSA 2026-06-30", "groups": [{"name": "People"}],
             "lenses": [{"id": "age", "name": "Median age", "unit": "years", "description": None, "color": "#fff"}]}))
        (tmp / "index.html").write_text(
            '<html><head><title>Pilipinas</title><meta name="description" content="A map of the Philippines"></head>'
            '<body><button aria-label="Share this view"></button><p>Text version</p><script>var x="no";</script></body></html>')
        (tmp / "i18n" / "fil.json").write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
        return tmp

    def test_keys_from_js_data_and_html(self):
        web = self.make_site({})
        keys = i18n.all_keys(web)
        for k in ["Open the map", "It's here", "Plain template", "{n} towns", "People", "Median age", "years",
                  "PSA 2026-06-30", "A map of the Philippines", "Share this view", "Text version", "Pilipinas"]:
            self.assertIn(k, keys)
        for k in ["In a comment", "not a key", "#fff", "age", "no"]:
            self.assertNotIn(k, keys)
        self.assertTrue(keys["{n} towns"]["plural"])
        self.assertTrue(any(w.startswith("js/ui/a.js:1") for w in keys["Open the map"]["where"]))

    def test_missing_and_check(self):
        web = self.make_site({"Open the map": "Buksan ang mapa", "{n} towns": ""})
        miss = i18n.missing(web, i18n.load_catalogue(web / "i18n" / "fil.json"))
        self.assertNotIn("Open the map", miss)
        self.assertIn("{n} towns", miss)  # an empty entry is missing
        self.assertIn("Median age", miss)
        lines = i18n_check.check(web / "data")
        self.assertEqual(lines[0][0], "FAIL")
        self.assertIn(f"{len(miss)} of", lines[0][1])

    def test_complete_catalogue_passes(self):
        web = self.make_site({})
        full = {k: "x " + k for k in i18n.all_keys(web)}
        (web / "i18n" / "fil.json").write_text(json.dumps(full), encoding="utf-8")
        i18n._CACHE.clear()
        self.assertEqual([lv for lv, _ in i18n_check.check(web / "data")], ["PASS"])

    def test_placeholder_problems(self):
        probs = i18n.placeholder_problems({"{a} and {b}": "{a} at {c}", "Bold": "<b>Makapal</b>", "Fine {n}": "Ayos {n}"})
        self.assertEqual(len(probs), 2)


JS = r"""
const m = await import(process.argv[1]);
const en = {
  t: m.t("Median age"), num: m.num(1866929), pct: m.pct(0.163), compact: m.compact(3.92e12), money: m.money(3.92e12),
  date: m.date("2026-06-30"), month: m.date("2026-10"), plural: [1, 2].map((n) => m.t.plural(n, {one: "{n} town", other: "{n} towns"})),
  href: m.langHref("fil", {pathname: "/phl-civ/", search: "", hash: "#city=uc1"}),
  bare: m.langHref("fil", {pathname: "/phl-civ", search: "", hash: ""}), year: m.t("{name} in {year}", {name: "X", year: 2024}),
};
m.setLocale("fil", JSON.parse(process.argv[2]));
const fil = {
  t: m.t("Median age"), vars: m.t("{name} in {year}", {name: "Bohol", year: 2025}), missing: m.t("Not there"),
  num: m.num(1866929), dec: m.num(12.5, 1), pct: m.pct(0.163), mln: m.compact(18.6e6),
  plural: [1, 5].map((n) => m.t.plural(n, {one: "{n} town", other: "{n} towns"})),
  href: m.langHref("en", {pathname: "/phl-civ/fil/", search: "", hash: "#lens=hdi"}),
};
console.log(JSON.stringify({en, fil}));
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class BrowserI18nTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run = subprocess.run(["node", "--input-type=module", "-e", JS, I18N_JS.as_uri(), json.dumps(CAT)],
                             capture_output=True, text=True, timeout=30, check=True)
        cls.out = json.loads(run.stdout)

    def test_english(self):
        en = self.out["en"]
        self.assertEqual(en["t"], "Median age")
        self.assertEqual((en["num"], en["pct"], en["compact"], en["money"]), ("1,866,929", "16.3%", "3.92T", "\u20b13.92T"))
        self.assertEqual((en["date"], en["month"]), ("30 June 2026", "October 2026"))
        self.assertEqual(en["plural"], ["1 town", "2 towns"])
        self.assertEqual(en["href"], "/phl-civ/fil/#city=uc1")
        self.assertEqual((en["bare"], en["year"]), ("/phl-civ/fil/", "X in 2024"))

    def test_filipino(self):
        fil = self.out["fil"]
        self.assertEqual((fil["t"], fil["missing"]), (CAT["Median age"], "Not there"))
        self.assertEqual(fil["vars"], "Bohol noong 2025")
        self.assertEqual((fil["num"], fil["dec"], fil["pct"]), ("1,866,929", "12.5", "16.3%"))
        self.assertEqual(fil["mln"], f"18.6{NBSP}milyon")
        self.assertEqual(fil["plural"], ["1 bayan", "5 bayan"])
        self.assertEqual(fil["href"], "/phl-civ/#lens=hdi")


class DatePatternTest(unittest.TestCase):
    """A source line whose dates move keeps one catalogue entry (pipeline/core/i18n.py date_pattern, lookup)."""

    CAT = {"GUS, {d1}, {d2}, and {d3}": "GUS, {d1}, {d2} i {d3}", "Change 2015-2025": "Zmiana 2015-2025",
           "Exact 2026-10": "Dokladnie 2026-10"}

    def test_pattern(self):
        self.assertEqual(i18n.date_pattern("GUS, 2026-10, 2026-05, and 2025-12"),
                         ("GUS, {d1}, {d2}, and {d3}", ["2026-10", "2026-05", "2025-12"]))
        self.assertEqual(i18n.date_pattern("Change 2015-2025")[1], [])  # a range stays literal
        self.assertEqual(i18n.date_pattern("Census 2021-03-31")[0], "Census {d1}")

    def test_lookup_by_pattern(self):
        self.assertEqual(i18n.lookup("GUS, 2026-11, 2026-05, and 2025-12", self.CAT), "GUS, 2026-11, 2026-05 i 2025-12")
        self.assertEqual(i18n.t("GUS, 2026-11, 2026-05, and 2025-12", "fil", self.CAT),
                         "GUS, Nobyembre 2026, Mayo 2026 i Disyembre 2025")

    def test_exact_entry_wins(self):
        self.assertEqual(i18n.lookup("Exact 2026-10", {**self.CAT, "Exact {d1}": "Wzor {d1}"}), "Dokladnie 2026-10")
        self.assertIsNone(i18n.lookup("Nothing 2026-10", self.CAT))


if __name__ == "__main__":
    unittest.main()
