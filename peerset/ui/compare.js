"use strict";
const el = (id) => document.getElementById(id);
const node = (tag, text) => {
  const e = document.createElement(tag);
  e.textContent = text;
  return e;
};
const format = (n) =>
  Number.isFinite(n)
    ? n.toLocaleString(PeerUI.locale, { maximumFractionDigits: 2 })
    : "—";
const ratio = (n) => (Number.isFinite(n) ? format(n) + "×" : "—");
const percent = (n) =>
  Number.isFinite(n) ? (n > 0 ? "+" : "") + format(n) + "%" : "—";
const when = (iso) =>
  iso ? iso.slice(0, 16).replace("T", " ") + " UTC" : "Unavailable";
const source = (c) => {
  const a = node("a", c.symbol + " ↗");
  a.href = c.source;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
};
let displayed = null;
let overview = null;
function menuLink(href, className) {
  const a = document.createElement("a");
  a.href = href;
  a.className = className;
  return a;
}
function renderMenu(data) {
  const sectors = el("desk-sectors"),
    recent = el("desk-recent"),
    wire = el("desk-wire");
  sectors.replaceChildren();
  recent.replaceChildren();
  wire.replaceChildren();
  for (const s of data.sectors) {
    const a = menuLink((window.PeerWeb ? "sector.html" : "/") + "?sector=" + encodeURIComponent(s.id), "sector-tile");
    const top = node("div", "");
    top.className = "tile-head";
    const arrow = node("span", "↗");
    arrow.setAttribute("aria-hidden", "true");
    top.append(node("h3", s.name), arrow);
    const tickers = node("div", "");
    tickers.className = "ticker-list";
    for (const t of s.tickers) tickers.append(node("span", t));
    const stats = node("div", "");
    stats.className = "tile-stats";
    const value = node("b", percent(s.median));
    value.className = s.median > 0 ? "pos" : s.median < 0 ? "neg" : "";
    stats.append(value, node("span", "Median session return"));
    const date = node(
      "small",
      s.close
        ? s.close + " · " + s.priced + " / " + s.tickers.length + " priced"
        : "Open watchlist to fetch prices.",
    );
    a.append(top, tickers, stats, date);
    sectors.append(a);
  }
  for (const r of data.recent) {
    const a = menuLink(
      "?id=" + encodeURIComponent(r.id) + "&ticker=" + encodeURIComponent(r.symbol),
      "history-line",
    );
    const issuer = node("div", "");
    issuer.append(
      node("b", r.name),
      node("small", r.symbol + " · " + when(r.checked)),
    );
    const valuation = node("div", "");
    valuation.className = "history-value";
    valuation.append(
      node(
        "b",
        Number.isFinite(r.implied)
          ? PeerUI.text("Implied price") +
              " · " +
              format(r.implied) +
              " " +
              r.currency
          : "—",
      ),
      node(
        "small",
        r.metric
          ? PeerUI.text(r.metric) + " · " + ratio(r.median)
          : "Unavailable",
      ),
    );
    a.append(issuer, valuation);
    recent.append(a);
  }
  if (!data.recent.length)
    recent.append(
      node("p", "Run a comparison above to save your first valuation."),
    );
  for (const f of data.filings) {
    const row = node("div", "");
    row.className = "wireitem";
    const a = menuLink(f.url, "");
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = "Form " + f.form + " ↗";
    row.append(node("b", f.ticker), a, node("time", f.date));
    wire.append(row);
  }
  if (!data.filings.length)
    wire.append(node("p", "Refresh a watchlist to see its filings here."));
  PeerUI.translate(el("desk-menu"));
}
async function showMenu() {
  el("desk-menu").hidden = false;
  if (overview) {
    renderMenu(overview);
    return;
  }
  try {
    const response = window.PeerWeb ? await PeerWeb.desk() : await fetch("/api/desk");
    if (!response.ok) throw Error("unavailable");
    overview = await response.json();
    renderMenu(overview);
  } catch {
    for (const id of ["desk-recent", "desk-wire"])
      el(id).textContent = "Saved data is temporarily unavailable.";
    PeerUI.translate(el("desk-menu"));
  }
}
function reportView() {
  if (!displayed) return;
  let fragment;
  try { fragment = decodeURIComponent(location.hash.slice(1)); } catch { fragment = ""; }
  const view = ["peers", "sensitivity"].includes(fragment) ? fragment : "overview";
  for (const link of el("report-nav").querySelectorAll("a")) {
    const id = link.hash.slice(1);
    el(id).hidden = view !== id;
    if (view === id) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  const choices = el("company-choice");
  const symbol = fragment.startsWith("plan-") ? fragment.slice(5) : displayed.issuer.symbol;
  choices.value = Array.from(choices.options).some(option => option.value === symbol) ? symbol : displayed.issuer.symbol;
  if (view === "overview") PeerTechnicals.show(displayed, choices.value);
}
function navigate(hash) {
  if (location.hash !== hash) history.pushState(null, "", hash);
  reportView();
}
el("company-choice").onchange = event => navigate("#plan-" + encodeURIComponent(event.target.value));
el("content").addEventListener("click", event => {
  const link = event.target.closest("#report-nav a, .summary-shortcut");
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  navigate(link.hash);
  if (link.classList.contains("summary-shortcut")) {
    el("company-choice").focus();
    el("report-nav").scrollIntoView({block:"start"});
  }
});
window.addEventListener("popstate", () => {
  if (displayed && new URLSearchParams(location.search).get("id") !== displayed.id) location.reload();
  else reportView();
});
window.addEventListener("hashchange", reportView);
el("change-stock").onclick = () => {
  const form = el("lookup");
  form.hidden = !form.hidden;
  el("change-stock").setAttribute("aria-expanded", String(!form.hidden));
  if (!form.hidden) { el("ticker").focus(); el("ticker").select(); }
};
function render(r, hash = location.hash) {
  const changed = displayed !== r;
  displayed = r;
  el("desk-menu").hidden = true;
  const firm = r.issuer,
    unit = firm.currency || "",
    base = r.scenarios[0];
  el("heading").textContent = firm.name;
  el("subtitle").textContent = firm.symbol + " · " + firm.industry;
  el("status").textContent =
    "Retrieved " +
    when(r.checked) +
    ". Listing quotes may have different timestamps.";
  el("quote").textContent = format(firm.price) + " " + unit;
  el("count").textContent = r.peers.length + " / 4";
  el("median").textContent = ratio(base?.median);
  el("implied").textContent = base ? format(base.price) + " " + unit : "—";
  el("basis").textContent = base
    ? r.metric +
      " · " +
      base.n +
      " positive peer multiples. Implied price uses the issuer’s quote currency."
    : r.note;
  el("rows").replaceChildren();
  el("reasons").replaceChildren();
  el("scenarios").replaceChildren();
  for (const c of [firm, ...r.peers]) {
    const tr = document.createElement("tr"),
      td = document.createElement("td");
    td.append(source(c), node("small", c.name));
    const summaryLink = node("a", "Buy / sell levels");
    summaryLink.className = "summary-shortcut";
    summaryLink.href = "#plan-" + encodeURIComponent(c.symbol);
    td.append(summaryLink);
    tr.append(td);
    const price = node("td", format(c.price) + " " + (c.currency || ""));
    price.append(node("small", when(c.quoted_at)));
    tr.append(price);
    for (const value of [
      ratio(c.cap / firm.cap),
      ratio(c.multiples.price_earnings_ttm),
      ratio(c.multiples.price_sales_current),
      ratio(c.multiples.price_book_fq),
      percent(c.growth),
    ])
      tr.append(node("td", value));
    el("rows").append(tr);
    if (c !== firm) {
      const p = node("p", "");
      p.append(node("b", c.ticker + " · "), document.createTextNode(c.reason));
      el("reasons").append(p);
    }
  }
  el("weak").textContent = r.weakest
    ? r.weakest + " is the lowest-ranked selected match."
    : "No qualifying peers.";
  const maxMove = Math.max(0, ...r.scenarios.map(s => Math.abs(s.change_pct || 0)));
  for (const s of r.scenarios) {
    const row = node("div", "");
    row.className = "vrow";
    row.append(
      node("span", s.exclude ? "Ex " + s.exclude : "All selected peers"),
      node(
        "strong",
        s.price === null
          ? "—"
          : format(s.price) +
              " " +
              unit +
              (s.exclude ? " · " + percent(s.change_pct) : ""),
      ),
    );
    if (maxMove && s.exclude && Number.isFinite(s.change_pct)) {
      const svgNS = "http://www.w3.org/2000/svg";
      const bar = document.createElementNS(svgNS, "svg");
      bar.setAttribute("viewBox","0 0 120 12");
      bar.setAttribute("aria-hidden","true");
      bar.classList.add("scenario-bar");
      const width = Math.abs(s.change_pct) / maxMove * 58;
      const fill = document.createElementNS(svgNS, "rect");
      fill.setAttribute("x",s.change_pct < 0 ? 60-width : 60);
      fill.setAttribute("y",3);
      fill.setAttribute("width",width);
      fill.setAttribute("height",6);
      fill.setAttribute("rx",2);
      fill.classList.add(s.change_pct < 0 ? "fall" : "rise");
      const zero = document.createElementNS(svgNS, "path");
      zero.setAttribute("d","M60 0v12");
      bar.append(fill,zero);
      row.insertBefore(bar,row.lastChild);
    }
    el("scenarios").append(row);
  }
  el("limits").textContent = [...r.cautions, !base ? r.note : ""]
    .filter(Boolean)
    .map(PeerUI.text)
    .join(" ");
  if (window.PeerWeb) PeerWeb.bindExport(el("export"), r);
  else el("export").href = "/api/comparison/export?id=" + encodeURIComponent(r.id);
  el("content").hidden = false;
  el("ticker").value = firm.symbol;
  if (changed) {
    el("report-actions").hidden = false;
    el("change-stock").setAttribute("aria-expanded","false");
    el("lookup").hidden = true;
    el("company-choice").replaceChildren(...[firm,...r.peers].map(c => new Option(c.ticker + " · " + c.name, c.symbol)));
  }
  history.replaceState(null, "", "?id=" + encodeURIComponent(r.id) + (window.PeerWeb ? "&ticker=" + encodeURIComponent(firm.symbol) : "") + hash);
  reportView();
  PeerUI.translate();
}
async function lookup(ticker, id, hash = "") {
  displayed = null;
  el("report-actions").hidden = true;
  el("lookup").hidden = false;
  el("desk-menu").hidden = true;
  el("go").disabled = true;
  el("choices").replaceChildren();
  el("content").hidden = true;
  el("heading").textContent = ticker || "Stock comparison";
  el("subtitle").textContent = "";
  el("status").textContent = id
    ? "Opening saved comparison…"
    : "Finding the issuer, ranking peers and comparing market data…";
  PeerUI.translate();
  try {
    const url = id
      ? "/api/comparison?id=" + encodeURIComponent(id)
      : "/api/compare?ticker=" + encodeURIComponent(ticker);
    const response = window.PeerWeb ? await PeerWeb.comparison(ticker, id) : await fetch(
      url,
      id ? {} : { method: "POST", headers: { "X-PeerSet": "dashboard" } },
    );
    const data = await response.json();
    if (!response.ok) {
      for (const c of data.choices || []) {
        const a = node("a", c.symbol + " · " + c.name);
        a.href = "?ticker=" + encodeURIComponent(c.symbol);
        el("choices").append(a);
      }
      throw Error(data.error || "Lookup failed.");
    }
    render(data, hash);
  } catch (e) {
    el("status").textContent = e.message;
    showMenu();
  } finally {
    el("go").disabled = false;
    PeerUI.translate();
  }
}
el("lookup").onsubmit = (e) => {
  e.preventDefault();
  if (!el("go").disabled) lookup(el("ticker").value.trim(), null);
};
const args = new URLSearchParams(location.search);
document.addEventListener("peerset:language", () => {
  if (overview && !el("desk-menu").hidden) renderMenu(overview);
  if (displayed) {
    const draft = el("ticker").value;
    render(displayed);
    el("ticker").value = draft;
  }
});
if (args.has("id") || args.has("ticker")) {
  el("ticker").value = args.get("ticker") || "";
  lookup(el("ticker").value, args.get("id"), location.hash);
} else showMenu();
