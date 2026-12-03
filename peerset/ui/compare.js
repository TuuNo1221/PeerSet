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
function render(r) {
  displayed = r;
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
  el("export").href = "/api/comparison/export?id=" + encodeURIComponent(r.id);
  el("content").hidden = false;
  el("ticker").value = firm.symbol;
  history.replaceState(null, "", "/compare?id=" + encodeURIComponent(r.id));
  PeerUI.translate();
}
async function lookup(ticker, id) {
  displayed = null;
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
    const response = await fetch(
      url,
      id ? {} : { method: "POST", headers: { "X-PeerSet": "dashboard" } },
    );
    const data = await response.json();
    if (!response.ok) {
      for (const c of data.choices || []) {
        const a = node("a", c.symbol + " · " + c.name);
        a.href = "/compare?ticker=" + encodeURIComponent(c.symbol);
        el("choices").append(a);
      }
      throw Error(data.error || "Lookup failed.");
    }
    render(data);
  } catch (e) {
    el("status").textContent = e.message;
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
  if (displayed) {
    const draft = el("ticker").value;
    render(displayed);
    el("ticker").value = draft;
  }
});
if (args.has("id") || args.has("ticker")) {
  el("ticker").value = args.get("ticker") || "";
  lookup(el("ticker").value, args.get("id"));
}
