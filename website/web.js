// Transport for the public website. The loopback dashboard uses its own HTTP API.
window.PeerWeb = (() => {
  const storage = "peerset.web.comparisons.v1";
  let reports;
  try { reports = JSON.parse(localStorage.getItem(storage)) || []; } catch { reports = []; }
  if (!Array.isArray(reports)) reports = [];
  let worker, sequence = 0;
  const pending = new Map();
  function stop() {
    worker?.terminate();
    worker = undefined;
    for (const job of pending.values()) {
      clearTimeout(job.timer);
      job.reject(new Error("The browser valuation engine could not load. Please retry."));
    }
    pending.clear();
  }
  function run(method, value) {
    if (!worker) {
      worker = new Worker("worker.js");
      worker.onerror = stop;
      worker.onmessage = ({data}) => {
        const job = pending.get(data.id);
        if (!job) return;
        clearTimeout(job.timer);
        pending.delete(data.id);
        if (data.error) job.reject(new Error(data.error));
        else job.resolve(data.result);
      };
    }
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      pending.set(id, {resolve, reject, timer:setTimeout(stop, 120000)});
      worker.postMessage({id, method, value});
    });
  }
  const json = (value, status=200) => new Response(JSON.stringify(value), {status});
  async function comparison(ticker, id) {
    const saved = id && reports.find(r => r.id === id);
    if (saved) return json(saved);
    if (id && !ticker) return json({error:"Saved comparison expired. Run the ticker again."}, 404);
    const report = await run("lookup", ticker);
    if (report.error) return json(report, 400);
    return save(report);
  }
  function save(report) {
    report.id = crypto.randomUUID();
    reports = [report, ...reports].slice(0, 50);
    try { localStorage.setItem(storage, JSON.stringify(reports)); } catch {}
    return json(report);
  }
  async function desk() {
    const response = await fetch("data/desk.json", {cache:"no-cache"});
    if (!response.ok) return response;
    const menu = await response.json();
    const seen = new Set();
    menu.recent = [];
    for (const r of reports) {
      if (seen.has(r.issuer.symbol)) continue;
      seen.add(r.issuer.symbol);
      menu.recent.push({id:r.id, ...r.issuer, checked:r.checked, metric:r.metric,
        implied:r.scenarios[0]?.price, median:r.scenarios[0]?.median});
      if (menu.recent.length === 5) break;
    }
    return json(menu);
  }
  function bindExport(link, report) {
    link.href = "#download";
    link.onclick = async event => {
      event.preventDefault();
      try {
        const bytes = await run("export", JSON.stringify(report));
        const url = URL.createObjectURL(new Blob([bytes], {type:"application/zip"}));
        const a = document.createElement("a");
        a.href = url;
        a.download = "PeerSet-" + report.issuer.ticker.replace(/[^a-z0-9.-]/gi,"_") + ".zip";
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 30000);
      } catch (error) {
        document.getElementById("status").textContent = PeerUI.text(error.message);
      }
    };
  }
  async function revise(report, symbols) {
    return save(await run("revise", JSON.stringify({report, symbols})));
  }
  return {comparison, revise, desk, bindExport,
    snapshot: sector => fetch("data/" + encodeURIComponent(sector) + ".json", {cache:"no-cache"})};
})();
