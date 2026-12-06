"use strict";

// Product exposure is editorial evidence, keyed to the exact exchange listing.
const pickProfiles = {
  "NASDAQ:PUBM": {
    business:"PubMatic helps publishers sell their advertising space.",
    filing:"https://www.sec.gov/Archives/edgar/data/1422930/000142293026000010/pubm-20251231.htm",
    products:["Selling digital ad space"],
  },
  "NASDAQ:DSP": {
    business:"Viant helps advertisers buy digital ads and manage their campaigns.",
    filing:"https://www.sec.gov/Archives/edgar/data/1828791/000182879126000019/dsp-20251231.htm",
    products:["Buying digital ads"],
  },
  "NASDAQ:NEXN": {
    business:"Nexxen serves both advertisers buying ads and publishers selling ad space.",
    filing:"https://www.sec.gov/Archives/edgar/data/1849396/000117891326000712/zk2634437.htm",
    products:["Buying digital ads","Selling digital ad space"],
  },
  "NASDAQ:CRTO": {
    business:"Criteo helps brands reach shoppers, including through advertising on retailers’ properties.",
    filing:"https://www.sec.gov/Archives/edgar/data/1576427/000157642726000014/crto-20251231.htm",
    products:["Retail advertising"],
  },
  "NASDAQ:MU": {
    business:"Micron makes working memory for processors, including high-bandwidth memory for AI, and flash storage.",
    filing:"https://investors.micron.com/static-files/8791eb80-8263-4cfc-91fd-b9b4a2bb5e63#page=8",
    history:"Net margin went from 28.2% to −37.5% between FY2022 and FY2023. Micron’s year ended in August 2023.",
    historyUrl:"https://www.sec.gov/Archives/edgar/data/723125/000072312523000054/mu-20230831.htm",
  },
  "NASDAQ:SNDK": {
    business:"Sandisk focuses on flash storage. Its drives keep data available after a computer powers off.",
    filing:"https://investor.sandisk.com/static-files/47c2209d-7ef3-488d-b9f4-62d371ad8740#page=5",
    history:"Net margin went from 10.9% to −35.2% between FY2022 and FY2023. June 2023 figures cover Western Digital’s flash business before separation.",
    historyUrl:"https://investor.sandisk.com/static-files/b598fcc0-db25-4497-96ce-8b94d10a6cae#page=176",
  },
};
const pickText = (s, ...args) => PeerUI.text(s).replace(/\{(\d+)\}/g, (_, i) => args[i]);
const pickNumber = n => n.toLocaleString(PeerUI.locale,{maximumFractionDigits:2});
const pickPct = n => (n > 0 ? "+" : "") + pickNumber(100*n) + "%";
const pickDay = 86400000;
function recentPickDate(time, maxDays, now) {
  return Number.isFinite(time) && time <= now + 300000 && now-time <= maxDays*pickDay;
}
function cashCover(c, now) {
  if (!recentPickDate(c.quarter_end*1000, 185, now) || !Number.isFinite(c.cash) || c.cash < 0 ||
      !(c.current_liabilities > 0) || c.sector === "Finance") return null;
  return c.cash / c.current_liabilities;
}
function priceRange(r, now) {
  if (!recentPickDate(Date.parse(r.issuer.quoted_at),7,now) || !(r.issuer.price > 0) ||
      r.scenarios.length !== r.peers.length + 1 || r.scenarios.some(s => !(s.price > 0))) return null;
  const ratios = r.scenarios.map(s => s.price/r.issuer.price);
  return {base:ratios[0], low:Math.min(...ratios), high:Math.max(...ratios)};
}
function decidePicks(reports, priority, theme, now=Date.now()) {
  const firms=reports.map(r=>r.issuer);
  const memoryPair=firms.length === 2 && firms.every(c=>pickProfiles[c.symbol]?.history);
  const t=pickText;
  if (priority === "business") {
    if (!theme) return [t("Choose the business you want exposure to."), t("Use the question above to match your idea to these companies."), t("Compare the share of sales each company earns from the product you care about.")];
    if (memoryPair && (theme === "working" || theme === "flash")) {
      return theme === "working" ? [
        t("Micron is the closer fit for AI working memory."),
        t("AI processors need fast access to data while they compute. Micron sells the high-bandwidth memory used for that job. Sandisk focuses on keeping data in storage."),
        t("If your idea is about storing the growing volume of AI data, look at the flash-storage comparison. A closer product fit alone does not establish a better share price."), "NASDAQ:MU"
      ] : [
        t("Sandisk is the more focused flash-storage pick."),
        t("Both sell flash storage. Sandisk concentrates on it, while Micron also has a large working-memory business. Flash pricing therefore matters more directly to the Sandisk idea."),
        t("If spending shifts toward faster processing memory, revisit Micron. Falling flash prices could also offset higher storage demand."), "NASDAQ:SNDK"
      ];
    }
    if (theme.startsWith("product:")) {
      const product=theme.slice(8);
      const matched=firms.filter(c=>pickProfiles[c.symbol]?.products?.includes(product));
      return [matched.length===1 ? t("{0} is the closest documented fit.",matched[0].ticker) : t("Several picks serve this market."),
        t("The filings identify {0} as serving this activity.",matched.map(c=>c.ticker).join(", ")),
        t("Compare the share of sales each company earns from the product you care about."), matched.length===1 ? matched[0].symbol : null];
    }
    const matches=firms.filter(c=>"industry:"+c.industry === theme);
    return matches.length === 1 ? [t("{0} matches this industry.",matches[0].ticker),
      t("The screener places {0} in {1}. This identifies a line of business but does not measure how much revenue comes from your specific idea.",matches[0].name,matches[0].industry),
      t("Check product sales in the company’s latest filing. Another company may earn more from the particular product you have in mind."), matches[0].symbol] :
      [t("The industry label cannot separate these picks."),t("The selected companies share this classification, or more than one matches it. Product sales are needed to decide which has greater exposure."),
      t("Compare the share of sales each company earns from the product you care about.")];
  }
  if (priority === "risk") {
    const ranks=firms.map(c=>({c,cover:cashCover(c,now)}));
    const comparable = memoryPair || firms.every(c=>c.industry===firms[0].industry);
    if (!comparable || ranks.some(r=>r.cover===null)) return [t("There is no reliable resilience ranking here."),
      t("This comparison needs recent cash and short-term bills for every pick and reasonably similar businesses. Banks need a different financial test."),
      t("Compare the latest balance sheets and profits from the same downturn before choosing on financial strength.")];
    ranks.sort((a,b)=>b.cover-a.cover);
    const lossMaker=ranks[0].c;
    const profitable=ranks.slice(1).find(r=>Number.isFinite(r.c.margin) && r.c.margin>0);
    if (Number.isFinite(lossMaker.margin) && lossMaker.margin<0 && profitable)
      return [t("Cash and profits point in different directions."),
        t("{0} leads on cash coverage but lost money over the past year. {1} was profitable with less cash per unit of short-term bills.",lossMaker.ticker,profitable.c.ticker),
        t("Check how quickly the loss-making company spends its cash and when its debt comes due.")];
    if (Math.abs(ranks[0].cover-ranks[1].cover)<0.01) return [t("The cash cushions are effectively tied."),
      t("The two leading companies differ by less than one cent of cash per dollar of short-term bills."),
      t("Compare profits through a downturn and check the timing of large debt payments.")];
    return [t("{0} has the larger cash cushion.",ranks[0].c.ticker),
      t("For every 100 owed within a year, {0} held {1} in cash and short-term investments. {2} held {3}.",ranks[0].c.ticker,pickNumber(100*ranks[0].cover),ranks[1].c.ticker,pickNumber(100*ranks[1].cover)),
      memoryPair ? t("Both businesses lost money during the FY2023 downturn. Micron’s profit margin fell further. A cash cushion today covers only one part of that risk.") :
        t("Losses or heavy spending could use up that cash. A comparable downturn history would help test which business holds up better."), ranks[0].c.symbol];
  }
  const bands=reports.map(r=>priceRange(r,now));
  if (bands.some(b=>!b) || reports.some(r=>r.field!==reports[0].field)) return [t("There is too little comparable evidence to pick on price."),
    t("Each stock needs a recent quote, the same type of valuation multiple and enough peers to repeat the estimate after dropping one."),
    t("Check the valuation and excluded peers in each research desk before acting on the apparent gap.")];
  if (bands.every(b=>b.high<1)) return [t("None shows a discount to its peers."),
    t("Every pick trades above its peer estimate, including after each peer is removed in turn."),
    t("Faster sustainable growth could justify a premium. Recheck the comparison after earnings or a change in price.")];
  const order=bands.map((b,i)=>({...b,c:firms[i]})).sort((a,b)=>b.base-a.base);
  const [first,...others]=order;
  if (first.low>1 && others.every(b=>first.low>b.high)) return [t("{0} has the clearest discount to its peers.",first.c.ticker),
    t("Its peer estimate is {0} above the quote. Its advantage over the other picks survives every single-peer exclusion tested.",pickNumber(100*(first.base-1))+"%"),
    t("A discount can reflect weak prospects. Check whether profits and sales can support the valuation after the next earnings report."), first.c.symbol];
  return [t("The price comparison has no clear winner."),t("The estimates overlap after changing the peers, or the leading discount disappears. A small difference is a weak reason to choose."),
    t("Check the weakest peer match and see whether the next earnings report changes the gap.")];
}

function assessShortlist(reports, theme, now) {
  const business = decidePicks(reports, "business", theme, now);
  const price = decidePicks(reports, "price", theme, now);
  const risk = decidePicks(reports, "risk", theme, now);
  const fit = reports.find(r => r.issuer.symbol === business[3]);
  let priceLine = price[0], strengthLine = risk[0];
  let watch = business[2], watchLens = "business";
  if (fit) {
    const ticker = fit.issuer.ticker;
    const band = priceRange(fit, now);
    if (price[3] === business[3]) priceLine = pickText("{0} also has the clearest discount to its peers.", ticker);
    if (band && band.low < 1 && band.high > 1) {
      priceLine += " " + pickText("Depending on which peer is left out, {0} can look expensive or cheap at the same share price.", ticker);
    } else if (band) priceLine += " " + pickText("For {0}, the estimates range from {1} to {2} relative to its share price as peers are removed.", ticker, pickPct(band.low-1), pickPct(band.high-1));
    if (risk[3] === business[3]) strengthLine = pickText("{0} also has the largest cash cushion for bills due within a year.", ticker);
    if (risk[3]) strengthLine += " " + risk[1];
    if (band && band.high < 1) {
      watch = pickText("{0} trades above its peer estimate even when any one peer is left out. Check whether the next earnings report shows enough growth to justify that premium.", ticker);
      watchLens = "price";
    } else if (theme === "flash" && fit.issuer.symbol === "NASDAQ:SNDK") {
      watch = pickText("Sandisk could sell more storage and still earn less if flash prices fall. In its next earnings report, check selling prices alongside the amount of storage shipped.");
    } else if (theme === "working" && fit.issuer.symbol === "NASDAQ:MU") {
      watch = pickText("Demand for AI memory could grow while prices fall elsewhere in Micron’s business. At its next earnings report, check whether memory sales growth also lifts profit margins.");
    } else if (risk[3] && risk[3] !== business[3]) {
      watch = pickText("{0} fits the business idea, but another pick has more cash for near-term bills. Check cash and liabilities again in the next quarterly report.", ticker);
      watchLens = "risk";
    }
  }
  return {business, price, risk, priceLine, strengthLine, watch, watchLens};
}

function technicalPicks(firms, now) {
  const readings = firms.map(company => {
    const row = {...company.indicators, close:company.price,
      last_bar_update_time:Date.parse(company.quoted_at) / 1000};
    const [trend, guidance] = PeerTechnicals.outlook(row, now);
    return {company, row, trend, guidance};
  });
  let verdict;
  if (readings.some(r => r.trend === "Limited data" || r.trend === "Dated reading")) {
    verdict = [pickText("The timing comparison is incomplete."),
      pickText("At least one stock has missing or dated indicators. The available readings are shown below."),
      pickText("Run the comparison again when each stock has a recent price and all three indicators.")];
  } else {
    const rising = readings.filter(r => r.trend === "Uptrend");
    const aligned = rising.filter(r => r.row.RSI >= 50 && r.row.RSI < 70);
    const tickers = group => group.map(r => r.company.ticker).join(", ");
    const breakdown = readings.map(r => r.company.ticker + " · " + PeerUI.text(r.trend)).join(" / ");
    if (aligned.length) {
      verdict = [pickText("Uptrend with moderate momentum: {0}.", tickers(aligned)),
        pickText("These readings put the price above both moving averages, with RSI from 50 to below 70."),
        pickText("A close below the 20-day average can weaken an uptrend. Recheck momentum after the next close.")];
    } else if (rising.length) {
      verdict = [pickText("Trending up: {0}.", tickers(rising)),
        pickText("The averages point up, but RSI shows either a stretched rally or weak momentum. Check the reading for each stock."),
        pickText("Watch whether price holds its 20-day average and RSI settles between 50 and 70.")];
    } else {
      verdict = [pickText("None of these stocks is in a confirmed uptrend."), breakdown,
        pickText("Look for price to close above the 20-day average and for that average to move above the 50-day average.")];
    }
  }
  return {readings, verdict};
}

function mountPicks() {
  const $=id=>document.getElementById(id);
  const args=new URLSearchParams(location.search);
  if (window.PeerWeb && (args.has("id") || args.has("ticker"))) {
    location.replace("desk.html"+location.search+location.hash);
    return;
  }
  const form=$("picks-form"), inputs=Array.from(form.elements.stock), result=$("pick-result");
  const priority=$("priority"), themes=$("business-theme"), status=$("pick-status");
  let reports=[], busy=false, exampleTheme="";
  const make=(tag,content)=>{const n=document.createElement(tag); n.textContent=content; return n;};
  function link(label,url,external=false) {
    const a=make("a",PeerUI.text(label)); a.href=url;
    if(external){a.target="_blank";a.rel="noopener noreferrer";}
    return a;
  }
  function renderTechnicals(readings) {
    const cards = $("timing-cards");
    cards.replaceChildren();
    for (const {company, row, trend, guidance} of readings) {
      const card = make("article", "");
      card.className = "panel timing-card";
      card.append(make("h3", company.ticker), make("strong", PeerUI.text(trend)), make("p", PeerUI.text(guidance)));
      const values = make("dl", "");
      for (const [label, value] of [["Price", row.close], ["20-day SMA", row.SMA20],
        ["50-day SMA", row.SMA50], ["RSI (14)", row.RSI]]) {
        const isRSI = label === "RSI (14)";
        const valid = Number.isFinite(value) && (isRSI ? value >= 0 && value <= 100 : value > 0);
        const unit = !isRSI && company.currency ? " " + company.currency : "";
        values.append(make("dt", PeerUI.text(label)), make("dd", valid ? pickNumber(value) + unit : "—"));
      }
      card.append(values);
      if (company.quoted_at) card.append(make("small",
        pickText("Quote: {0}", company.quoted_at.slice(0,16).replace("T"," ")+" UTC")));
      cards.append(card);
    }
  }
  function render() {
    if(!reports.length) return;
    const firms=reports.map(r=>r.issuer), previous=themes.value;
    const memory=firms.length===2 && firms.every(c=>pickProfiles[c.symbol]?.history);
    themes.replaceChildren();
    if(memory) for(const [key,label] of [["working","Faster working memory for processors"],["flash","More storage for the data they produce"]])
      themes.add(new Option(PeerUI.text(label),key));
    if(firms.every(c=>pickProfiles[c.symbol]?.products))
      for(const product of new Set(firms.flatMap(c=>pickProfiles[c.symbol].products))) themes.add(new Option(PeerUI.text(product),"product:"+product));
    if (!memory) for(const industry of new Set(firms.map(c=>c.industry))) themes.add(new Option(industry,"industry:"+industry));
    if (themes.options.length > 1) {
      themes.add(new Option(PeerUI.text("Choose your idea…"),""), 0);
      themes.value = "";
    }
    if(Array.from(themes.options).some(o=>o.value===previous)) themes.value=previous;
    $("theme-question").textContent = PeerUI.text(memory ? "What do you expect AI demand to increase?" : "Which trend do you believe in?");
    const now=Date.now();
    const assessment=assessShortlist(reports,themes.value,now);
    $("overview-fit").textContent = assessment.business[0]+" "+assessment.business[1];
    $("overview-price").textContent = assessment.priceLine;
    $("overview-strength").textContent = assessment.strengthLine;
    $("overview-watch").textContent = assessment.watch;
    $("watch-link").dataset.lens = assessment.watchLens;
    const technical = technicalPicks(firms, now);
    const timingFirst = priority.value === "technical";
    const verdict = timingFirst ? technical.verdict : assessment[priority.value];
    ["pick-headline","pick-reason","pick-counter"].forEach((id,i)=>$(id).textContent=verdict[i]);
    $("timing-summary").textContent = timingFirst ? "" : technical.verdict[0];
    const timing = $("timing-title").parentElement;
    if (timingFirst) $("pick-counter").parentElement.after(timing);
    else $("pick-evidence").after(timing);
    renderTechnicals(technical.readings);
    const evidence=$("pick-evidence"); evidence.replaceChildren();
    for(const r of reports) {
      const c=r.issuer, profile=pickProfiles[c.symbol], card=make("article","");
      card.className="panel pick-company";
      card.append(make("small",c.symbol),make("h3",c.name),make("p",profile ? PeerUI.text(profile.business) : pickText("Listed industry: {0}.",c.industry)));
      if(profile) card.append(link(pickText("FY{0} company filing ↗",c.symbol==="NASDAQ:SNDK"?"2026":"2025"),profile.filing,true));
      if(priority.value==="business" && profile?.history && Number.isFinite(c.margin))
        card.append(make("p",pickText("Profit per 100 in sales over the past year: {0}.",pickNumber(c.margin))));
      if(priority.value==="risk"){
        const cover=cashCover(c,now);
        card.append(make("h4",PeerUI.text("Cash available for short-term bills")),make("p",cover===null ? PeerUI.text("Comparable figure unavailable.") :
          pickText("{0} per 1 due · Quarter ended {1}",pickNumber(cover),new Date(c.quarter_end*1000).toISOString().slice(0,10))));
        if(Number.isFinite(c.margin)) card.append(make("p",pickText("Profit per 100 in sales over the past year: {0}.",pickNumber(c.margin))));
        if(profile?.history) card.append(make("p",PeerUI.text(profile.history)),link("Downturn filing ↗",profile.historyUrl,true));
        else card.append(make("p",PeerUI.text("No verified downturn history in this comparison.")));
      }
      if(priority.value==="price"){
        const range=priceRange(r,now);
        card.append(make("h4",PeerUI.text("Peer estimate vs share price")));
        if(range) card.append(make("p",pickText("The share price is {0}. The peer estimate is {1} using {2}.",
          pickNumber(c.price)+" "+c.currency, pickNumber(r.scenarios[0].price)+" "+c.currency,PeerUI.text(r.metric))));
        card.append(make("p",range ?
          pickText("{0} at the peer median. Across peer exclusions: {1} to {2}.",pickPct(range.base-1),pickPct(range.low-1),pickPct(range.high-1)) :
          PeerUI.text("Comparable figure unavailable.")));
        if(r.field==="price_earnings_ttm" && range) card.append(make("p",pickText("If earnings fell 25% with the peer multiple fixed, the estimate would be {0} versus the quote.",pickPct(0.75*range.base-1))));
      }
      card.append(make("small",pickText("Quote: {0}",c.quoted_at ? c.quoted_at.slice(0,10) : "—")));
      const links=make("div",""); links.className="pick-links";
      const q=new URLSearchParams({ticker:c.symbol,id:r.id});
      links.append(link("Market data ↗",c.source,true),link("Open research desk →",(window.PeerWeb?"desk.html":"/compare")+"?"+q));
      card.append(links); evidence.append(card);
    }
    result.hidden=false;
  }
  function clear() { reports=[]; result.hidden=true; status.textContent=""; $("pick-choices").replaceChildren(); }
  inputs.forEach(input=>input.addEventListener("input",clear));
  themes.onchange=priority.onchange=render;
  for (const a of document.querySelectorAll(".pick-overview [data-lens]")) {
    a.onclick = event => {
      event.preventDefault();
      $("pick-details").open = true;
      priority.value = a.dataset.lens;
      render();
      const target = document.querySelector(a.hash);
      target.focus({preventScroll:true});
      target.scrollIntoView({block:"start"});
    };
  }
  document.addEventListener("peerset:language",render);
  async function submit(event) {
    event.preventDefault();
    if(busy) return;
    clear();
    const requestedTheme=exampleTheme;
    exampleTheme="";
    themes.replaceChildren();
    priority.value="business";
    $("pick-details").open=false;
    const entered=inputs.map(i=>i.value.trim().toUpperCase()).filter(Boolean);
    const duplicate=()=>PeerUI.text("Choose two or three different companies.");
    if(entered.length<2 || new Set(entered).size!==entered.length){status.textContent=duplicate();return;}
    busy=true; for(const input of inputs) input.readOnly=true;
    $("compare-picks").disabled=$("pick-example").disabled=true;
    status.textContent=PeerUI.text("Checking your companies and their peers…");
    try{
      const records=await Promise.all(entered.map(async ticker=>{
        const response=window.PeerWeb ? await PeerWeb.comparison(ticker,null) :
          await fetch("/api/compare?ticker="+encodeURIComponent(ticker),{method:"POST",headers:{"X-PeerSet":"dashboard"}});
        return response.json();
      }));
      const bad=records.findIndex(r=>r.error);
      if(bad>=0){
        for(const choice of records[bad].choices||[]){
          const button=make("button",choice.symbol+" · "+choice.name); button.type="button";
          button.onclick=()=>{inputs[bad].value=choice.symbol;form.requestSubmit();};
          $("pick-choices").append(button);
        }
        throw Error(entered[bad]+" · "+PeerUI.text(records[bad].error));
      }
      if(new Set(records.map(r=>r.issuer.company_id || r.issuer.symbol)).size!==records.length) throw Error(duplicate());
      if(requestedTheme) themes.add(new Option("",requestedTheme));
      reports=records; status.textContent="";render();
      $("overview-title").focus();
    } catch(err){status.textContent=PeerUI.text(err.message);}
    finally{busy=false; for(const input of inputs) input.readOnly=false; $("compare-picks").disabled=$("pick-example").disabled=false;}
  }
  form.onsubmit=submit;
  function runMemoryExample(theme) {
    inputs[0].value="MU";inputs[1].value="SNDK";inputs[2].value="";
    exampleTheme=theme;form.requestSubmit();
  }
  $("pick-example").onclick=()=>runMemoryExample("working");
  if (args.get("example") === "memory") runMemoryExample(args.get("theme")==="flash"?"flash":"working");
  else if (args.has("symbols")) {
    const symbols=args.get("symbols").trim().split(/[\s,，]+/).filter(Boolean);
    if (symbols.length >= 2 && symbols.length <= inputs.length && symbols.every(s=>s.length<=40)) {
      symbols.forEach((symbol,i)=>{inputs[i].value=symbol;});
      form.requestSubmit();
    } else status.textContent=PeerUI.text("Choose two or three different companies.");
  }
}
if(typeof document!=="undefined") mountPicks();
