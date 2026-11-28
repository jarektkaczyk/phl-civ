"""The one country setting of the energy module (sources energy_*, builder build/energy.py, web/js/ext/energy).

Change ENERGY_COUNTRY to port the module to another country map. Nothing else in the module names a country.

  iso3        ISO 3166-1 alpha-3: the Ember "ISO 3 code" and the WRI "country" column
  iso2        ISO 3166-1 alpha-2: the OpenStreetMap country area (area["ISO3166-1"=iso2][admin_level=2])
  ember_name  the Ember "Area" name, used only when a row has no ISO 3 code
  gem_names   the GEM "Country/area" names of the country
  bbox        (south, west, north, east) in degrees: the Overpass query is cut into bands of `band_deg` latitude
  ember_other technology of the Ember series "Other renewables" (default "other"; "geothermal" where it is nearly all
              geothermal, as in the Philippines)
"""

ENERGY_COUNTRY = {
    "iso3": "PHL",
    "iso2": "PH",
    "ember_name": "Philippines",
    "gem_names": ["Philippines"],
    "bbox": (4.4, 114.0, 21.4, 127.0),
    "band_deg": 2.0,
    "ember_other": "geothermal",
}

# Words that name the kind of plant, not the plant, per language. The plant matcher (pipeline/build/energy.py
# name_key) drops them from every name; every language applies to every country, so a port only adds words.
# Words are folded the same way as names (lower case, Latin diacritics removed, l-with-stroke to l), so they may be
# written with or without diacritics. Non-Latin letters are written as \u escapes (the code is ASCII). An entry with
# a space is a phrase ("phong dien", wind power): its words go only together. "fil" is Filipino (Philippines): planta, kuryente, presa. "ur" is Urdu (Pakistan): bijli ghar,
# power plant, station, solar, wind, hydro (pan bijli), project, energy, farm, thermal, dam.
ENERGY_GENERIC_WORDS = {
    "en": ["power", "plant", "powerplant", "station", "solar", "wind", "farm", "park", "hydropower", "hydroelectric", "hydro", "thermal", "coal", "gas", "fired", "project", "pv", "energy", "the", "of", "and", "complex", "dam", "phase", "generation", "lng", "offshore", "onshore", "nearshore", "intertidal", "floating", "cluster", "center", "centre", "geothermal", "facility"],
    "fil": ["planta", "ng", "kuryente", "kuryenteng", "enerhiya", "presa", "pagawaan", "elektrika"],
    "vi": ["nha", "may", "nhiet", "thuy", "dien", "mat", "troi", "gio", "khi", "dap", "ho", "chua", "cong", "ty", "tnhh", "giai", "doan", "va", "so", "nmd", "nmdg", "nmtd", "nmnd", "dmt", "cum", "phong dien", "trang trai"],
    "pl": ["elektrownia", "elektrowni", "elektrociep\u0142ownia", "farma", "farmy", "wiatrowa", "wiatrowe", "wiatrowych", "fotowoltaiczna", "fotowoltaiczne", "s\u0142oneczna", "wodna", "w\u0119glowa", "gazowa", "j\u0105drowa", "zesp\u00f3\u0142", "blok"],
    "th": ["\u0e42\u0e23\u0e07\u0e44\u0e1f\u0e1f\u0e49\u0e32", "\u0e1e\u0e25\u0e31\u0e07\u0e07\u0e32\u0e19\u0e41\u0e2a\u0e07\u0e2d\u0e32\u0e17\u0e34\u0e15\u0e22\u0e4c", "\u0e1e\u0e25\u0e31\u0e07\u0e07\u0e32\u0e19\u0e25\u0e21", "\u0e40\u0e02\u0e37\u0e48\u0e2d\u0e19", "\u0e42\u0e0b\u0e25\u0e32\u0e23\u0e4c\u0e1f\u0e32\u0e23\u0e4c\u0e21", "\u0e1e\u0e25\u0e31\u0e07\u0e19\u0e49\u0e33", "\u0e1e\u0e25\u0e31\u0e07\u0e07\u0e32\u0e19", "\u0e42\u0e04\u0e23\u0e07\u0e01\u0e32\u0e23", "\u0e42\u0e0b\u0e25\u0e48\u0e32", "\u0e44\u0e1f\u0e1f\u0e49\u0e32", "\u0e1e\u0e32\u0e27\u0e40\u0e27\u0e2d\u0e23\u0e4c", "\u0e1a\u0e23\u0e34\u0e29\u0e31\u0e17", "\u0e08\u0e33\u0e01\u0e31\u0e14", "\u0e41\u0e2a\u0e07\u0e2d\u0e32\u0e17\u0e34\u0e15\u0e22\u0e4c", "\u0e1a\u0e08\u0e01", "\u0e0a\u0e35\u0e27\u0e21\u0e27\u0e25", "\u0e2a\u0e16\u0e32\u0e19\u0e35"],
    "ar": ["\u0645\u062d\u0637\u0629", "\u0643\u0647\u0631\u0628\u0627\u0621", "\u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621", "\u0644\u0644\u0643\u0647\u0631\u0628\u0627\u0621", "\u062a\u0648\u0644\u064a\u062f", "\u0644\u062a\u0648\u0644\u064a\u062f", "\u0637\u0627\u0642\u0629", "\u0627\u0644\u0637\u0627\u0642\u0629", "\u0644\u0644\u0637\u0627\u0642\u0629", "\u0634\u0645\u0633\u064a\u0629", "\u0627\u0644\u0634\u0645\u0633\u064a\u0629", "\u0627\u0644\u0631\u064a\u0627\u062d", "\u0631\u064a\u0627\u062d", "\u0645\u0632\u0631\u0639\u0629", "\u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0626\u064a\u0629", "\u0643\u0647\u0631\u0628\u0627\u0626\u064a\u0629", "\u0645\u0634\u0631\u0648\u0639"],
    "bn": ["\u09ac\u09bf\u09a6\u09cd\u09af\u09c1\u09ce", "\u09ac\u09bf\u09a6\u09cd\u09af\u09c1\u09ce\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", "\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", "\u09b8\u09cc\u09b0", "\u09aa\u09cd\u09b0\u0995\u09b2\u09cd\u09aa", "\u09aa\u09be\u0993\u09af\u09bc\u09be\u09b0", "\u09aa\u09cd\u09b2\u09cd\u09af\u09be\u09a8\u09cd\u099f"],
    "ur": ["\u0628\u062c\u0644\u06cc", "\u06af\u06be\u0631", "\u067e\u0627\u0648\u0631", "\u067e\u0644\u0627\u0646\u0679", "\u0627\u0633\u0679\u06cc\u0634\u0646", "\u0633\u0679\u06cc\u0634\u0646", "\u0634\u0645\u0633\u06cc", "\u0648\u0646\u0688", "\u067e\u0646", "\u0645\u0646\u0635\u0648\u0628\u06c1", "\u062a\u0648\u0627\u0646\u0627\u0626\u06cc", "\u0641\u0627\u0631\u0645", "\u06c1\u0627\u0626\u06cc\u0688\u0631\u0648", "\u062a\u06be\u0631\u0645\u0644", "\u0688\u06cc\u0645"],
}

# Languages written without spaces between words: their generic words are also cut out of longer words.
ENERGY_GENERIC_CUT = ["th"]

# Hand-checked fixes to single source records, applied before the merge (pipeline/build/energy.py apply_fixes). The key is
# the record id of the plant source; the value is {"drop": reason} or the fields to overwrite (name, name_en, lon, lat,
# mw, start). The evidence is in docs/HANDOFF.md. A port to another country starts with an empty table.
ENERGY_FIXES = {
    # Under construction: GEM lists Terra Solar as planned (4,000 MW, 2026); OSM maps it as a plant of 3,500 MW.
    "osm:relation/21111042": {"drop": "Terra Solar: 3,500 MW project under construction (GEM: planned), not an operating plant"},
    # Leyte geothermal field: GEM lists Tongonan, Malitbog, Mahanagdong and Upper Mahiao as plants (653 MW). The DOE list
    # of existing power plants (Visayas, 2024) gives Unified Leyte 546.6 MW plus Mahanagdong binary 31.3 MW. WRI holds
    # the whole field as one record (610 MW), so it would count the GEM plants again. OSM holds Mahanagdong in units.
    "wri:WRI1001943": {"drop": "Unified Leyte (610 MW): the field total; the map holds the field as the GEM plants (653 MW) against 546.6 MW in the DOE list"},
    "osm:way/972982999": {"name": "Mahanagdong geothermal power plant"},
    "osm:way/972982998": {"drop": "Mahanagdong-B: unit B of GEM Mahanagdong (180 MW = unit A 120 MW + unit B 60 MW)"},
    # OSM "Leyte Geothermal Power Plant" (57.2 MW) is the Leyte Optimization plant, a component of Unified Leyte. The GEM
    # plants of the field already total 653 MW, 106 MW above the DOE total of 578 MW (546.6 + 31.3), so it is left out.
    "osm:way/972983000": {"drop": "Leyte Geothermal Power Plant (57 MW, Leyte Optimization): left out, the GEM plants of the field already exceed the DOE total"},
    # Makban (Laguna and Batangas): the DOE list (Luzon, 2024) gives 442.8 MW plus 15.7 MW binary (WRI has both). GEM lists
    # 362 MW; OSM maps the whole field as 459.5 MW.
    "gem:L100000700094": {"mw": 442.8},
    "osm:relation/13088522": {"drop": "Makban Geothermal Plant B (459.5 MW): the same field as GEM Makban, which holds the DOE capacity of 442.8 MW"},
    # Palinpinon (Negros Oriental): WRI holds both units (192.5 MW), GEM lists Palinpinon 1 (114 MW) and 2 (80 MW).
    "wri:WRI1001941": {"drop": "Palinpinon GPP (192.5 MW): units 1 and 2, listed by GEM as Palinpinon 1 and 2 (194 MW)"},
    # Mount Apo (Cotabato): GEM "Mindanao geothermal power plant" (110 MW) is Mindanao 1 and 2 at Mount Apo.
    "wri:WRI1001956": {"drop": "Mt Apo (109 MW): GEM Mindanao geothermal power plant (110 MW) is the same plant"},
    # WRI San Lorenzo carries longitude 124.03: a typo for 121.03, where GEM San Lorenzo power station (550 MW) stands.
    "wri:WRI1001887": {"drop": "San Lorenzo (530 MW): wrong longitude (124.03 instead of 121.03); it is GEM San Lorenzo power station"},
    # Coal: GEM lists 12.64 GW, the Ember capacity of 2025. These records repeat GEM plants at the same site.
    "osm:way/804751698": {"drop": "SLPGC Calaca (300 MW): inside GEM Calaca power station (900 MW); WRI SLTEC Puting Bato is GEM Puting Bato"},
    "wri:WRI1030470": {"drop": "SCPC U1 (300 MW): at the site of GEM Limay power station (536 MW)"},
    "osm:way/635909487": {"drop": "Toledo Power Company (150 MW): GEM Toledo City power station (82 MW) and Cebu Energy (246 MW) hold the site"},
    "wri:WRI1023892": {"drop": "SEC Sarangani Energy (118 MW): GEM Kamanga power station (210 MW) is the same plant"},
    "wri:WRI1001921": {"drop": "Cebu TPP Salcon (107 MW): GEM Naga power station (221 MW) is the same site"},
    # Solar: coordinates and duplicates.
    "wri:WRI1023909": {"drop": "Helios (132.5 MW): coordinates 400 km from the plant; it is GEM Cadiz solar (Helios Solar Energy, 132 MW)"},
    "osm:way/1273120139": {"drop": "Lucanin 2 (154 MW): GEM lists the Lucanin solar project as planned"},
    "osm:way/1328528794": {"drop": "PV Sinag Laoag 1 (159 MW): second polygon of the Laoag solar plant (GEM 129 MW; OSM Laoag 2, 128 MW)"},
    "wri:WKS0064793": {"drop": "SaCaSol 1C/D (23 MW): part of GEM San Carlos and Sacasun solar projects, 1 km away"},
    "wri:WKS0064334": {"drop": "SaCaSol 1B (9 MW): inside GEM San Carlos solar project (45 MW)"},
    # Gas, hydro: the same plant mapped twice or in two sources.
    "osm:way/492370927": {"drop": "Avion open cycle (94 MW): the same plant as WRI Avion (100 MW), 1 km away"},
    "osm:relation/14195941": {"drop": "Binga powerhouse (132 MW): GEM Binga hydroelectric plant (140 MW), 1 km away"},
    "wri:WRI1001904": {"drop": "Bakun (70 MW): GEM Bakun AC hydroelectric plant (75 MW)"},
    "osm:way/250502684": {"drop": "Botocan (20.8 MW): GEM Botocan hydroelectric plant (21 MW), 2 km away"},
    # Wind: WRI lists Bangui in phases 1 and 3 (33 + 18.9 MW), which GEM lists as one plant, Bangui Bay (52 MW).
    "wri:WRI1001906": {"drop": "Bangui Wind Power (33 MW): phase 1 of GEM Bangui Bay wind farm (52 MW)"},
    "wri:WRI1001907": {"drop": "Bangui Wind Power Ph3 (18.9 MW): phase 3 of GEM Bangui Bay wind farm (52 MW)"},
    # Battery storage is no power plant.
    "osm:way/1321600979": {"drop": "Mexico battery energy storage system: storage, not generation"},
    "osm:way/1225188837": {"drop": "Concepcion BESS: storage, not generation"},
    "osm:way/1501613524": {"drop": "Integrated Renewable Power Facility Hub: battery storage record, not generation"},
    # Ingrid and Malaya are two plants in Pililla (GEM Ingrid power station 150.7 MW, Malaya Thermal 650 MW). The OSM
    # Ingrid record carries 600 MW, joined Malaya by position and capacity, and is left out: GEM holds both plants.
    "osm:way/1177381240": {"drop": "Ingrid Power Pililla (600 MW in OSM): GEM lists Ingrid (150.7 MW) and Malaya (650 MW) as separate plants"},
}

# Plants added by hand: no OSM, WRI or GEM record holds them. {source list they join: [point, ...]}; each point has the
# fields of a source record plus a "note" with the evidence. The Almanac rule of the module names them.
ENERGY_ADDS = {
    "energy_osm": [
        # DOE list of existing power plants, Visayas grid, 2024: Mahanagdong binary, 31.3 MW, operating. No map object
        # and no start year; the position is the Mahanagdong site of GEM (11.131 N, 124.669 E).
        {"id": "add:mahanagdong-binary", "tech": "geothermal", "name": "Mahanagdong binary geothermal power plant", "name_en": None,
         "aliases": [], "owner": "Energy Development Corporation", "mw": 31.3, "start": None, "end": None, "status": "operating",
         "lon": 124.669, "lat": 11.131, "note": "DOE list of existing power plants, Visayas grid, 2024"},
    ],
}
