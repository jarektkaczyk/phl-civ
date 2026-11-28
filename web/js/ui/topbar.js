import { esc } from "../format.js";
import { icon, glyph } from "./icon.js";
import { statDefs, fmtStat } from "./yieldReport.js";
import { t, langHref, num, LANG } from "../i18n.js";

// Phones: the same figure with the letter units K, M, B, T (the Filipino words do not fit the bar).
function tinyValue(d, v) {
  if (LANG !== "fil" || !Number.isFinite(v)) return null;
  const a = Math.abs(v);
  const [base, unit] = a >= 1e12 ? [1e12, "T"] : a >= 1e9 ? [1e9, "B"] : a >= 1e6 ? [1e6, "M"] : a >= 1e3 ? [1e3, "K"] : [1, ""];
  const text = num(v / base, a / base >= 100 || base === 1 ? 0 : 1) + unit;
  return d.unit === "php" ? "\u20b1" + text : text;
}

// The national stats are buttons: each opens its report (ui/yieldReport.js, wired in main.js).
export function renderTopbar(nation) {
  const items = statDefs(nation).map((d) => {
    const ic = d.yield ? glyph(d.yield, 17) : icon(d.iconId, d.emoji, { size: 17 });
    const value = fmtStat(d, d.value);
    const tiny = tinyValue(d, d.value);
    const tip = t("{name}: {description} Click for the report.", { name: d.name, description: d.description });
    return `<button type="button" class="yield" data-report="${esc(d.key)}" aria-expanded="false" aria-haspopup="dialog" aria-controls="yield-report"
      title="${esc(tip)}" aria-label="${esc(t("{name}: {value}. Open the report", { name: d.name, value }))}">
      <span class="ico" style="color:${esc(d.color)}">${ic}</span><span style="color:${esc(d.color)}"${tiny ? ' class="yv-long"' : ""}>${esc(value)}</span>${tiny ? `<span class="yv-short" style="color:${esc(d.color)}">${esc(tiny)}</span>` : ""}<span class="caret" aria-hidden="true"></span></button>`;
  });
  const el = document.getElementById("yields");
  el.innerHTML = items.join("");
  // When the bar is too narrow for every yield, the row scrolls on its own (search and buttons always fit);
  // a fade on the right edge shows there is more.
  const check = () => el.classList.toggle("clipped", el.scrollWidth > el.clientWidth + 1);
  if (typeof ResizeObserver === "function") new ResizeObserver(check).observe(el);
  check();
  watchBarOverflow(document.getElementById("topbar"));
  document.getElementById("turn").innerHTML = ""; // a data map, not a game: no turn counter
}

// Phones scroll the whole bar sideways. Mark which ends have more to show (.more-l / .more-r) so CSS can fade
// them: without a cue the yields look cut off after the second or third value.
function watchBarOverflow(bar) {
  if (!bar || bar.dataset.overflowWatch) return;
  bar.dataset.overflowWatch = "1";
  let raf = 0;
  const update = () => {
    raf = 0;
    const max = bar.scrollWidth - bar.clientWidth;
    bar.classList.toggle("more-l", max > 1 && bar.scrollLeft > 1);
    bar.classList.toggle("more-r", max > 1 && bar.scrollLeft < max - 1);
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(update); };
  bar.addEventListener("scroll", queue, { passive: true });
  addEventListener("resize", queue);
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(queue);
    ro.observe(bar);
    for (const child of bar.children) ro.observe(child);
  }
  // Extensions add top-bar buttons later.
  if (typeof MutationObserver === "function") new MutationObserver(queue).observe(bar, { childList: true, subtree: true });
  queue();
}

// The EN | FIL links: each points at the same view (path and hash) in its language. The app rewrites the hash with
// history.replaceState, which fires no event, so the hrefs are also refreshed just before a link is used.
export function initLangSwitch(nav = document.getElementById("lang-switch")) {
  if (!nav || nav.dataset.wired) return;
  nav.dataset.wired = "1";
  const links = [...nav.querySelectorAll("a[data-lang]")];
  const sync = () => {
    for (const a of links) a.setAttribute("href", langHref(a.dataset.lang));
  };
  for (const a of links) {
    for (const ev of ["pointerdown", "focus", "mouseenter"]) a.addEventListener(ev, sync);
  }
  addEventListener("hashchange", sync);
  sync();
}
