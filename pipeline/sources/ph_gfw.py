"""Global Forest Watch country statistics for the Philippines: tree cover loss 2001-2025 by city and municipality
(GADM level 2), from the Hansen / UMD Global Forest Change data, at the 30% canopy threshold. Rows keep GADM's
province and municipality names; build/units.py matches them to the boundary file."""

from __future__ import annotations

from ..core.source import Source, SourceInfo
from ._xlsx import read_xlsx

URL = "https://gfw2-data.s3.amazonaws.com/country-pages/country_stats/download/2025/PHL.xlsx"
FILE = "2025/PHL.xlsx"
THRESHOLD = 30
SHEET = "Subnational 2 tree cover loss"


class PhGfw(Source):
    info = SourceInfo(
        id="ph_gfw",
        title="Global Forest Watch: tree cover loss in the Philippines by city and municipality, 2001-2025",
        publisher="World Resources Institute (Global Forest Watch), from Hansen et al. / University of Maryland "
        "Global Forest Change v1.13",
        homepage="https://www.globalforestwatch.org/dashboards/country/PHL/",
        license="CC BY 4.0. Hansen, M. C. et al. (2013), High-Resolution Global Maps of 21st-Century Forest Cover "
        "Change, Science 342: 850-853",
        description="Hectares of tree cover lost each year from 2001 to 2025 in each city and municipality "
        "(GADM boundaries; tree cover = canopy of 30% or more in 2000), and the tree cover of 2000. Loss counts any removal of "
        "tree canopy, including the harvest of plantations.",
        used_for=["Tree cover loss lens (cities and municipalities)"],
    )

    def fetch(self, force=False):
        self.download(URL, FILE, force=force, expect_binary=True)

    def process(self):
        rows = read_xlsx(self.raw_dir / FILE, SHEET)
        head = rows[0]
        col = {k: j for j, k in enumerate(head)}
        years = [int(k.rsplit("_", 1)[1]) for k in head if str(k).startswith("tc_loss_ha_")]
        out = []
        for r in rows[1:]:
            if len(r) < len(head) or r[col["threshold"]] != THRESHOLD:
                continue
            loss = {y: r[col[f"tc_loss_ha_{y}"]] for y in years}
            out.append({"province": str(r[col["subnational1"]]), "name": str(r[col["subnational2"]]),
                        "extent_2000_ha": r[col["extent_2000_ha"]], "area_ha": r[col["area_ha"]],
                        "loss_ha": {str(y): v for y, v in loss.items()}})
        print(f"    {len(out)} municipalities, loss {years[0]}-{years[-1]} at {THRESHOLD}% canopy")
        return {"vintage": f"GFW country statistics 2025 (Hansen GFC v1.13, {years[0]}-{years[-1]})", "_files": [FILE],
                "threshold": THRESHOLD, "years": [years[0], years[-1]], "rows": out}
