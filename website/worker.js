// Python runs off the UI thread so typing, translations and charts stay responsive.
const runtime = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/";
let ready;
async function start() {
  importScripts(runtime + "pyodide.js");
  const py = await loadPyodide({indexURL: runtime});
  const response = await fetch("engine.zip");
  if (!response.ok) throw new Error("The valuation engine could not load.");
  py.FS.writeFile("engine.zip", new Uint8Array(await response.arrayBuffer()));
  py.runPython("from zipfile import ZipFile\nZipFile('engine.zip').extractall()\nfrom browser_engine import lookup, download, revise");
  return py;
}
self.marketScan = (body) => {
  const xhr = new XMLHttpRequest();
  xhr.open("POST", "https://scanner.tradingview.com/global/scan", false);
  xhr.timeout = 18000;
  xhr.setRequestHeader("Content-Type", "text/plain");
  xhr.send(body);
  if (xhr.status !== 200) throw new Error("Market screener unavailable");
  return xhr.responseText;
};
self.onmessage = async ({data}) => {
  try {
    const py = await (ready ||= start());
    py.globals.set("value", data.value);
    if (data.method === "lookup") {
      self.postMessage({id:data.id, result:JSON.parse(py.runPython("lookup(value)"))});
    } else if (data.method === "revise") {
      self.postMessage({id:data.id, result:JSON.parse(py.runPython("revise(value)"))});
    } else {
      py.runPython("download(value)");
      const bytes = py.FS.readFile("export.zip");
      py.FS.unlink("export.zip");
      self.postMessage({id:data.id, result:bytes}, [bytes.buffer]);
    }
  } catch (error) {
    console.error(error);
    self.postMessage({id:data.id, error:"The browser valuation engine could not load. Please retry."});
    ready = undefined;
  }
};
