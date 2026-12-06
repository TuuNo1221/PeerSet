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
  const recent = el("desk-recent"),
    wire = el("desk-wire");
  recent.replaceChildren();
  wire.replaceChildren();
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
    wire.append(node("p", "No recent filings available."));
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
function renderEditor(r) {
  const action = el("peer-action"), choice = el("peer-choice");
  const symbols = r.peers.map(p => p.symbol);
  const alternatives = (r.pool || []).filter(p => !symbols.includes(p.symbol));
  const edited = !!r.original_symbols && symbols.join() !== r.original_symbols.join();
  const option = (label, value) => new Option(label, value);
  action.replaceChildren(...r.peers.map(p => option(PeerUI.text("Swap {0}").replace("{0}", p.symbol), p.symbol)));
  if (symbols.length < 5) action.add(option(PeerUI.text("Add one peer"), "+"));
  choice.replaceChildren(...alternatives.map(p => option(p.symbol + " · " + p.name, p.symbol)));
  const updatePreview = () => {
    const p = alternatives.find(p => p.symbol === choice.value);
    const multiple = p?.multiples[r.field];
    el("peer-preview").textContent = p ? [p.industry, PeerUI.text(p.reason),
      r.metric && PeerUI.text(r.metric), multiple > 0 ? ratio(multiple) :
      PeerUI.text("Excluded from the median")].filter(Boolean).join(" · ") :
      PeerUI.text(r.pool ? "No additional eligible peer in this snapshot." : "Run a new comparison to edit peers.");
  };
  choice.onchange = updatePreview;
  updatePreview();
  el("peer-feedback").textContent = "";
  action.disabled = choice.disabled = el("peer-apply").disabled = !alternatives.length;
  el("peer-reset").disabled = !edited;
  el("peer-apply").onclick = () => revise(r, [...symbols.filter(s => s !== action.value), choice.value]);
  el("peer-reset").onclick = () => revise(r, r.original_symbols);
  const delta = el("peer-delta");
  delta.replaceChildren();
  if (edited) {
    const table = node("table", ""), head = table.createTHead().insertRow();
    for (const title of ["Peer set", "Peer median", "Implied price", "Upside / downside"])
      head.append(node("th", title));
    const body = table.createTBody();
    for (const [label, s] of [["Original peers", r.original_base], ["Your peers", r.scenarios[0]]]) {
      const row = body.insertRow();
      for (const value of [label, ratio(s?.median), s?.price > 0 ? format(s.price) + " " + r.issuer.currency : "—",
        s?.price > 0 ? percent(100 * (s.price / r.issuer.price - 1)) : "—"])
        row.append(node("td", value));
    }
    delta.append(table);
  }
}

async function revise(report, symbols) {
  el("peer-apply").disabled = el("peer-reset").disabled = true;
  const params = new URLSearchParams({id:report.id, peers:symbols.join(",")});
  try {
    const response = window.PeerWeb ? await PeerWeb.revise(report, symbols) :
      await fetch("/api/comparison/revise?" + params, {method:"POST", headers:{"X-PeerSet":"dashboard"}});
    const result = await response.json();
    if (!response.ok) throw Error(result.error);
    if (displayed !== report) return;
    overview = null;
    render(result);
    el("peer-feedback").textContent = PeerUI.text("Peer set updated.");
  } catch (err) {
    if (displayed !== report) return;
    renderEditor(report);
    el("peer-feedback").textContent = PeerUI.text(err.message);
  }
}

function renderSales(report) {
  const firm = report.issuer;
  const age = Date.now() - Date.parse(firm.quoted_at);
  const current = firm.multiples?.price_sales_current;
  const historical = firm.symbol === "NASDAQ:AMD" && Date.parse(firm.quoted_at) >= Date.UTC(2026, 2, 1);
  // AMD fiscal year-end P/S, FY2021 through FY2025, from the linked annual ratios table.
  const sample = historical ? [10.74, 4.43, 10.50, 7.88, 10.11] :
    report.peers.map(p => p.multiples?.price_sales_current).filter(n => Number.isFinite(n) && n > 0);
  el("sales-history").hidden = !historical;
  el("sales-detail").textContent = "";
  if (!(age >= -300000 && age <= 7 * 86400000 && current > 0 && firm.price > 0 && sample.length >= 2) || firm.sector === "Finance") {
    el("sales-estimate").textContent = "—";
    el("sales-basis").textContent = PeerUI.text("A sales valuation needs a recent quote and usable sales multiples for a nonfinancial business.");
    return;
  }
  sample.sort((a,b) => a-b);
  const middle = Math.floor(sample.length / 2);
  const median = (sample[middle] + sample[Math.floor((sample.length-1)/2)]) / 2;
  const sales = firm.price / current;
  el("sales-estimate").textContent = format(sales * median) + " " + firm.currency;
  el("sales-basis").textContent = PeerUI.text(historical
    ? `Based on AMD’s median year-end price/sales ratio of ${ratio(median)} over FY2021–2025.`
    : `Based on the median price/sales ratio of ${ratio(median)} across ${sample.length} selected peers with usable data.`);
  el("sales-detail").textContent = PeerUI.text(`The quote implies sales of ${format(sales)} ${firm.currency} per share at a current price/sales ratio of ${ratio(current)}. Higher margins or faster growth can justify paying more for the same sales.`);
}

function renderEarnings(firm) {
  const form = el("earnings-inputs");
  const pe = firm.multiples?.price_earnings_ttm;
  const available = Number.isFinite(pe) && pe > 0 && Number.isFinite(firm.price) && firm.price > 0;
  el("earnings-case-body").hidden = !available;
  if (!available) {
    el("earnings-source").textContent = PeerUI.text("This scenario needs positive trailing earnings and a usable share price.");
    return;
  }
  const eps = firm.price / pe;
  const money = n => [format(n), firm.currency].filter(Boolean).join(" ");
  el("earnings-source").textContent = PeerUI.text(
    `Starting earnings per share: ${money(eps)} over the last 12 months, using the quote from ${when(firm.quoted_at)}.`);
  const valid = form.checkValidity();
  const growth = form.elements.growth.valueAsNumber / 100;
  const multiple = form.elements.multiple.valueAsNumber;
  const required = form.elements.requiredReturn.valueAsNumber / 100;
  const future = eps * (1 + growth) ** 3 * multiple;
  const discount = (1 + required) ** 3;
  el("future-price").textContent = valid ? money(future) : "—";
  el("discount-price").textContent = valid ? money(future / discount) : "—";
  const neededEPS = firm.price * discount / multiple;
  const neededGrowth = 100 * (Math.cbrt(neededEPS / eps) - 1);
  el("earnings-hurdle").textContent = PeerUI.text(valid
    ? `To earn your required return from the displayed quote, year-three earnings must reach ${money(neededEPS)} per share. That implies annual earnings growth of ${format(neededGrowth)}%.`
    : "Enter a number within the allowed range for each assumption.");
}

el("earnings-inputs").oninput = () => { if (displayed) renderEarnings(displayed.issuer); };
el("earnings-inputs").onsubmit = event => event.preventDefault();

function render(r) {
  if (displayed?.issuer.symbol !== r.issuer.symbol) el("earnings-inputs").reset();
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
  el("count").textContent = String(r.peers.length);
  renderEarnings(firm);
  renderSales(r);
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
  renderEditor(r);
  el("peer-thesis").textContent = PeerTechnicals.thesis(r);
  PeerTechnicals.show(r);
  history.replaceState(null, "", "?id=" + encodeURIComponent(r.id) + (window.PeerWeb ? "&ticker=" + encodeURIComponent(firm.symbol) : ""));
  PeerUI.translate();
}
async function lookup(ticker, id) {
  displayed = null;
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
    render(data);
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
  lookup(el("ticker").value, args.get("id"));
} else showMenu();
