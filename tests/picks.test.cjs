const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const code = readFileSync(path.join(__dirname, "../peerset/ui/picks.js"), "utf8");
const decide = vm.runInNewContext(code+"\ndecidePicks", {PeerUI:{locale:"en",text:s=>s}});
const now = Date.UTC(2026,11,5);
test("timing keeps tied picks, flags extended momentum and withholds comparisons with stale data",()=>{
  const indicators=readFileSync(path.join(__dirname,"../peerset/ui/technicals.js"),"utf8");
  const compare=vm.runInNewContext(indicators+"\n"+code+"\ntechnicalPicks",{PeerUI:{locale:"en",text:s=>s}});
  const firm={ticker:"AAA",price:100,quoted_at:new Date(now).toISOString(),indicators:{SMA20:95,SMA50:90,RSI:50}};
  const other={...firm,ticker:"BBB"};
  assert.match(compare([firm,other],now).verdict[0],/AAA, BBB/);
  assert.match(compare([firm,{...other,indicators:{...firm.indicators,RSI:70}}],now).verdict[0],/AAA\.$/);
  assert.match(compare([{...firm,price:85},{...other,price:80}],now).verdict[0],/None/);
  assert.match(compare([{...firm,price:85},{...other,indicators:{...firm.indicators,RSI:73}}],now).verdict[0],/Trending up: BBB/);
  for(const partial of [{...other,indicators:{}},{...other,quoted_at:"2020-01-01"}])
    assert.match(compare([firm,partial],now).verdict[0],/incomplete/);
});
function stock(ticker, prices, extra={}) {
  return {issuer:{ticker,symbol:"NASDAQ:"+ticker,industry:"Semiconductors",price:100,
    quoted_at:new Date(now).toISOString(),quarter_end:now/1000-86400,cash:100,
    current_liabilities:100,...extra},field:"price_earnings_ttm",peers:[{},{},{}],
    scenarios:prices.map(price=>({price}))};
}
test("the two memory businesses switch order with the actual product thesis",()=>{
  const r=[stock("MU",[]),stock("SNDK",[])];
  assert.match(decide(r,"business","working",now)[0],/Micron/);
  assert.match(decide(r.reverse(),"business","flash",now)[0],/Sandisk/);
  assert.match(decide([stock("A",[]),stock("B",[])],"business","industry:Semiconductors",now)[0],/cannot separate/);
});
test("overview reconciles business fit with price and cash using the same snapshot",()=>{
  const overview=vm.runInNewContext(code+"\nassessShortlist",{PeerUI:{locale:"en",text:s=>s}});
  const mu=stock("MU",[80,85,90,95],{cash:200});
  const sandisk=stock("SNDK",[125,120,129,131]);
  const a=overview([mu,sandisk],"working",now);
  assert.equal(a.business[3],mu.issuer.symbol);
  assert.match(a.priceLine,/SNDK/);
  assert.match(a.strengthLine,/MU also/);
  assert.equal(a.watchLens,"price");
  assert.match(a.watch,/next earnings/);
  const b=overview([mu,sandisk],"flash",now);
  assert.match(b.priceLine,/SNDK also/);
  assert.match(b.strengthLine,/MU has/);
  assert.match(b.watch,/selling prices/);
  const none=overview([mu,sandisk],"",now+365*86400000);
  assert.equal(none.business[3],undefined);
  assert.match(none.priceLine,/too little/);
  assert.match(none.strengthLine,/no reliable/);
});
test("resilience uses cash coverage and declines unsupported comparisons",()=>{
  const a=stock("A",[],{cash:0}), b=stock("B",[]);
  assert.match(decide([a,b],"risk","",now)[0],/^B has/);
  assert.match(decide([stock("X",[],{cash:120,margin:-10}),stock("Y",[],{margin:4})],"risk","",now)[0],/different directions/);
  for(const patch of [{quarter_end:0},{cash:null},{industry:"Banks"},{sector:"Finance"}])
    assert.match(decide([a,stock("B",[],patch)],"risk","",now)[0],/no reliable/);
});
test("price preference must survive exclusions for every pick",()=>{
  const a=stock("A",[125,120,126,132]), b=stock("B",[95,92,100,102]);
  assert.match(decide([a,b],"price","",now)[0],/^A has/);
  assert.match(decide([a,b,stock("C",[113,105,126,111])],"price","",now)[0],/no clear winner/);
  assert.match(decide([stock("X",[94,97,98,96]),stock("Y",[82,84,81,80])],"price","",now)[0],/^None/);
  for(const invalid of [stock("X",[]),stock("Y",[90,null,95,93]),{...b,field:"price_book_fq"},stock("B",[100,105,97,100],{quoted_at:"2010-01-01"})])
    assert.match(decide([a,invalid],"price","",now)[0],/too little/);
});
