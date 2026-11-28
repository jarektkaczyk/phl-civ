# phl-civ: The Philippines, the Civ way

**Live map:** [English](https://softonsofa.com/phl-civ/) | [Filipino](https://softonsofa.com/phl-civ/fil/)

![The Philippines, the Civ way: painted hex terrain, the islands from Batanes to Tawi-Tawi, provinces and city banners](docs/images/hero.jpg)

A visualizer (not a game) that draws the **real** Philippines, the Civ way. Hex terrain comes from elevation and land-cover data. City banners carry the 2024 census population. Roads, railways, airports, ports and typhoon tracks sit on the tiles. Every number traces back to a public source in the in-app **Almanac**. The page is in English and Filipino (`/fil/`).

## What is on the map

- **The map.** 6,897 land hexes of 4 km: Luzon, the Visayas, Mindanao, Palawan and the small islands, with today's OpenStreetMap coastline (Manila Bay reclamation, ports and islands drawn as vectors at close zoom).
- **Provinces and towns.** 82 provinces plus Metro Manila in 18 regions, 1,642 cities and municipalities, and 266 towns and cities with their 2024 census population.
- **Lenses.** 34 lenses in seven groups: people (density, growth 2020-2024, urban share, household size, age), prosperity (GDP per person, GDP growth, poverty and its change), farm and sea (farm and fishery output, palay, corn), home and water (piped water, refilling stations, toilets, walls and roofs), vehicles (registered vehicles, motorcycles, electric and hybrid vehicles), climate and hazards (rainfall, typhoons, earthquakes, night lights) and land (tree cover and its loss, farmland, built-up).
- **Layers.** 564 km of expressways, 8,973 km of national primary roads, 613 km of railways, 45 airports, and airports and seaports as areas at close zoom.
- **Animations.** Typhoon tracks year by year since 1981 and night lights from 2014 to 2024.
- **Advisors.** Plain-role advisors (economy, population, farm and sea, home and water, vehicles, land) and the Explorer, which turns any column into a table and a chart linked to the map.

## Quick start

You need [uv](https://docs.astral.sh/uv/) (Python 3.11+). Nothing else.

```bash
uv run python -m pipeline serve --port 5984        # http://127.0.0.1:5984/ (English) and /fil/ (Filipino)
```

The built data (`web/data/`) is included. `web/` is a static site: plain ES modules and Canvas 2D, no framework, no build step.

To rebuild the data from the publishers:

```bash
uv run python -m pipeline all                      # download (cached in data/raw/), process, build, check
uv run python -m unittest discover -s tests
```

The pipeline is standard-library Python. Sources live in `pipeline/sources/`, builders in `pipeline/build/`, and the shape of every data file in `docs/DATA_CONTRACTS.md`. The Filipino texts are in `web/i18n/fil.json`; `scripts/i18n-extract.py` lists the strings that still need a translation.

## Data sources

20 public sources, none needing an account or an API key. The Almanac (Sources page) and `web/data/sources.json` give each one's publisher, licence, vintage and files. Main publishers:

| Publisher | Used for |
|---|---|
| Philippine Statistics Authority (PSA OpenSTAT) | Census 2024 population, poverty, provincial GDP, crops, registered vehicles (LTO), airport passengers |
| PSA census 2020 tables on HDX | Water, toilets, walls and roofs per city and municipality |
| OCHA (HDX COD-AB) | Province, city and municipality outlines |
| OpenStreetMap contributors (Geofabrik, osmdata) | Coast, roads, railways, airports and ports |
| European Commission JRC (GHSL), WorldPop | Urban centres, population grid |
| ESA WorldCover, Copernicus Global Land Service, NOAA ETOPO 2022, HydroSHEDS, Natural Earth | Land cover, relief, rivers |
| NOAA IBTrACS, USGS, CHIRPS, Global Forest Watch, VIIRS night lights | Typhoons, earthquakes, rainfall, tree cover loss, night lights |
| OurAirports | Airports |

## Reading the map honestly

- **Positions are schematic.** Each hex shows the place it covers.
- **Missing data stays missing.** It is null, never 0.
- **Selections are rules.** Roads, airports and ports are picked by rules published in the data files and shown in the app.

## Licence and credits

A fork of pol-civ by Jarek Tkaczyk (https://softonsofa.com/pol-civ/), itself a fork of usaciv by Andrej Karpathy (MIT).

The code is MIT-licensed (see [LICENSE](LICENSE)). The licence covers the code only. The data belong to their publishers and are used under their terms, listed per source in the Almanac: OpenStreetMap data (c) OpenStreetMap contributors under the ODbL, so the derived coast, road, rail, airport and port data in `web/data/` stay under the ODbL; PSA figures are reused with the source named; HDX tables, ESA WorldCover, GHSL, WorldPop, Global Forest Watch and the VIIRS series are CC BY 4.0; the COD-AB outlines are CC BY-IGO.
