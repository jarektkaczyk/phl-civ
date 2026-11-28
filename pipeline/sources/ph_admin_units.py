"""The administrative units of the Philippines, as the map uses them. A helper (no Source).

* Regions: 18, with the Negros Island Region (Republic Act 12000, 2024) made of Negros Occidental, Negros Oriental and
  Siquijor. The boundary file (HDX COD-AB v03, valid 2025-02-13) still puts them in Regions VI and VII; the census
  2024 tables already use the new region. `region_of()` gives the 2024 region of a province.
* Provinces: the 82 provinces, plus Metro Manila (the National Capital Region, whose four districts the boundary file
  keeps apart), the City of Isabela (not part of Basilan) and the Special Geographic Area of BARMM. They are the map's
  provinces (world `states`).
* Cities and municipalities: the 1,642 units of the boundary file (world `counties`).

Names are matched across sources with `fold()`, which drops case, accents, punctuation, footnote marks and the
words "City of" so that "CITY OF MANILA", "City of Manila 1/" and "Manila" meet.
"""

from __future__ import annotations

import re
import unicodedata

# Region code (PSGC), short name, official name. Order: PSGC order, the National Capital Region first.
REGIONS = [
    ("13", "NCR", "National Capital Region (NCR)"),
    ("14", "CAR", "Cordillera Administrative Region (CAR)"),
    ("01", "Region I", "Ilocos Region"),
    ("02", "Region II", "Cagayan Valley"),
    ("03", "Region III", "Central Luzon"),
    ("04", "Region IV-A", "CALABARZON"),
    ("17", "MIMAROPA", "MIMAROPA Region"),
    ("05", "Region V", "Bicol Region"),
    ("06", "Region VI", "Western Visayas"),
    ("18", "NIR", "Negros Island Region (NIR)"),
    ("07", "Region VII", "Central Visayas"),
    ("08", "Region VIII", "Eastern Visayas"),
    ("09", "Region IX", "Zamboanga Peninsula"),
    ("10", "Region X", "Northern Mindanao"),
    ("11", "Region XI", "Davao Region"),
    ("12", "Region XII", "SOCCSKSARGEN"),
    ("16", "Region XIII", "Caraga"),
    ("19", "BARMM", "Bangsamoro Autonomous Region in Muslim Mindanao (BARMM)"),
]
REGION_NAME = {c: n for c, _, n in REGIONS}
REGION_SHORT = {c: s for c, s, _ in REGIONS}
NIR_PROVINCES = {"negrosoccidental", "negrosoriental", "siquijor"}

# The boundary file's province-level units that the map merges or renames.
NCR_DISTRICTS = "Metropolitan Manila"  # the four district names start with this
METRO_MANILA = ("PH13", "Metro Manila")
PROVINCE_NAME_FIX = {"City of Isabela (not a province)": "City of Isabela",
                     "Cotabato (North Cotabato)": "Cotabato"}

# The tables of the vehicle registrations (LTO, PSA Table 13.5) use the 17 regions before 2024 with these labels.
VEHICLE_REGION = {"NCR": "13", "CAR": "14", "Region I": "01", "Region II": "02", "Region III": "03",
                  "Region IV-A": "04", "MIMAROPA": "17", "Region V": "05", "Region VI": "06", "Region VII": "07",
                  "Region VIII": "08", "Region IX": "09", "Region X": "10", "Region XI": "11", "Region XII": "12",
                  "CARAGA": "16", "BARMM": "19"}

_FOOT = re.compile(r"(\s+(?:\d{1,2}|[a-z])?\s*[/*]+\s*,?)+\s*$|(\s+[a-z]{1,2}\d?,?)+\s*$")


def strip_notes(name: str) -> str:
    """'City of Makati 1/' -> 'City of Makati'; 'Negros Occidental  4/*' -> 'Negros Occidental'."""
    s = " ".join(str(name).replace("\u00a0", " ").split())
    s = s.split(" (w/o")[0]
    prev = None
    while prev != s:
        prev = s
        s = _FOOT.sub("", s).strip().rstrip(",").strip()
    return s


def fold(name: str, city: bool = False) -> str:
    """Lower-case ASCII key of a place name, without footnote marks and punctuation.

    With city=False the words 'City of' and 'City' are dropped ('CITY OF MANILA' -> 'manila'); with city=True they
    become a 'city' prefix, so 'Cebu City' and 'City of Cebu' meet as 'citycebu' and stay apart from the province
    'Cebu'."""
    s = strip_notes(str(name).lstrip("."))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = s.replace("mt. ", "mountain ").replace("sto.", "santo ").replace("sta.", "santa ").replace("gen.", "general ")
    s = re.sub(r"\bmunicipality of\b|\bisland garden\b", " ", s)
    is_city = bool(re.search(r"\bcity\b", s))
    s = re.sub(r"\bcity of\b|\bcity\b", " ", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return ("city" + s) if city and is_city else s


def region_code(label: str) -> str | None:
    """The region code of a region label in a PSA table ('..Region I (Ilocos Region)', 'NATIONAL CAPITAL REGION
    (NCR)', '..Negros Island Region (NIR)  3/'), or None."""
    f = re.sub(r"\d+$", "", fold(label))
    for code, short, name in REGIONS:
        if f in (fold(short), fold(name)) or (short not in ("NCR", "CAR", "NIR", "BARMM", "MIMAROPA")
                                              and f == fold(short)):
            return code
    if f.startswith("bangsamoro"):
        return "19"
    if f == "caraga":
        return "16"
    return None


def region_of(province_fold: str, cod_region: str) -> str:
    """The 2024 region code of a province, given its folded name and its region code in the boundary file.

    The census 2024 tables list Sulu under Region IX (Zamboanga Peninsula), after the Supreme Court ruling of 2024
    that Sulu is not part of BARMM."""
    if province_fold == "sulu":
        return "09"
    return "18" if province_fold in NIR_PROVINCES else cod_region


def depth(label: str) -> int:
    """Nesting depth of a PSA table label: the number of leading dots ('....Abra' -> 4)."""
    return len(label) - len(label.lstrip("."))
