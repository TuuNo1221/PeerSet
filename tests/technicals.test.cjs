const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const code = readFileSync(path.join(__dirname, "../peerset/ui/technicals.js"), "utf8");
const { points, outlook, investmentPlan } = vm.runInNewContext(code + "\nPeerTechnicals;");
const now = 1796346901000;
const quote = {close:120, SMA20:115, SMA50:108, RSI:58, last_bar_update_time:now/1000};

test("the thesis identifies a direction reversal and incomplete omission coverage", () => {
  const {thesis} = vm.runInNewContext(code + "\nPeerTechnicals;", {PeerUI:{locale:"en", text:s=>s}});
  const report = {issuer:{price:100,currency:"USD"}, peers:[{}, {}, {}], scenarios:[
    {price:110}, {exclude:"EX:A",price:130,change_pct:18.18},
    {exclude:"EX:B",price:99,change_pct:-10}, {exclude:"EX:C",price:105,change_pct:-4.55}]};
  assert.match(thesis(report), /EX:A has the largest effect/);
  assert.match(thesis(report), /Excluding EX:B changes the valuation signal/);
  report.scenarios[2].price = null;
  assert.match(thesis(report), /too few usable peers/);
  report.scenarios = [];
  assert.match(thesis(report), /no usable peer estimate/);
});

const levels = {...quote, currency:"USD", "Pivot.M.Classic.S1":100,
  "Pivot.M.Classic.Middle":110,"Pivot.M.Classic.R1":130,"Pivot.M.Classic.R2":150};
test("buy and sale levels reflect trend, nearby prices and available coverage", () => {
  const up = investmentPlan(levels, now);
  assert.deepEqual([up.mode, up.entry, up.sell], ["pullback",110,130]);
  assert.equal(investmentPlan({...levels,RSI:71},now).extended,true);
  const weak = investmentPlan({...levels,SMA20:122,RSI:42},now);
  assert.deepEqual([weak.mode,weak.entry,weak.sell],["breakout",130,150]);
  assert.equal(investmentPlan({...levels,close:130},now).entry,130);
  assert.equal(investmentPlan({...levels,close:170},now).sell,undefined);
  assert.ok(investmentPlan({...levels,close:170,SMA20:180},now).message);
  assert.ok(investmentPlan(quote,now).message);
  assert.ok(investmentPlan({...quote,currency:"USD","Pivot.M.Classic.Middle":110},now).message);
  assert.ok(investmentPlan({...levels,RSI:null},now).message);
  assert.ok(investmentPlan(levels,now+8*86400000).message);
  assert.ok(investmentPlan(null,now).message);
});

test("price references use historical opens and leave missing periods empty", () => {
  const result = points({close:120, "Perf.Y":20, "Perf.W":-20, "Perf.6M":null, "Perf.3M":-100, "Perf.1M":0});
  assert.deepEqual(Array.from(result), [100,null,null,120,150,120]);
  assert.ok(points({close:null}).every(p=>p===null));
});
test("timing guidance requires a fresh, complete market reading", () => {
  assert.equal(outlook(quote,now)[0],"Uptrend");
  assert.equal(outlook({...quote,close:75,SMA20:100,RSI:41},now)[0],"Downtrend");
  assert.equal(outlook({...quote,SMA20:122},now)[0],"Mixed trend");
  for (const stamp of [0, now/1000 - 8*86400, now/1000 + 3600]) {
    assert.equal(outlook({...quote,last_bar_update_time:stamp},now)[0],"Dated reading");
  }
  for(const rsi of [null, undefined, 102]) assert.equal(outlook({...quote,RSI:rsi},now)[0],"Limited data");
  assert.match(outlook({...quote,RSI:70},now)[1],/at least 70/);
  assert.match(outlook({...quote,RSI:30},now)[1],/30 or lower/);
});
