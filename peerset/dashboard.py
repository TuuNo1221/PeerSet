"""Loopback research application. All public data retrieval goes through the sector store."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

from .export import export_case
from .discovery import Ambiguous, compare_ticker, revise_report
from .peer_export import export_report
from .market import SECTORS
from .sector import SectorStore, valuation_case, valuation_view

STATIC = Path(__file__).with_name("ui")
ASSETS = {"/": ("home.html","text/html"), "/home.js": ("home.js","text/javascript"), "/app.js": ("app.js","text/javascript"),
          "/picks": ("picks.html","text/html"), "/picks.js": ("picks.js","text/javascript"),
          "/sector": ("index.html","text/html"),
          "/messages.js": ("messages.js","text/javascript"), "/preferences.js": ("preferences.js","text/javascript"),
          "/compare": ("compare.html","text/html"), "/compare.js": ("compare.js","text/javascript"),
          "/technicals.js": ("technicals.js","text/javascript"), "/styles.css": ("styles.css","text/css")}


def make_handler(store):
    class Dashboard(BaseHTTPRequestHandler):
        def send_data(self, status, data, mime="application/json", download=None):
            if mime == "application/json":
                data = json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + ("; charset=utf-8" if mime.startswith("text/") else ""))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' https://scanner.tradingview.com; frame-src https://s.tradingview.com; frame-ancestors 'none'")
            if download:
                self.send_header("Content-Disposition", f'attachment; filename="{download}"')
            self.end_headers()
            self.wfile.write(data)

        def handle_route(self, method):
            port = self.server.server_port
            allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
            if self.headers.get("Host") not in allowed:
                return self.send_data(403, {"error":"Use the local dashboard address."})
            if method == "POST" and (self.headers.get("X-PeerSet") != "dashboard" or
                    self.headers.get("Origin") not in (None, "http://" + self.headers["Host"])):
                return self.send_data(403,{"error":"Refresh from the dashboard."})
            url = urlsplit(self.path)
            args = {key:values[0] for key, values in parse_qs(url.query).items()}
            sector = args.get("sector","adtech")
            try:
                if method == "GET" and url.path in ASSETS:
                    route = "/sector" if url.path == "/" and "sector" in args else url.path
                    file, mime = ASSETS[route]
                    return self.send_data(200,(STATIC/file).read_bytes(),mime)
                if method == "GET" and url.path == "/api/sectors":
                    return self.send_data(200, {k:v["name"] for k,v in SECTORS.items()})
                if method == "GET" and url.path == "/api/desk":
                    return self.send_data(200,store.desk_overview())
                if url.path == "/api/compare" and method == "POST":
                    return self.send_data(200,store.save_comparison(compare_ticker(args.get("ticker",""))))
                if url.path == "/api/comparison/revise" and method == "POST":
                    record = store.comparison(args.get("id", ""))
                    if not record:
                        return self.send_data(404, {"error":"Saved comparison expired. Run the ticker again."})
                    result = revise_report(record, args.get("peers", "").split(","))
                    return self.send_data(200, store.save_comparison(result))
                if method == "GET" and url.path in ("/api/comparison","/api/comparison/export"):
                    record=store.comparison(args.get("id",""))
                    if not record:
                        return self.send_data(404,{"error":"Saved comparison expired. Run the ticker again."})
                    if url.path.endswith("/export"):
                        return self.send_data(200,export_report(record),"application/zip","PeerSet-comparison.zip")
                    return self.send_data(200,record)
                if url.path == "/api/refresh" and method == "POST":
                    snap = store.refresh(sector)
                elif url.path == "/api/snapshot" and method == "GET":
                    snap = store.read(sector,args.get("id"))
                elif url.path == "/api/export" and method == "GET":
                    snap = store.read(sector,args["id"])
                    if not snap:
                        return self.send_data(404,{"error":"Snapshot expired."})
                    case = valuation_case(snap)
                    with TemporaryDirectory() as tmp:
                        files = export_case(case,tmp,args.get("exclude"))
                        buf = BytesIO()
                        with ZipFile(buf,"w",ZIP_DEFLATED) as package:
                            for key in ("workbook","slide"):
                                p = Path(files[key])
                                package.write(p,p.name)
                            package.writestr("snapshot.json",json.dumps(snap,indent=2))
                    return self.send_data(200,buf.getvalue(),"application/zip",f"PeerSet-{sector}-{case.meta['valuation_date']}.zip")
                else:
                    return self.send_data(404,{"error":"Unknown route."})
                if snap is None:
                    if args.get("id"):
                        return self.send_data(404,{"error":"Snapshot expired."})
                    return self.send_data(200, {"snapshot":None, "history":[]})
                return self.send_data(200, {"snapshot":snap,"history":store.history(sector),"valuation":valuation_view(snap)})
            except Ambiguous as exc:
                return self.send_data(409,{"error":str(exc),"choices":exc.choices})
            except (ValueError, KeyError) as exc:
                return self.send_data(400,{"error":str(exc)})

        def do_GET(self):
            self.handle_route("GET")

        def do_POST(self):
            self.handle_route("POST")
    return Dashboard


def serve_dashboard(port, open_browser=False):
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port),make_handler(SectorStore()))
    except OSError:
        if open_browser and port:
            from urllib.request import urlopen
            import webbrowser
            url = f"http://127.0.0.1:{port}/"
            try:
                with urlopen(url + "api/sectors", timeout=2) as reply:
                    existing = json.load(reply)
            except (OSError,ValueError):
                existing = None
            if existing == {k:v["name"] for k,v in SECTORS.items()}:
                webbrowser.open(url)
                return
        raise
    with server as http:
        url = f"http://127.0.0.1:{http.server_port}/"
        print(f"PeerSet sector research  {url}", flush=True)
        if open_browser:
            import webbrowser
            webbrowser.open(url)
        http.serve_forever()
