# Data contracts (v2, Philippines)

The pipeline (Python) and the browser (web/js) agree on these files in `web/data/`. Change a contract here first, then
on both sides. All coordinates are **map km**: Albers equal-area (`lat1=8, lat2=18, lat0=13, lon0=121`), origin
top-left, y **down** (see `pipeline/core/geo.py`). Per-cell arrays have length `grid.cols * grid.rows`, with index
`row * cols + col` (pointy-top, odd-r layout, `pipeline/core/hexgrid.py` and `web/js/hex.js`). `null` means "no data";
a real zero is `0`.

## Pipeline conventions

* **Sources** (`pipeline/sources/*.py`) are discovered automatically: any `Source` subclass with `info = SourceInfo(...)`.
  `process()` returns a dict; it may include `"vintage"` and `"_files"` (the raw files it used; the Almanac cites only
  those). Helpers without a Source (`ph_admin_units`, `_osm`, `_pbf`, `_pdf`, `_px`, `_raster`, `_xlsx`) are ignored by
  the registry.
* **Builders** (`pipeline/build/*.py`) are discovered automatically: a module with `REQUIRES`, `PRODUCES` and `build()`.
  They run in dependency order. Interims made by builders start with `_` (`_units`, `_world`, `_grid_lenses`,
  `_pages`). `phunits.py` is a shared helper and `i18n.py` holds only a `check()`.
* **Units.** world `states` are the 85 map provinces: the 82 provinces, Metro Manila, the City of Isabela and the
  Special Geographic Area of BARMM (`fips` = the COD-AB code, for example `"PH07022"`, Metro Manila `"PH13"`; `abbr` an
  ASCII short code; `name`; `type` "province", "metro", "city" (City of Isabela) or "area" (Special Geographic Area);
  `region` = the PSGC region code, 18 regions including the Negros Island Region `"18"`). world `counties` are the
  1,642 cities and municipalities (`geoid` = COD-AB code, `name` = the PSA census 2024 spelling, `province` = the code
  of the province it belongs to, `type` "city" or "municipality"). The `_world` interim holds `grid`, `projection`,
  `owner`, `county`, `county_samples`, `states`, `counties`, `water`, `cover`, `pct`, `notes` and
  `gminy_without_samples` (cities and municipalities that no hex sample falls in).
* **Land.** A hex sample is land when it lies in the OpenStreetMap land polygons (`ph_osm_land`); its owner is the
  province of the city or municipality (or the foreign country) whose outline covers it, by a majority of 7 samples;
  land in no outline takes its neighbours' owner.
* **Builder checks.** Any module in `pipeline/build/` may define `check(web_dir) -> [(level, message)]`; `pipeline
  check` runs them after its own checks. A missing output is a NOTE.
* **Languages.** English is the source language; `web/i18n/fil.json` maps each English string to Filipino. The data
  fields that are translated are listed in `pipeline/core/i18n.py` `DATA_TEXT`. `pipeline check` fails while a key has
  no Filipino entry; `scripts/i18n-extract.py` lists them. `pipeline/build/pages.py` writes `web/fil/index.html`.
* **Dates are ISO** in every data file; the browser formats them per language.

## world.json

As the engine's v2 world (owner, county, elev, elev_max, water, relief, cover, pct, tables, states, counties, rivers,
lakes, spits), plus:

```jsonc
"archipelagos": [{"id": "kalayaan", "name": "Kalayaan", "name_en": "Kalayaan",
                  "state": 31,                  // index of the province it belongs to (Palawan)
                  "x": 20.6, "y": 1130.9,       // label anchor, map km
                  "marks": [{"x": 20.55, "y": 1130.91, "size_km": 1.32, "reef": false}]}]
```

* `owner`: -1 water, -2 foreign land (Malaysia, Brunei, Indonesia), >= 0 index into `states`.
* `county`: per cell, the index into `counties` (the city or municipality), or -1.
* Cover ids are fixed (0 none ... 11 ice); the ids used here are 0 None, 1 Broadleaf forest, 3 Mixed forest,
  5 Mountain grassland, 6 Grassland, 7 Farmland, 8 Wetland and mangroves, 9 Built-up.
* `rivers[].name`: English inside the Philippines (curated points on the main stems), Natural Earth names outside.

## coast.json (lazy, close zoom)

`{version, vintage (OSM land polygon file date), sources, rules, rings: [[x0, y0, ...]], lines: [[x0, y0, ...]]}`: the
OSM land polygons near the Philippines and around the islands of Kalayaan, simplified to 30 m. `rings` are filled
(even-odd) over the sea hexes; `lines` are the same outlines without the seams where the source splits polygons on
whole degrees.

## hubs.json (lazy, close zoom)

`{version, vintage, sources, rules, aerodromes: [{name, iata, rings}], runways: [{ref, width_m, line}], ports: [{name,
rings}]}` in map km, from OSM (`ph_osm_hubs`).

## cities.json

Towns: every city (149), every provincial capital and every other municipality of 100,000 people or more, with its
2024 census population. A town stands at the largest GHSL urban centre (R2024A) inside it, else at the centre of its
outline.

```jsonc
{"id": "PH1307404", "name": "Quezon City", "full": "Quezon City, Metro Manila", "states": ["MME"], "province": "PH13",
 "kind": "town", "centre": false, "capital": false, "city_view": false, "metro": false,
 "x": 758.0, "y": 735.3, "cell": 24709, "population": 3084270, "population_basis": "city", "yields": {}, "jobs": {}}
```

`id` is the COD-AB code of the city or municipality. `centre` marks a provincial capital; `capital` marks the national
capital (Metro Manila, see below). `population_basis` is "city" or "municipality". `hex_province` (the code of another
province) is present only when the town's hex belongs to a different province than the town. `cell` is a land cell of
the Philippines, unique per town.

The capital only: one banner, `id` "metro-manila", for the National Capital Region. Its 16 cities and Pateros (17
units) have no banner of their own and stay in world.json `counties` and counties.json (lenses, hover, search).
Extra keys: `scope` ("city"), `units` (their COD-AB codes), `unit_people` ({code: 2024 people}), `pop_series`,
`growth`, `growth_years`, `area_km2`, `density`, `urban` (sums of the 17 units) and `spill` (`[[cell, people]]`: the
other built-up hexes of the region, joined to the banner hex; people is WorldPop 2025). `population` is the sum of the
17 units and equals the PSA 2024 total of the National Capital Region (14,001,751). The banner stands at the middle of
the built-up hexes. render/art/city.js `metroSpill` draws the spill hexes as city tiles; sites (the airport, ports)
stay on their own spill hex.

## states.json

One entry per world `states` entry, same order: `fips`, `abbr`, `name`, `type`, `region`, `region_name`, `cells`,
`land` (`{forest, crop, pasture, grass, shrub, wetland, developed}` as 0..1 fractions), `label`, `energy` (`null`: no
resources.json in this build), and the economic shape: `population` (2024 census, 1 July 2024), `pop_series` (2015,
2020, 2024), `growth` (2020 to 2024), `growth_years`, `area_km2`, `density`, `urban`, `gdp` (PSA Provincial Product
Accounts 2025, current prices, pesos), `gdp_year`, `gdp_estimated`, `gdp_per_capita`, `grdp_growth` (real growth 2024
to 2025 at constant 2018 prices), `yields: {gold, food}` (gold = `gdp`, food = palay in tonnes, 2025), `jobs` (empty),
`poverty` (poverty incidence among the population, 2023), `ranks`. Shares are 0..1 fractions; money is in pesos unless
the key ends in `_usd` or `_musd`.

## nation.json

`{vintage, year, population_date, gdp_vintage, years: {population, gdp, poverty, rice}, nation: {economic shape of the
country}, yields: [{key, icon, emoji, label, color, unit ("php" | "t"), banner (false: not drawn on town banners),
description}], industries: {}}`. Yields: Gold = gross domestic product, Palay = palay (rice) production in tonnes.

## lenses.json

```jsonc
{"vintage": "...", "groups": [{"id": "people", "name": "People", "icon": "optional"}],
 "cells": [int],                // the land cells of the Philippines; every lens's values follow this order
 "lenses": [{"id": "gdp_pc", "group": "prosperity", "name": "GDP per person", "short_name": "optional",
             "icon": "l-income", "emoji": "", "unit": "pesos per resident",
             "format": "int|php|usd|pct|float|years|category", "scale": "log|linear", "domain": [lo, hi],
             "ramp": ["#..."], "higher_is": "good|bad|neutral", "source": "ph_psa",
             "description": "...", "note": "optional legend caveat", "scale_note": "how the domain was set",
             "level": "municipality|province|region|hex",
             "values": [number|null]}]}   // one per entry of `cells`; the browser spreads them over the grid
```

`level` says where a value comes from: a city or municipality figure (2024 census, 2020 census housing tables, Global
Forest Watch) on every hex of the unit; a province figure (PSA province tables; a highly urbanized city or a city of
Metro Manila uses its own row) on every hex of the unit; a region figure (LTO vehicle registrations) on every hex of
the region; or a per-hex figure (land cover, WorldPop, night lights, rainfall, typhoons, earthquakes). Keys with no
value are left out. Domains are the 2nd-98th percentile of hexes; diverging ramps are centred on 0.

## counties.json

The 1,642 cities and municipalities, column-oriented: `{vintage, fields: [{key, label, format, unit, higher_is,
source, description, level, group}], columns: ["geoid", "name", "type", "province", "state", "area_km2", "population",
"population_2020", "density", "pop_growth", "urban", "households", "young", "elderly", "gdp_pc", "gdp_growth",
"poverty", "poverty_change", "farm_output", "fish_share", "palay", "corn", "piped_water", "refill", "flush_toilet",
"no_toilet", "concrete", "nipa", "vehicles", "motorcycles", "ev", "ev_share", "forest_loss", "cells"], rows: [[...]]}`.
`province` is the province code and `state` its `abbr`. `fields` describe the columns from `population` to
`forest_loss`; the measure keys are the lens ids.

## resources.json

Absent in this build: the page does not fetch the file. Power plants come from energy.json (below).

## energy.json (lazy, motion layer and markers)

Built by `pipeline/build/energy.py` from `energy_gem`, `energy_osm`, `energy_wri` and `energy_ember`; read by `web/js/ext/energy`.

```text
version     1
iso3        "PHL"
techs       ["solar","wind","hydro","coal","gas","oil","nuclear","biomass","geothermal","other"]
years       [first, last]   first plant start year .. newest year of any plant or Ember series
srcs        plant sources in priority order (index for plants.rows[].src)
sources     source ids for the Almanac (energy_gem_tz when any plant has tz)
vintage     {ember, plants}
coverage    "monthly" | "yearly" | "none"   (Ember)
plants      {columns: [x, y, tech, mw, start, end, operating, src, name, cell, tz, name_th], rows: [[...], ...]}
            x, y map km; tech index into techs; mw null when unknown; start, end years or null; operating 1/0;
            name or null; name_th always null in this build (Thai maps only); cell the land hex; tz 1 when a GEM unit of the
            plant carries a TransitionZero ID (CC BY-NC 4.0). Rows are sorted by MW, largest first.
national    {years, capacity_gw: {tech: [...]}, share_pct: {tech: [...]}, gen_twh: {tech|total: [...]}} or null
recent      {from, to, twh: {tech}, total_twh, share_pct: {tech}}   newest 12 months (Ember monthly) or null
units       {unit code: {mw, solar_wind_mw, by_tech: {tech: mw}}}   operating plants with a known MW
rules       Almanac text of the moving layer
```

Missing values are `null`. Ember has no capacity for its "Other renewables" series in the Philippines (0.0 GW beside 10 TWh): the builder reads that as `null`, and Ember "Other renewables" is the technology `geothermal` (`ember_other` in `energy_config.py`). The motion layer draws plants with a start year; the markers layer draws operating plants
with a known MW. The lenses `energy_capacity` and `energy_solar_wind` (group Energy) are written to `lenses.json`.

## infrastructure.json (eager)

`{version, vintage: {roads, rail, airports}, sources, rules: {roads, rail, airports, volcanoes}, road_classes:
[motorway (Expressway), trunk (National road)], rail_tiers: [main (Railway line), secondary (Other mapped line)],
roads: [[cell a, cell b, class index, ref or name]], rail: [[cell a, cell b, tier index]], ports: [] (empty),
airports: [{id, name, icao, iata, rank, size, passengers (2024, PSA; null when not listed), year, status, x, y, cell,
county: null, cbsa: null, state}], volcanoes: [{name, ele_m, x, y, cell}], totals: {network: {motorway, trunk, rail}}
(km)}`. Lines are sampled every 2.5 km and snapped to links between neighbouring hexes. `volcanoes` are the volcanoes
that PHIVOLCS lists as active, at their OSM summit.

## typhoons.json (lazy, motion layer)

`{version, vintage, sources, rules, years: [1981, last], typhoon_kt: 64, storms: [{id, name, season, year, peak_kt,
pts: [x, y, wind_kt or -1, year fraction, ...]}]}`: every storm since 1981 whose track crosses the map, 6-hourly.

## timelapse.json (lazy)

`{version, vintage, sources, rules, nightlights: {years: [2014 ... 2024], cells: [int], values: [[per cell] per year]}}`.

## sources.json

The bibliography, one entry per source: `id, title, publisher, homepage, license, description, used_for, vintage,
files: [{file, url, retrieved, sha256, bytes}]`.

## Motion layers (browser)

Animated map layers share one clock (`web/js/ext/motion/`, installed before the layers that use it and exposed as `app.motion`). A layer's
static art (arcs, routes) stays a static layer in the cached map; the moving part is a motion layer drawn every frame in
one overlay (z 92, under the city banners).

```js
app.motion.register({
  id: "typhoons",               // also the toggle id (the layer registers its own toggle with app.ui.addMapToggle, menu: false)
  name: t("Typhoons"),            // optional: the name the Almanac shows (the toggle label)
  data: "typhoons",             // optional: the web/data file whose rules, sources, vintage and attribution the Almanac shows
  axis: "day",                  // "day" | "hour" | "month" | "year" | "live": what the clock counts for this layer
  range: [0, 86400],            // day: seconds; hour: hour index (app.motion.hour("2026-01-18T00:00"));
                                // month: month index (app.motion.month("2016-01")); year: 1995..2025; live: null.
                                // May be a getter (a range that depends on the data, read every frame).
  step: 60,                     // optional: the scrubber snaps to it
  speed: 1440,                  // axis units per real second at 1x (day: 1440 = 24 h in 60 s)
  start: 23400,                 // optional: the clock value when the layer first takes the clock (default range[0])
  loop: true,                   // optional: wrap at the end (default true on "day"); else play stops on the last value
  background() { return true; },// optional: while true, the layer takes the clock only when no other motion layer is on
                                // (a layer on only by default, so a lens link keeps its own clock)
  z: 10,                        // optional: draw order among motion layers
  label(t) { return "08:15"; },             // the clock text, localized
  status(t) { return "8,492 permits"; },    // optional: a running count beside the scrubber, localized
  active() { return on; },                  // is the layer on (read every frame)
  load() { return Promise; },               // lazy data load, called once on first activation
  draw(ctx, vp, t, o) { return dotsDrawn; },// per frame; ctx in world km; vp = {x0, y0, x1, y1, s, cam, dpr};
                                            // o = {Rpx, lens, dpr, s, cam}; return the number of dots drawn
  hit(mx, my) { return {html} | null; },    // optional hover card; screen css px; html is escaped by the layer
  filter(sel) {},                           // optional: the "select" payload ({kind: "city", city} | {kind: "state", ...}
                                            // | null) when the selection changes or the layer turns on
});
app.motion.clock    // {t, axis, layer, playing, speed (1 | 4 | 16), play(), pause(), toggle(), seek(t), setSpeed(k), axisOf(id)}
app.motion.particles(path, {slots, speed, shape: "dot" | "wagon", seed, dir, offset, size, color, cars})
  // -> {len, slots, travel, bbox, at(d), draw(ctx, vp, t, {density, alpha, dir, size, color, cars, gap, offset}) -> dots}
app.motion.month("2018-06") -> 24221;  app.motion.monthIso(24221) -> "2018-06";  app.motion.hhmm(29700) -> "08:15"
app.motion.hour("2026-01-20T23:00") -> 491375;  app.motion.hourIso(491375) -> "2026-01-20T23:00"
  // hour axis: whole hours since 1970-01-01T00:00 on the data's own wall clock (no time zone, no DST)
app.motion.layers() -> [{id, name, data, axis, on, loaded, t}];  app.motion.stats() -> {frames, dots, drawMs}
```

* **Clock.** One clock bar (play/pause, time label, scrubber, the layer's `status`, speed 1x/4x/16x) sits above the lens
  dock while any motion layer is on. It follows the axis of the most recently enabled layer; layers on another axis hold
  their last frame. Each axis keeps its own value, so switching back resumes where it was. `clock.speed` is the multiplier
  of each layer's `speed`. A day layer loops; a time-lapse stops on its last value and the play button replays it.
* **Frames.** Clock time comes from `performance.now()` (frame gaps are capped at 0.25 s). While a motion layer is on
  and the clock plays, the overlay asks main for the next frame; it stops when the clock pauses, when no motion layer is
  on and while the tab is hidden. A fake clock (Playwright `page.clock`) drives it frame by frame.
* **Reduced motion.** With `prefers-reduced-motion: reduce` nothing plays by itself: the layer draws one still frame at
  its `start` and the play button works on demand.
* **URL.** `#t=` keeps the clock value in the axis's own form: `08:15` (day), `2026-01-20T23:00` (hour), `2018-06`
  (month), `2019` (year). It is
  written when the clock is paused, sought or stops, never while it plays (so a playing clock adds no history entries).
  The layers that are on stay in `layers=`. A link with `t=` opens paused at that value.
* **particles.** A dot's place is a pure function of `t`, so pause and scrub are exact. `slots` dots are spread along the
  path; `density(tDepart)` (0..1, or a number) says how many slots carry a dot for trips that left at `tDepart`, so a dot
  appears or vanishes only at the path ends. Sprites are cached per shape, colour, size and device scale; dots are drawn
  in screen pixels and the path is culled by its bounding box.
* **Budget.** At most about 3,000 moving dots and 60 fps on a mid-range phone (390x844, 4x CPU throttling in headless
  Chromium). Use level of detail by zoom (fewer cars per train, fewer routes at the country view) and cull to `vp`.
* **Animations panel.** An "Animations" button in the lens dock, right after the Map button, with the count of animations
  that are on. Its panel (`ext/motion/panel.js`) lists the motion layers under "On the map" (`typhoons`) and the
  time-lapse lenses under "Over time" (`nightlights`). Esc closes it and returns the focus to the button.
* **Hover.** A static layer `motion-hit` (z 86, draws nothing) asks the active motion layers' `hit()`, newest first.
* **Layers now.** `typhoons` (year, 1981 to the newest season; `ext/typhoons`, data `typhoons.json`) and the lens layer
  `nightlights-years` (year, 2014 to 2024; lens `nightlights`, data `timelapse.json`), which swaps the lens's `values`
  for the year on the clock and recolours the map only when the year changes.
* **Almanac.** The "Moving layers" page lists every registered layer by `name`, with the `rules`, `sources` and
  `vintage` of its `data` file (loaded on demand).


## Browser module boundaries (web/js)

* `world.js`: `prepareWorld(world, cities, extras) -> w` with `w.grid`, `w.raw`, `w.stateColor[]`, `w.cityByCell: Map<cell, city>`;
  `applyLens(w, lens, band = null)` sets `w.colors`/`w.rgb`; exports `WATER = -1`, `FOREIGN = -2`.
* `camera.js`: `Camera` with `fit()`, `toScreen()`, `toWorld()`, `zoomAt()`, `panBy()`, `centerOn()`, `flyTo(x, y, scale, ms)`,
  `step(dt) -> bool stillMoving`, `view()`.
* `render/*`: map drawing and banners. `main.js` owns input, state and wiring. `ui/*` owns DOM panels.
* The `state` object (owned by `main.js`, read by `render/*`): `cities`, `lens` (a lenses.json lens or null = terrain),
  `band` (`[t0, t1]` in normalised lens units 0..1, or null: cells outside are dimmed, see `applyLens`), `hoverCell`,
  `selectedCity` (a city object or null), `selectedState` (a state index, abbr, fips or `{index|abbr|fips}`, or null;
  resolved with `world.js` `stateIndex(w, ref)`), `showResources`.
* `render/snapshot.js`: `renderToCanvas(target, cam, w, state, nation, opts) -> {cam, hits}` draws a full frame off-screen
  (share images, OG cards) without touching the on-screen cache. `target` is a canvas, OffscreenCanvas or 2D context;
  `opts`: `banners = true`, `overlay = true`, `dpr = 1`, `fit = "contain"|"cover"|"same"`, or an explicit `scale`, `x`, `y`.

## Browser extension API (window.__app; main.js "extension API", app/api.js)

Extensions live in `web/js/ext/<name>/index.js` and export `install(app)`; `ext/index.js` loads `credit` (the
OpenStreetMap credit on the map), `motion` (the shared clock of the animated layers, installed before them; see
"Motion layers"), `advisors`, `layers` (roads, rail, ports and
airports), `coast` (the OSM coastline and the airport and port areas at close zoom, and the archipelago labels),
`timelapse` (night lights by year) and `typhoons` (storm tracks year by year). The API:

**Data.**
* `app.data.<name>`: the core files (`world`, `cities`, `states`, `nation`, `lenses`) are loaded before anything runs.
  `resources` is `null` (no file in this build), `sources` is `[]` and `counties` is `null` until `loadData` loads
  them. Optional files: `undefined` until loaded, `null` when missing (404) or invalid.
* `app.loadData(name) -> Promise<data | null>`: loads `data/<name>.json` once (cached promise; later calls return the same
  promise) and sets `app.data[name]`. Emits `"data"` `{name, data}` when it arrives. `infrastructure` is requested
  automatically right after the first frame; `coast`, `hubs`, `typhoons`, `timelapse`, `sources` and `counties` only
  when something calls `loadData`. `app.loadCounties()` = `app.loadData("counties")`.

**Static map layers** (art that belongs in the cached map, drawn once per cache render):

```js
const off = app.registerStaticLayer({
  id: "roads",                 // unique; registering the same id again replaces the layer
  z: 55,                       // where it draws among the built-in steps (app.layerZ / render/map.js Z)
  draw(ctx, vp, w, o) {},      // required. ctx starts in world km (saved/restored around the call)
  visible() { return on; },    // optional; false = not drawn, not hit-tested (part of the cache key)
  sig() { return "v1"; },      // optional; any string that changes when the art must re-render (cache key)
  minRpx: 6, maxRpx: Infinity, // optional zoom range in hex radius css px (drawn when minRpx <= Rpx < maxRpx)
  hit(xKm, yKm, Rpx) { return item | null; },   // optional hover / click test, pointer in world km
  tooltip(item) { return "<b>html</b>" | {text: "plain"} | null; },  // optional; a string is HTML: escape data yourself
  click(item, ev) { return true; },             // optional; true consumes the click (see below)
  warm(ctx, vp, w, o) {},      // optional; paint sprites for vp's zoom in idle time (stamps may land anywhere)
  snapshot: true,              // default true: drawn into share images too
});
off();   // or app.unregisterStaticLayer("roads" | layer)
```

* `o` = `{Rpx, s, dpr, lod, lens, selectedCity, showResources, snapshot, app, cells, range: {r0, r1, c0, c1},
  world(), screen(), toScreen(x, y) -> [css px]}`. `cells` are the visible cell indices; `o.screen()` switches ctx to
  screen css px of the cache canvas (use `o.toScreen`), `o.world()` back. Use sprites (`render/art/sprites.js`
  getSprite/drawSprite) for anything richer than a few paths.
* Built-in z steps: `WATER 10`, `LAND 20` (land tiles), `GRID 30`, `GLYPHS 40` (terrain), `RIVERS_BORDERS 50`, `CITIES 60`
  (city tiles), `FOG 70` (edge mist), `RESOURCES 80` (screen-space icons), `LABELS 90` (state names). A layer with z
  between two steps draws after the lower one; equal to a step = right after it. Suggested slots: 45 terrain
  improvements, **55 roads and rail**, 58 restricted ground / protected land hatching, **65 sites** (ports, airports,
  forts, wonders, plaques), **85 trade routes** (above resources, under state names).
* The cache key includes every layer's id, `visible()` and `sig()`, so toggling or restyling re-renders the cache and
  nothing else does. Errors in `draw`/`hit`/`sig`/... are logged once per layer and the layer is skipped.
* **Performance**: nothing may animate continuously (an idle map draws no frames); keep each layer under ~3 ms per cache
  render at typical zooms (time it with `drawStatic(..., {layers: app.staticLayers(), timings: T})`: it reports
  `layer:<id>`); precompute geometry once (not per draw); cull to `vp`.
* `app.staticLayers()` lists the registered layers; `app.hitLayer(mx, my)` (screen css px) -> `{layer: id, item} | null`.

**Hover and click.** The hover tooltip asks the layers (highest z first, only those drawn at the current zoom) after the
city banners: the first non-null `hit()` wins and its `tooltip(item)` is shown (the cell tooltip otherwise). The
`"hover"` event payload is `{cell, city, resource, x, y, layer, item}` (`layer` = id or null). A click builds
`ev = {cell, city, resource, state, x, y, pointerType, layer, item}`; outside a mode the layer's `click(item, ev)` goes
first (true consumes it), then the `"mapclick"` handlers, then the default (select city/state). While a mode is active
(City View, advisors) the `"mapclick"` handlers go first and the layer's `click` only after them.

**Map toggles.** `app.ui.addMapToggle({id, label, icon, get() -> bool, set(on), title?, default?, menu?}) -> remove()`: a switch
in the "Map" menu next to the Resources toggle in the lens dock (one button + a small menu, so it fits phones). `set` is
yours (flip the state your layer's `visible()` reads); main redraws. The hash key `layers` lists the switches that are on
(`#layers=roads,rail,hubs`, `layers=none`) and is written only while some switch differs from its default; switches
added after load are set from it, and ids whose extension has not loaded yet stay in the URL. `menu: false` keeps the
switch and its `layers=` entry but leaves it out of the Map menu and its count (the motion layers: the Animations panel
lists them). Main emits `"maptoggle"` after any switch changes. `app.ui.mapToggles()` -> `[{id, label, icon, menu, on}]`. `app.ui.setMapToggle(id, on) -> bool` switches one from code exactly as the menu would (redraw,
hash), e.g. an advisor's "show roads, rail and forts" button; false if no toggle has that id (yet).

**URL.** Core keys: `lens`, `city` (cities.json `id`), `state`, `at`, plus extension
keys (`advisor`, `layers`, ...).
* `#state=` accepts the province code (`PH07022`), its abbr (`CEB`) or its name; a link keeps the form it was opened
  with.
* `at=x,y,z`: `x`, `y` = the map-km point at the centre of the screen (rounded), and `z` = **log2(camera scale /
  home-fit scale)**, the zoom relative to the "whole country fits" view: `0` = home framing, `1` = twice as close,
  negative = zoomed out past it. It is relative so a link frames the same area on any screen size; it is *not* the
  absolute scale (css px per km) that `app.flyTo(x, y, scale)` and `camera.scale` use. Convert with
  `scale = fitScale x 2^z`. `at` is written only once the user (or an extension) has moved the camera.
* When the hash is written: during a fly-to the link names the **destination** right away (within one 350 ms debounce
  of the flight starting); after a pan or wheel zoom it catches up 350 ms after the camera settles; `app.setMode`
  writes it on the next task. Lens, selection and mode changes push a history entry (Back undoes them); camera moves
  replace the current one. `app.hash.flush()` writes immediately (Share calls it before copying).

**Optional state and debug handles** (not data contracts; don't rely on them from other extensions without asking):
* `state.cityBadges`: an optional `Map<city id, {label, color: "#rrggbb"}>` that `render/banners.js` reads to draw a
  city-type tab on banners that show their yield row. No extension fills it in this build; absent = no tabs.
* `app.mapArt = {model, on, layers}`: added by `ext/layers` for debugging. `model` holds `installations`, `ports`,
  `airports`, `wonders`, each item `{data (the json row), cell, x, y}`. The layers' hit items have the shape
  `{kind: "fort"|"range"|"port"|"airport"|"wonder"|"route", data}` (route items: `data.route` with `a`/`b`). In this
  build only `airports` has items: there is no military.json, wonders.json or trade.json, and infrastructure.json
  `ports` is empty.

**Who reads which fields.** The advisors (`web/js/ext/advisors/core/data.js`) read states.json, every lens whose
`level` is "province" or "region", the counties.json `fields` and columns, and cities.json `population`. Update
`web/js/ext/advisors` when renaming a field in those files.

**Lenses.** Legend ticks print numbers only (plus short units: %, the peso sign, min, /km2); a longer `unit` is printed once under
the ticks, so keep `unit` a plain phrase ("adherents per 100 residents"), not part of the number. `lens.note` is shown in the legend; `format: "category"` lenses get a swatch legend (see lenses.json).
