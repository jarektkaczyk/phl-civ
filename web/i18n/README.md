# Filipino catalogue

`fil.json` maps each English source string (exact, as the code or the data file writes it) to its Filipino text. The browser (`web/js/i18n.js`) reads it, and `pipeline/build/pages.py` uses it to make `web/fil/index.html` from `web/index.html`. `uv run python scripts/i18n-extract.py` lists the strings that have no Filipino entry; `uv run python -m pipeline check` fails while any is missing.

## Rules

1. Use the glossary words below every time. Write them in the case the sentence needs.
2. Write plain modern Filipino. Keep English loanwords that Filipino readers use (GDP, internet).
3. Place names stay in the PSA official spelling, the same as on the English page ("City of Manila", "Quezon City").
4. Numbers use a comma for thousands and a dot for decimals, as in English.
5. A plural key is keyed by its English "other" form and has one Filipino string.
6. A memorial site or a place of worship gets neutral words, never game language.

## Glossary (binding)

| English | Filipino | Notes |
|---|---|---|
| Lenses | Mga lente | |
| Advisors | Mga tagapayo | |
| Almanac | Almanac | Sources and method pages |
| Region | Rehiyon | |
| Province | Lalawigan | |
| City | Lungsod | |
| Municipality | Bayan | |
| Cities and municipalities | Mga lungsod at bayan | |
| Town | Bayan | Same word as municipality |
| Gold (GDP) | Ginto | The GDP figure in the top bar |
| Palay | Palay | |
| Economy | Ekonomiya | Advisor |
| Population | Populasyon | Advisor |
| Farm and sea | Sakahan at dagat | Advisor |
| Home and water | Tahanan at tubig | Advisor |
| Vehicles | Mga sasakyan | Advisor |
| Land | Lupa | Advisor |
| Animations | Mga animasyon | |
| Share (button) | Ibahagi | |
| Search | Maghanap | |
| people | tao | |

## Add a string

1. Add the English text as a key in `fil.json`, in alphabetical order.
2. Write the Filipino text as the value, in UTF-8.
3. Run `uv run python -m pipeline build --deps pages` when the string is in `web/index.html`.
4. Run `uv run python -m pipeline check`.
