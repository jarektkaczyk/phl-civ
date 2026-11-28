import { css } from "../color.js";
import { esc } from "../format.js";
import { t } from "../i18n.js";
import { isCapital } from "../world.js";
import { pct } from "../format.js";
import { num } from "../i18n.js";
import { popLine, growthSpan, statRow, showPanel, hidePanel } from "./infoPanel.js";

/**
 * ctx: {w, nation, onClose, onPedia, onState(stateIndex)}
 */
export function openCityPanel(city, ctx) {
  const { w, nation } = ctx;
  const n = nation.nation;
  const owner = city.cell != null ? w.raw.owner[city.cell] : -1;
  const col = css(w.stateColor[owner] || [190, 190, 190]);

  // The city's states as links to their state panels.
  const states = (city.states || [])
    .map((abbr) => ({ abbr, i: w.raw.states.findIndex((s) => s.abbr === abbr) }))
    .map(({ abbr, i }) => (i >= 0 && ctx.onState
      ? `<button class="chip" data-state="${i}" title="${esc(t("Open {name}", { name: w.raw.states[i].name }))}">${esc(w.raw.states[i].name)}</button>`
      : `<span class="chip">${esc(abbr)}</span>`))
    .join("");

  // The town's whole city or municipality (counties.json, once loaded): change since 2020, area, density, urban share.
  const lgu = city.scope === "city" ? city : ctx.lgu?.(city.id) || null; // the capital carries its own sums
  const growth = growthSpan(Number.isFinite(lgu?.growth) ? { growth: lgu.growth, growth_years: [2020, 2024] } : city, n);
  const rows = lgu ? [
    lgu.area_km2 != null ? statRow("terrain", "\u{1f5fa}\ufe0f", t("Land area"), lgu.area_km2, null, (x) => `${num(x, x < 100 ? 1 : 0)} km\u00b2`, null) : "",
    lgu.density != null ? statRow("l-people", "\u{1f465}", t("Population density"), lgu.density, n.density, (x) => (x == null ? "\u2013" : `${num(x, 0)} /km\u00b2`), null) : "",
    lgu.urban != null ? statRow("l-developed", "\u{1f3d9}\ufe0f", t("Urban population"), lgu.urban, n.urban, (x) => pct(x, 0), null) : "",
  ].join("") : "";

  showPanel({
    kind: "city",
    stripe: col,
    title: city.name,
    kindLabel: isCapital(city) ? t("Capital") : city.centre ? t("Provincial capital") : city.population_basis === "municipality" ? t("Municipality") : t("City"),
    titleHtml: `${isCapital(city) ? `<span class="cap" title="${esc(t("Capital of the Philippines"))}">\u2605</span> ` : ""}${esc(city.name)}`,
    sub: states ? `<div class="chips">${states}</div>` : esc(city.full || ""), // the province chip opens the province
    headExtra: popLine(city, growth),
    sections: [rows && { title: city.population_basis === "municipality" ? t("The municipality") : t("The city"), html: rows }],
    foot: "",
    onClose: ctx.onClose,
    onPedia: ctx.onPedia,
    wire(panel) {
      panel.querySelectorAll("[data-state]").forEach((b) => (b.onclick = () => ctx.onState(+b.dataset.state)));
    },
  });
}

export const closeCityPanel = hidePanel;
