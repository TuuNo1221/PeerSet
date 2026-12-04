"use strict";

const PeerTechnicals = (() => {
  const horizons = ["1Y", "6M", "3M", "1M", "1W", "Latest"];
  const returns = ["Perf.Y", "Perf.6M", "Perf.3M", "Perf.1M", "Perf.W"];
  const pivots = ["S3", "S2", "S1", "Middle", "R1", "R2", "R3"].map(key => "Pivot.M.Classic." + key);
  const fields = ["close", "currency", "last_bar_update_time", "SMA20", "SMA50", "RSI",
    ...returns, ...pivots];
  const positive = value => Number.isFinite(value) && value > 0;
  let active, readings, controller, failed;

  function points(row) {
    if (!positive(row.close)) return horizons.map(() => null);
    // TradingView measures performance from the opening price of the reference bar.
    return [...returns.map(key => {
      const change = row[key];
      const price = row.close / (1 + change / 100);
      return Number.isFinite(change) && change > -100 && positive(price) ? price : null;
    }), row.close];
  }

  function fresh(row, now) {
    const age = now - row.last_bar_update_time * 1000;
    return positive(row.last_bar_update_time) && age <= 7 * 86400000 && age >= -300000;
  }

  function completeIndicators(row) {
    return [row.close, row.SMA20, row.SMA50].every(positive) &&
      Number.isFinite(row.RSI) && row.RSI >= 0 && row.RSI <= 100;
  }

  function outlook(row, now = Date.now()) {
    if (!fresh(row, now))
      return ["Dated reading", "Refresh the quote before making a timing decision."];
    if (!completeIndicators(row))
      return ["Limited data", "Wait for a complete set of daily readings before assessing momentum."];
    const up = row.close > row.SMA20 && row.SMA20 > row.SMA50;
    const down = row.close < row.SMA20 && row.SMA20 < row.SMA50;
    const trend = up ? "Uptrend" : down ? "Downtrend" : "Mixed trend";
    if (row.RSI >= 70)
      return [trend, "RSI is at least 70. A strong rally can persist, but a pullback would offer a less extended entry."];
    if (row.RSI <= 30)
      return [trend, "RSI is 30 or lower. Look for a recovery above the 20-day average before treating weakness as a buying opportunity."];
    if (up && row.RSI >= 50)
      return [trend, "Price is above both averages and momentum supports the rise. Watch whether the 20-day average holds on a pullback."];
    if (down && row.RSI < 50)
      return [trend, "Price is below both averages and momentum is weak. A sustained move above the 20-day average would strengthen the case for an entry."];
    return [trend, "Trend and momentum give no clear entry signal. Wait for price and the moving averages to align before acting."];
  }

  function element(tag, text, style) {
    const e = document.createElement(tag);
    if (text) e.textContent = text;
    if (style) e.className = style;
    return e;
  }
  function svg(tag, attrs, text) {
    const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attrs)) e.setAttribute(name, value);
    if (text) e.textContent = text;
    return e;
  }
  const number = n => new Intl.NumberFormat(PeerUI.locale, {
    maximumFractionDigits: n > 0 && n < 1 ? 5 : 2
  }).format(n);

  function investmentPlan(row, now = Date.now()) {
    if (!row || !fresh(row, now) || !completeIndicators(row) || !row.currency)
      return {message:"A recent quote, currency and complete indicators are needed to suggest prices."};
    const levels = [...new Set(pivots.map(k => row[k]).filter(positive))].sort((a,b) => a-b);
    if (levels.length < 2)
      return {message:"There are too few monthly price levels to give a buy or sell reference."};

    const support = levels.filter(p => p <= row.close).at(-1);
    const higher = levels.filter(p => p > row.close);
    const favorable = row.close > row.SMA20 && row.SMA20 > row.SMA50 && row.RSI >= 50;
    // In an uptrend, monitor a pullback. Otherwise require a breakout and a retest.
    const pullback = favorable && support !== undefined;
    const entry = pullback ? support : higher[0];
    const sell = pullback ? higher[0] : higher[1];
    if (!entry) return {message:"Price is beyond the available levels. Wait for a new range before planning an entry."};
    return {mode:pullback ? "pullback" : "breakout", entry, sell, extended:pullback && row.RSI >= 70};
  }

  function summary(row) {
    const section = element("section", "", "investment-summary");
    section.append(element("h4","Investment summary"));
    const plan = investmentPlan(row);
    if (plan.message) {
      section.append(element("p",plan.message));
      return section;
    }
    const pullback = plan.mode === "pullback";
    const stance = plan.extended ? "The rally looks stretched. Wait for a pullback." :
      pullback ? "The trend is rising. Watch for a pullback." :
      "Wait for the price to prove it can move higher.";
    section.append(element("p",stance,"plan-stance"));
    const list = element("dl", "", "plan-levels");
    function line(label, level, explanation) {
      const item = element("div");
      const term = element("dt", label);
      if (level !== undefined) {
        const value = number(level);
        term.append(element("strong", "≈ " + value + " " + row.currency));
      }
      item.append(term, element("dd",explanation));
      list.append(item);
    }
    line("Possible buy", plan.entry, pullback ?
      "Consider buying only if a dip to this area rebounds and the day closes above it." :
      "Watch for a daily close above this level, then a pullback that holds it before considering a buy.");
    line("Consider selling some", plan.sell, plan.sell === undefined ?
      "No higher monthly level is available for a sell reference." :
      "If you hold shares and the rally stalls near this price, consider selling part of your position.");
    line("When to reconsider", plan.entry,
      "After entry, a daily close back below this level weakens the case for holding.");
    section.append(list);
    return section;
  }

  function phrase(template, ...args) {
    return PeerUI.text(template).replace(/\{(\d+)\}/g, (_, i) => args[i]);
  }

  function evidence(report) {
    const quote = report.issuer.price, [base, ...omissions] = report.scenarios || [];
    if (!positive(quote) || !positive(base?.price)) return null;
    const valid = omissions.filter(s => positive(s.price));
    const influential = valid.reduce((best, s) => !best || Math.abs(s.change_pct) > Math.abs(best.change_pct) ? s : best, null);
    const direction = Math.sign(base.price - quote);
    const crossing = valid.find(s => Math.sign(s.price - quote) !== direction);
    return {base, quote, influential, crossing, incomplete:valid.length < report.peers.length};
  }

  function priceGap(e) {
    return phrase("The peer estimate is {0} against a saved quote of {1}.", number(e.base.price), number(e.quote));
  }

  function robustness(e) {
    if (e.crossing) return phrase("Excluding {0} changes the valuation signal. Check whether its business mix warrants including it.", e.crossing.exclude);
    if (e.incomplete) return "Some exclusions leave too few usable peers. Check another comparable company with a positive multiple.";
    return "The valuation stays on the same side of the quote after each exclusion. Revisit it when the issuer or its peers report new results.";
  }

  function thesis(report) {
    const e = evidence(report);
    if (!e) return PeerUI.text("There is no usable peer estimate for this snapshot. Recheck the issuer quote and look for two peers with positive multiples on the same basis.");
    const parts = [priceGap(e)];
    if (e.influential && Math.abs(e.influential.change_pct) > 0.001) {
      parts.push(phrase("Leaving out {0} has the largest effect, moving the estimate to {1} {2}.",
        e.influential.exclude, number(e.influential.price), report.issuer.currency));
    } else if (e.influential) {
      parts.push(PeerUI.text("The estimate barely moves in the exclusions that can be calculated."));
    }
    const threshold = report.issuer.multiples?.[report.field];
    if (!e.crossing && !e.incomplete && positive(threshold) && e.base.price !== e.quote) {
      const condition = e.base.price > e.quote ?
        "The discount survives each exclusion, but disappears if the peer median falls to {0} on the same issuer figures." :
        "The premium survives each exclusion, but disappears if the peer median rises to {0} on the same issuer figures.";
      parts.push(phrase(condition, number(threshold) + "×"));
    } else parts.push(PeerUI.text(robustness(e)));
    return parts.join(" ");
  }

  function interpretation(report, row) {
    const e = evidence(report);
    const section = element("div", "", "valuation-context");
    section.append(element("h4","What this means for you"));
    const parts = [];
    if (!e) parts.push("Peer valuation is unavailable. Treat the chart levels as timing references only.");
    else {
      parts.push(e.base.price > e.quote ? "The saved quote is below the peer estimate." :
        e.base.price < e.quote ? "The saved quote is above the peer estimate." : "The saved quote matches the peer estimate.");
      if (e.crossing || e.incomplete) parts.push(robustness(e));
      else if (e.base.price > e.quote) parts.push("The discount survives each exclusion.");
      else if (e.base.price < e.quote) parts.push("The premium survives each exclusion. Check whether earnings or growth justify paying it before adding shares.");
    }
    const quoteTime = Date.parse(report.issuer.quoted_at);
    if (e && !(Math.abs(Date.now() - quoteTime) <= 7 * 86400000))
      parts.push("Run a fresh valuation before comparing this saved estimate with today’s chart.");
    if (row) {
      const [trend, guidance] = outlook(row);
      if (e && e.base.price > e.quote && trend === "Downtrend")
        parts.push("Despite the apparent discount, the price trend is falling. Watch for a recovery above the 20-day average before considering an entry.");
      else if (e && e.base.price < e.quote && trend === "Uptrend" && row.RSI < 70 && investmentPlan(row).sell)
        parts.push("The price trend is rising despite the premium. If the rally stalls near the sell reference, reassess an existing holding.");
      else parts.push(guidance);
    }
    else parts.push("Wait for a current chart reading before using the buy or sell levels.");
    section.append(element("p", parts.map(PeerUI.text).join(" ")));
    return section;
  }

  function valuationContext(report) {
    const quote = report.issuer.price;
    const all = report.scenarios?.find(s => !s.exclude)?.price;
    const omitted = report.scenarios?.find(s => report.weakest && s.exclude === report.weakest)?.price;
    if (![quote, all, omitted].every(positive)) return null;
    const gap = price => new Intl.NumberFormat(PeerUI.locale, {style:"percent",
      signDisplay:"exceptZero", maximumFractionDigits:1}).format(price/quote-1);
    const line = element("p", "", "valuation-context");
    line.append(element("strong","Peer valuation vs saved quote"), document.createElement("br"),
      element("span","All selected peers"), document.createTextNode(" " + gap(all) + " · "),
      element("span","Ex " + report.weakest), document.createTextNode(" " + gap(omitted)));
    if ((all-quote)*(omitted-quote) < 0) {
      line.append(document.createElement("br"),element("span","Excluding the weakest peer reverses the valuation signal. Review that match before acting."));
    }
    return line;
  }

  function plot(prices, unit, symbol) {
    const values = prices.filter(positive);
    if (values.length < 2) return element("p", "Price history unavailable for this listing.");
    const low = Math.min(...values), high = Math.max(...values);
    const span = high - low || high * 0.04;
    const min = low - span * 0.1, max = high + span * 0.1;
    const chart = svg("svg", {viewBox:"0 0 350 124", class:"price-plot", role:"img",
      "aria-label": symbol + " · " + unit + " · " + prices.map((n,i) =>
        PeerUI.text(horizons[i]) + " " + (positive(n) ? number(n) : "—")).join(", ")});
    const y = n => 91 - 75 * (n-min)/(max-min);
    for (const v of new Set([high,low])) {
      chart.append(svg("line",{x1:58, x2:332, y1:y(v), y2:y(v), class:"price-rule"}),
        svg("text",{x:51,y:y(v)+4,"text-anchor":"end"},number(v)));
    }
    let path = "", connected = false;
    const dots = [];
    prices.forEach((n,i) => {
      const x = 65 + i*52;
      chart.append(svg("text",{x,y:113,"text-anchor":"middle"},PeerUI.text(horizons[i])));
      if (!positive(n)) { connected = false; return; }
      path += (connected ? " L" : " M") + x + " " + y(n);
      connected = true;
      const dot = svg("circle",{cx:x, cy:y(n), r:3.5});
      dot.append(svg("title",{},PeerUI.text(horizons[i]) + " · " + number(n) + " " + unit));
      dots.push(dot);
    });
    chart.append(svg("path",{d:path, class:"price-line"}), ...dots);
    return chart;
  }

  function draw() {
    const list = document.getElementById("technical-cards");
    list.replaceChildren();
    for (const [i, company] of [active.issuer, ...active.peers].entries()) {
      const card = element("article", "", "panel technical-card");
      card.id = "plan-" + company.symbol;
      card.tabIndex = -1;
      const meta = element("div", "", "technical-meta");
      const explore = element("button", "Explore chart", "chart-open");
      explore.type = "button";
      explore.onclick = () => openChart(company);
      meta.append(element("span", i === 0 ? "Reference issuer" : "Selected peer"), explore);
      card.append(meta, element("h3", company.name), element("small",company.symbol));
      list.append(card);
      const row = readings?.get(company.symbol);
      if (!row) {
        card.append(element("p", readings || failed ? "Market history unavailable for this listing." : "Loading market history…"));
        if (readings || failed) {
          card.append(summary(null));
          if (i === 0) card.append(interpretation(active, null));
        }
        continue;
      }
      const quote = element("div", "", "technical-quote");
      quote.append(element("strong", positive(row.close) ? number(row.close) + " " + (row.currency || "") : "—"));
      if (positive(row.last_bar_update_time)) {
        const stamp = new Date(row.last_bar_update_time*1000).toISOString().slice(0,16).replace("T"," ")+" UTC";
        quote.append(element("time",stamp));
      }
      const plan = summary(row);
      if (i === 0) plan.append(interpretation(active, row));
      card.append(quote, plot(points(row), row.currency || "", company.symbol), plan);
      const indicators = element("dl", "", "technical-values");
      for (const [key, label] of [["SMA20","20-day SMA"],["SMA50","50-day SMA"],["RSI","RSI (14)"]]) {
        const cell = element("div");
        const valid = key === "RSI" ? Number.isFinite(row[key]) && row[key]>=0 && row[key]<=100 : positive(row[key]);
        cell.append(element("dt",label),element("dd",valid ? number(row[key]) : "—"));
        indicators.append(cell);
      }
      const [trend, guidance] = outlook(row);
      const detail = element("details","","indicator-details");
      detail.append(element("summary","Technical indicators"), indicators, element("strong",trend,"technical-trend"),element("p",guidance));
      card.append(detail);
      if (i === 0) {
        const context = valuationContext(active);
        if (context) card.append(context);
      }
    }
    if (failed) {
      const retry = element("button","Retry price data","primary");
      retry.onclick = () => { const report = active; active = null; show(report); };
      list.append(retry);
    }
    PeerUI.translate(list);
  }

  function openChart(company) {
    const dialog = document.getElementById("chart-dialog");
    const holder = document.getElementById("chart-frame");
    const title = company.name + " · " + company.symbol;
    document.getElementById("chart-dialog-title").textContent = title;
    document.getElementById("chart-external").href = "https://www.tradingview.com/chart/?symbol=" + encodeURIComponent(company.symbol);
    const frame = element("iframe");
    frame.title = title;
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    const locales = {"zh-Hant":"zh_TW","zh-Hans":"zh_CN"};
    const params = new URLSearchParams({symbol:company.symbol, interval:"1D", style:"1",
      theme:document.documentElement.dataset.theme === "night" ? "dark" : "light",
      locale:locales[document.documentElement.lang] || "en", timezone:"exchange",
      allow_symbol_change:"0", hidesidetoolbar:"1"});
    frame.src = "https://s.tradingview.com/widgetembed/?" + params;
    holder.replaceChildren(frame);
    dialog.onclose = () => holder.replaceChildren();
    dialog.showModal();
  }

  async function show(report) {
    const snapshotId = report.original_id || report.id;
    if (active === report || (active && snapshotId && (active.original_id || active.id) === snapshotId)) {
      active = report;
      draw();
      return;
    }
    controller?.abort();
    active = report;
    readings = null;
    failed = false;
    draw();
    const request = new AbortController();
    controller = request;
    const timer = setTimeout(() => request.abort(), 18000);
    try {
      const tickers = [report.issuer, ...(report.pool || report.peers)].map(c => c.symbol);
      const response = await fetch("https://scanner.tradingview.com/global/scan", {
        method:"POST", credentials:"omit", headers:{"Content-Type":"text/plain"},
        body:JSON.stringify({symbols:{tickers}, columns:fields}), signal:request.signal
      });
      if (!response.ok) throw new Error("Market feed unavailable");
      const payload = await response.json();
      if (request !== controller) return;
      readings = new Map(payload.data.map(item => [
        item.s, Object.fromEntries(fields.map((key,i) => [key,item.d[i]]))
      ]));
    } catch {
      if (request !== controller) return;
      failed = true;
    } finally {
      clearTimeout(timer);
      if (request === controller) draw();
    }
  }

  return {show, points, outlook, investmentPlan, thesis, evidence};
})();
