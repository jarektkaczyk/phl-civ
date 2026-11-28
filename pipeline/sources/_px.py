"""A small reader for PC-Axis (.px) files, the format the PSA OpenSTAT PXWeb API returns with `"format": "px"`.

Only what the map needs: the title, the variables (stub first, then heading) with their value texts, and the data
cells in file order (the last heading variable varies fastest). Missing cells ("..", "...", "-", quoted dots) are
None.
"""

from __future__ import annotations

import re
from itertools import product

_KEY = re.compile(r'([A-Z-]+)(?:\[[^\]]*\])?(?:\("([^"]*)"\))?=', re.S)


def _strings(s: str) -> list[str]:
    return [m.replace('""', '"') for m in re.findall(r'"((?:[^"]|"")*)"', s)]


def parse_px(raw: bytes) -> dict:
    head = raw[:400].decode("latin-1")
    m = re.search(r'CODEPAGE="([^"]+)"', head)
    text = raw.decode(m.group(1) if m else "latin-1", "replace")
    meta_part, _, data_part = text.partition("DATA=")
    keys: dict[tuple[str, str | None], str] = {}
    for stmt in meta_part.split(";"):
        stmt = stmt.strip()
        k = _KEY.match(stmt)
        if not k:
            continue
        keys[(k.group(1), k.group(2))] = stmt[k.end():].strip()
    stub = _strings(keys.get(("STUB", None), ""))
    heading = _strings(keys.get(("HEADING", None), ""))
    variables = [{"name": v, "values": [s.strip() for s in _strings(keys[("VALUES", v)])]} for v in stub + heading]
    cells = []
    for tok in re.findall(r'"[^"]*"|[^\s;"]+', data_part.split(";")[0]):
        tok = tok.strip('"')
        try:
            cells.append(float(tok))
        except ValueError:
            cells.append(None)
    size = 1
    for v in variables:
        size *= len(v["values"])
    if len(cells) != size:
        raise ValueError(f"PX data has {len(cells)} cells, the variables give {size}")
    title = _strings(keys.get(("TITLE", None), '""'))
    return {"title": title[0] if title else "", "variables": variables, "values": cells,
            "source": " ".join(_strings(keys.get(("SOURCE", None), '""'))),
            "notes": " ".join(_strings(keys.get(("NOTE", None), '""')))}


def cells(cube: dict):
    """Yield (tuple of value texts, value) for every cell of a parsed cube, in file order."""
    names = [v["values"] for v in cube["variables"]]
    yield from zip(product(*names), cube["values"])
