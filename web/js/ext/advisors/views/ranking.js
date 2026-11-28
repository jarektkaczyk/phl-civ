// A ranking advisor: national tiles, a map picker over its lenses, and for each measure the leading and trailing
// provinces as linked bar lists. Each advisor that uses it passes a spec (index.js ADVISORS[].spec):
//   {tiles: [{label, value(nat, data), sub}], measures: [{key, lens, title, note, fmt, asc?, diverging?}], sources}
import { esc, fin } from "../core/util.js";
import { fmtValue } from "../core/fmt.js";
import { barList } from "../core/charts.js";
import { section, tiles, segmented, mapPicker, sourcesHtml, topBy } from "../core/view.js";
import { rowsHighlight } from "../core/data.js";
import { frameBox } from "../core/frame.js";

// A measure published per region ranks the regions once (one row per region, outlining its provinces), not each
// province with its region's value.
function regionRows(lv) {
  const by = new Map();
  for (const r of lv.rows) {
    const name = r.v.region;
    if (!name) continue;
    if (!by.has(name)) by.set(name, { key: `region:${name}`, name, v: r.v, members: [] });
    by.get(name).members.push(r);
  }
  return [...by.values()];
}
import { t } from "../../../i18n.js";

export function makeRanking(spec) {
  return {
    mount(ctx) {
      const { app, data, el, link } = ctx;
      const lv = data.levels[spec.level || "states"];
      const nat = data.nat;
      const measures = spec.measures.filter((m) => lv.field(m.key) && lv.rows.some((r) => fin(r.v[m.key])));
      if (spec.tiles?.length) {
        el.insertAdjacentHTML("beforeend", tiles(spec.tiles.map((x) => ({ label: x.label, value: x.value(nat, data), sub: x.sub || "", color: x.color }))));
      }
      const hasLens = (id) => !!app.lensById?.get(id);
      const lensMeasures = measures.filter((m) => m.lens && hasLens(m.lens));
      if (lensMeasures.length) {
        const mapRow = document.createElement("div");
        mapRow.className = "adv-sec adv-mapsec";
        el.appendChild(mapRow);
        mapPicker(ctx, mapRow, {
          value: lensMeasures[0].lens,
          options: [
            ...lensMeasures.map((m) => ({ value: m.lens, label: m.short || lv.field(m.key).label, lens: () => m.lens })),
            { value: "terrain", label: t("Terrain"), lens: () => null },
          ],
        });
      }
      for (const m of measures) {
        const f = lv.field(m.key);
        const fmt = (v) => (m.fmt ? m.fmt(v) : fmtValue(f.format, v, f.unit));
        const body = section(el, { title: m.title || f.label, note: esc(m.note || f.description || "") });
        const host = document.createElement("div");
        let dir = "top";
        const pool = m.byRegion ? regionRows(lv) : lv.rows;
        const draw = () => {
          host.innerHTML = "";
          const asc = dir === "bottom" ? !m.asc : !!m.asc;
          const list = topBy(pool, (r) => r.v[m.key], { n: m.n || 8, asc });
          const max = Math.max(...pool.map((r) => Math.abs(r.v[m.key] ?? 0)));
          barList(host, {
            rows: list.map((x) => ({ key: x.r.key, label: x.r.name, sub: lv.id === "states" ? "" : x.r.sub || "", value: x.v, text: fmt(x.v), row: x.r,
              tone: m.diverging ? (x.v >= 0 ? "good" : "bad") : undefined })),
            max, diverging: !!m.diverging,
            onHover: (r) => link.hover(r ? rowsHighlight(lv, r.row.members || [r.row], r.row.members ? { label: r.row.name } : {}) : null),
            onClick: (r) => {
              if (!r) return;
              if (!r.row.members) return lv.focus(r.row);
              const cells = r.row.members.flatMap((x) => lv.cellsOf(x));
              const g = app.w.grid;
              let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
              for (const c of cells) { const x = g.cx(c), y = g.cy(c); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
              if (cells.length) frameBox(app, { x0: x0 - g.R, y0: y0 - g.R, x1: x1 + g.R, y1: y1 + g.R });
            },
          });
        };
        segmented(body, {
          label: t("Show"), value: dir,
          options: [{ value: "top", label: m.topLabel || t("Highest") }, { value: "bottom", label: m.bottomLabel || t("Lowest") }],
          onChange: (v) => { dir = v; draw(); },
        });
        body.appendChild(host);
        draw();
      }
      const srcs = [...new Set(measures.map((m) => lv.field(m.key).source).filter(Boolean))];
      el.insertAdjacentHTML("beforeend", sourcesHtml(data, srcs, spec.caveats || []));
      return {};
    },
  };
}
