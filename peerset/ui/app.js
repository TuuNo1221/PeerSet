"use strict";
const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const money = (n) => (Number.isFinite(n) ? "$" + n.toFixed(2) : "—");
const pct = (n) =>
  Number.isFinite(n) ? (n > 0 ? "+" : "") + n.toFixed(2) + "%" : "—";
const tone = (n) => (n > 0 ? "pos" : n < 0 ? "neg" : "");
const day = (d) =>
  d
    ? new Date(d + "T12:00:00Z").toLocaleDateString(PeerUI.locale, {
        month: "short",
        day: "numeric",
        year: "numeric",
        timeZone: "UTC",
      })
    : "—";
const time = (d) => (d ? d.slice(0, 16).replace("T", " ") + " UTC" : "—");
const link = (url, txt) =>
  '<a target="_blank" rel="noopener noreferrer" href="' +
  esc(url) +
  '">' +
  esc(txt) +
  "</a>";
let payload,
  chosen,
  exclusion,
  period = 22,
  busy = false,
  pinned = false;
function movement(row) {
  const s = row.quote?.series ?? [];
  return s.length > 1 ? (s.at(-1)[1] / s.at(-2)[1] - 1) * 100 : null;
}
async function request(path, opts) {
  const res = window.PeerWeb ? await PeerWeb.snapshot($("sector").value) : await fetch(path, opts),
    body = await res.json();
  if (!res.ok) throw Error(body.error || res.statusText);
  return body;
}
async function load(refresh = false, id = null) {
  if (busy) return;
  busy = true;
  const sector = $("sector").value;
  for (const key of ["sector", "history", "refresh"]) $(key).disabled = true;
  $("status").textContent = refresh
    ? "Checking market prices and SEC filings…"
    : "Reading saved snapshot…";
  PeerUI.translate($("status"));
  try {
    const args =
      "?sector=" +
      encodeURIComponent(sector) +
      (id ? "&id=" + encodeURIComponent(id) : "");
    let next = await request(
      "/api/" + (refresh ? "refresh" : "snapshot") + args,
      refresh ? { method: "POST", headers: { "X-PeerSet": "dashboard" } } : {},
    );
    if (!next.snapshot)
      next = await request("/api/refresh" + args, {
        method: "POST",
        headers: { "X-PeerSet": "dashboard" },
      });
    payload = next;
    pinned = Boolean(id);
    if (!next.snapshot.companies.some((c) => c.ticker === chosen))
      chosen = next.snapshot.companies[0].ticker;
    if (!next.valuation.peers?.includes(exclusion))
      exclusion = next.valuation.default;
    render();
  } catch (e) {
    $("status").textContent = "Could not load this request. " + e.message;
  } finally {
    PeerUI.translate($("status"));
    busy = false;
    for (const key of ["sector", "history", "refresh"]) $(key).disabled = false;
  }
}
function render() {
  const { snapshot: s, history, valuation: v } = payload,
    rows = s.companies;
  const issues = rows.flatMap((r) =>
    Object.entries(r.status)
      .filter(([, x]) => x !== "fetched")
      .map(([k, x]) => r.ticker + " " + PeerUI.text(k) + " " + PeerUI.text(x)),
  );
  const dates = rows
      .map((r) => r.quote?.date)
      .filter(Boolean)
      .sort(),
    latest = dates.at(-1);
  const aligned = rows
    .filter(
      (r) =>
        r.quote?.date === latest &&
        r.status.quote === "fetched" &&
        movement(r) !== null,
    )
    .sort((a, b) => movement(a) - movement(b));
  const index = Math.floor(aligned.length / 2);
  const median = aligned.length
    ? aligned.length % 2
      ? movement(aligned[index])
      : (movement(aligned[index]) + movement(aligned[index - 1])) / 2
    : null;
  $("content").hidden = false;
  $("title").textContent = s.name;
  $("description").textContent = s.description;
  $("history").innerHTML =
    '<option value="">Latest snapshot</option>' +
    history
      .map(
        (h) =>
          '<option value="' +
          esc(h.id) +
          '">' +
          esc(time(h.updated)) +
          "</option>",
      )
      .join("");
  $("history").value = pinned ? s.id : "";
  const stale =
    latest && Date.now() - Date.parse(latest + "T23:59:59Z") > 5 * 86400000;
  $("status").textContent =
    (pinned ? "Viewing saved snapshot" : "Last checked") +
    " · " +
    time(s.updated) +
    (issues.length ? " · " + issues.join(" / ") : "") +
    (stale ? " · Market closes are over five days old" : "");
  $("coverage").textContent = aligned.length + " / " + rows.length + " priced";
  $("median").textContent = pct(median);
  $("median").className = tone(median);
  const top = aligned.at(-1);
  $("leader").textContent =
    top && movement(top) > 0 ? top.ticker + " " + pct(movement(top)) : "—";
  $("asof").textContent = day(latest);
  $("companies").innerHTML = rows
    .map((r) => {
      const q = r.quote,
        m = movement(r),
        mult = v.multiples?.[r.ticker];
      return (
        '<tr class="' +
        (r.ticker === chosen ? "selected" : "") +
        '"><td><button data-company="' +
        esc(r.ticker) +
        '">' +
        esc(r.ticker) +
        "</button><small>" +
        esc(r.name) +
        "</small></td><td>" +
        money(q?.latest?.price) +
        "<small>" +
        esc(time(q?.latest?.at)) +
        "</small></td><td>" +
        money(q?.price) +
        "<small>" +
        esc(q?.date || "Unavailable") +
        (r.status.quote === "cached" ? " · cached" : "") +
        '</small></td><td class="' +
        tone(m) +
        '">' +
        pct(m) +
        '</td><td class="' +
        tone(r.revenue?.yoy) +
        '">' +
        pct(r.revenue?.yoy) +
        "<small>" +
        esc(r.revenue?.end || "") +
        "</small></td><td>" +
        (mult === undefined ? "—" : mult.toFixed(2) + "×") +
        "</td></tr>"
      );
    })
    .join("");
  const filings = rows
    .flatMap((r) => (r.filings || []).map((f) => ({ ...f, ticker: r.ticker })))
    .sort(
      (a, b) =>
        b.date.localeCompare(a.date) || b.accession.localeCompare(a.accession),
    );
  $("wire").innerHTML =
    filings
      .slice(0, 5)
      .map(
        (f) =>
          '<div class="wireitem"><b>' +
          esc(f.ticker) +
          "</b>" +
          link(f.url, "Form " + f.form + " ↗") +
          "<time>" +
          esc(f.date) +
          "</time></div>",
      )
      .join("") || "<p>No disclosures available.</p>";
  $("retired").innerHTML = (s.retired || [])
    .map(
      (r) =>
        "<b>" +
        esc(r.name + " (" + r.ticker + ")") +
        "</b> · " +
        esc(r.reason) +
        " " +
        link(r.source, "Closing filing · " + r.date + " ↗"),
    )
    .join("");
  const changes = s.changes;
  $("changes").innerHTML =
    "<h2>Since the previous refresh</h2>" +
    (changes
      ? "<p>" + esc(time(changes.since)) + "</p>"
      : "<p>Change tracking starts with the next refresh.</p>") +
    (changes?.events?.length
      ? changes.events
          .map(
            (e) =>
              '<div class="vrow"><b>' +
              esc(e.ticker) +
              "</b>" +
              link(
                e.url,
                e.kind === "filing"
                  ? "New " + e.form + " · " + e.date
                  : e.kind === "revenue"
                    ? "Revenue $" +
                      e.before.toFixed(1) +
                      "m → $" +
                      e.after.toFixed(1) +
                      "m"
                    : "Close " + money(e.before) + " → " + money(e.after),
              ) +
              "</div>",
          )
          .join("")
      : changes
        ? "<p>No changes to comparable closes, tracked filings or reported revenue in the available feeds.</p>"
        : "");
  detail();
  comps();
  draw();
  PeerUI.translate();
}
function detail() {
  const r = payload.snapshot.companies.find((x) => x.ticker === chosen),
    f = r.revenue,
    q = r.quote;
  $("detail").innerHTML =
    '<div class="panelhead"><div><h2>' +
    esc(r.name) +
    "</h2><p>" +
    esc(r.ticker + " · " + r.segment) +
    "</p></div></div>" +
    (f
      ? '<div class="vrow"><span>' +
        esc(f.period) +
        " revenue</span><strong>$" +
        f.usd_m.toLocaleString(PeerUI.locale, { maximumFractionDigits: 1 }) +
        "m</strong></div><p>" +
        esc(
          f.start +
            " to " +
            f.end +
            " · Filed " +
            f.filed +
            " · " +
            pct(f.yoy) +
            " YoY",
        ) +
        "</p>"
      : "<p>Comparable USD revenue is unavailable in SEC company facts.</p>") +
    '<div class="detail-links">' +
    [
      q && link(q.source, "Price history ↗"),
      f && link(f.source, "Revenue filing ↗"),
      r.filings?.[0] && link(r.filings[0].url, "Latest filing ↗"),
    ]
      .filter(Boolean)
      .join("") +
    "</div><p>" +
    esc(
      Object.entries(r.status)
        .map(
          ([k, x]) =>
            PeerUI.text(k) + " " + PeerUI.text(x) + " " + time(r.checked[k]),
        )
        .join(" · "),
    ) +
    "</p>";
}
function comps() {
  const v = payload.valuation,
    s = payload.snapshot;
  if (!v.result) {
    $("valuation").innerHTML =
      "<h2>Valuation workbench</h2><p>" + esc(v.error) + "</p>";
    return;
  }
  const r = v.result.zero_da,
    item = r[exclusion];
  const options = v.peers
    .map(
      (t) =>
        "<option " +
        (t === exclusion ? "selected" : "") +
        ">" +
        esc(t) +
        "</option>",
    )
    .join("");
  $("valuation").innerHTML =
    "<h2>Nexxen valuation</h2><p>" +
    esc(v.basis) +
    '</p><div class="vrow"><span>All four peers</span><strong>' +
    money(r.BASE.price) +
    '/share</strong></div><div class="vrow"><label>Exclude <select id="omit">' +
    options +
    "</select></label><strong>" +
    money(item.price) +
    " &nbsp; " +
    pct(item.change_pct) +
    '</strong></div><a class="download" href="' +
    (window.PeerWeb ? "data/adtech-" + encodeURIComponent(exclusion) + ".zip" :
      "/api/export?sector=adtech&amp;id=" + esc(s.id) + "&amp;exclude=" + esc(exclusion)) +
    '">Download Excel + slide ↓</a>';
  $("omit").onchange = (e) => {
    exclusion = e.target.value;
    comps();
    PeerUI.translate($("valuation"));
  };
}
function draw() {
  if (!payload) return;
  const canvas = $("plot"),
    ctx = canvas.getContext("2d"),
    width = canvas.clientWidth,
    height = canvas.clientHeight;
  if (width < 30) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = width * scale;
  canvas.height = height * scale;
  ctx.scale(scale, scale);
  const all = payload.snapshot.companies;
  const latest = all
    .map((r) => r.quote?.date || "")
    .sort()
    .at(-1);
  const rows = all.filter(
    (r) =>
      r.quote?.date === latest &&
      r.status.quote === "fetched" &&
      r.quote?.series.length >= 2,
  );
  const maps = rows.map((r) => new Map(r.quote.series));
  const days = maps.length
    ? [...maps[0].keys()]
        .filter((d) => maps.every((m) => m.has(d)))
        .sort()
        .slice(-period)
    : [];
  $("legend").innerHTML = rows
    .map(
      (r) =>
        '<span><i class="swatch series' +
        all.indexOf(r) +
        '"></i>' +
        esc(r.ticker) +
        "</span>",
    )
    .join("");
  ctx.font = "11px Consolas, monospace";
  const palette = getComputedStyle(document.documentElement);
  ctx.fillStyle = palette.getPropertyValue("--muted").trim();
  if (days.length < 2) {
    ctx.fillText(PeerUI.text("Insufficient common market sessions."), 10, 25);
    return;
  }
  const lines = maps.map((m) =>
    days.map((d) => (m.get(d) / m.get(days[0]) - 1) * 100),
  );
  const low = Math.min(0, ...lines.flat()),
    high = Math.max(0, ...lines.flat()),
    span = high - low || 1;
  const step = Math.max(1, Math.ceil(span / 4)),
    min = Math.floor(low / step) * step,
    max = Math.max(min + step, Math.ceil(high / step) * step);
  const left = 43,
    right = width - 16,
    top = 13,
    bottom = height - 27;
  const y = (v) => bottom - ((v - min) / (max - min)) * (bottom - top);
  const x = (i) => left + (i / (days.length - 1)) * (right - left);
  for (let n = min; n <= max; n += step) {
    ctx.strokeStyle = palette
      .getPropertyValue(n === 0 ? "--muted" : "--line")
      .trim();
    ctx.beginPath();
    ctx.moveTo(left, y(n));
    ctx.lineTo(right, y(n));
    ctx.stroke();
    ctx.fillText((n > 0 ? "+" : "") + n + "%", 1, y(n) + 3);
  }
  lines.forEach((pts, j) => {
    ctx.strokeStyle = palette
      .getPropertyValue("--series" + all.indexOf(rows[j]))
      .trim();
    ctx.lineWidth = 2;
    ctx.beginPath();
    pts.forEach((v, i) =>
      i ? ctx.lineTo(x(i), y(v)) : ctx.moveTo(x(i), y(v)),
    );
    ctx.stroke();
  });
  ctx.fillText(days[0].slice(5), left, bottom + 18);
  ctx.textAlign = "right";
  ctx.fillText(days.at(-1).slice(5), right, bottom + 18);
  ctx.textAlign = "left";
  canvas.setAttribute(
    "aria-label",
    PeerUI.text(
      "Price returns " +
        days[0] +
        " through " +
        days.at(-1) +
        ". " +
        rows.map((r, i) => r.ticker + " " + pct(lines[i].at(-1))).join(", "),
    ),
  );
}
$("refresh").onclick = () => load(true);
$("history").onchange = (e) => load(false, e.target.value || null);
$("sector").onchange = () => {
  payload = null;
  chosen = null;
  pinned = false;
  $("content").hidden = true;
  $("title").textContent = $("sector").selectedOptions[0].textContent;
  $("description").textContent = "";
  openSector();
};
$("companies").onclick = (e) => {
  const btn = e.target.closest("button[data-company]");
  if (btn) {
    chosen = btn.dataset.company;
    render();
  }
};
$("periods").onclick = (e) => {
  const btn = e.target.closest("button");
  if (btn) {
    period = Number(btn.dataset.n);
    for (const b of $("periods").children)
      b.setAttribute("aria-pressed", String(b === btn));
    draw();
  }
};
new ResizeObserver(draw).observe($("plot"));
document.addEventListener("peerset:theme", draw);
document.addEventListener("peerset:language", () => {
  if (payload && !busy) render();
});
async function openSector() {
  await load();
  if (
    !busy &&
    payload &&
    $("auto").checked &&
    (Date.now() - Date.parse(payload.snapshot.updated) > 300000 ||
      payload.snapshot.companies.some((r) => r.quote && !("latest" in r.quote)))
  )
    await load(true);
}
setInterval(() => {
  if ($("auto").checked && !pinned && !document.hidden && !busy) load(true);
}, 300000);
const initialSector = new URLSearchParams(location.search).get("sector");
if (
  Array.from($("sector").options).some(
    (option) => option.value === initialSector,
  )
) {
  $("sector").value = initialSector;
}
openSector();
