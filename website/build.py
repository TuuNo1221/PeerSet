"""Build the Pages artifact from the shared PeerSet UI and saved watchlists."""
import argparse
from pathlib import Path
from shutil import copyfile, copytree
import sys
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from peerset.sector import SectorStore
from refresh import publish


def pack(dest, names, extra=None):
    with ZipFile(dest, "w", ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(ROOT / name, name)
        if extra:
            archive.write(HERE / extra, extra)


def page(name):
    text = (ROOT / "peerset/ui" / name).read_text("utf-8")
    for asset in ("messages.js", "preferences.js", "app.js", "compare.js", "picks.js", "home.js", "technicals.js", "styles.css"):
        text = text.replace('"/' + asset + '"', '"' + asset + '"')
    text = text.replace('href="/compare', 'href="desk.html').replace('action="/compare"', 'action="desk.html"')
    text = text.replace('href="/picks', 'href="picks.html').replace('href="/sector"', 'href="sector.html"')
    text = text.replace('action="/picks"', 'action="picks.html"')
    text = text.replace('href="/?', 'href="sector.html?').replace('href="/"', 'href="index.html"')
    if name == "home.html":
        text = text.replace('data-sector-route="/sector"', 'data-sector-route="sector.html"')
    else:
        text = text.replace('</head>', '  <script src="web.js"></script>\n  </head>')
    if name == "index.html":
        start = text.index('<label class="auto"')
        end = text.index('</button>', start) + len('</button>')
        text = text[:start] + '<input type="checkbox" id="auto" hidden /><button id="refresh" class="primary">Reload published data</button>' + text[end:]
        text = text.replace('<label class="snapshot"', '<label hidden class="snapshot"')
        text = text.replace('<p id="description">', '<p>Watchlists update after the US close on trading weekdays.</p><p id="description">')
    return text


def build(dest, db):
    site = dest / "public"
    site.mkdir(parents=True, exist_ok=True)
    for local, hosted in (("home.html", "index.html"), ("picks.html", "picks.html"), ("compare.html", "desk.html"), ("index.html", "sector.html")):
        (site / hosted).write_text(page(local), "utf-8")
    for name in ("app.js", "compare.js", "picks.js", "home.js", "technicals.js", "messages.js", "preferences.js", "styles.css"):
        copyfile(ROOT / "peerset/ui" / name, site / name)
    for name in ("worker.js", "web.js"):
        copyfile(HERE / name, site / name)
    pack(site / "engine.zip", ["peerset/" + n for n in ("__init__.py", "discovery.py", "market.py", "sectors.json", "peer_export.py", "export.py", "model.py", "templates/slide.pptx")], "browser_engine.py")
    if db:
        if not db.is_file():
            raise ValueError("The seed database does not exist.")
        publish(site / "data", SectorStore(db))
    else:
        copytree(HERE / "data", site / "data", dirs_exist_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--sector-db", type=Path, help="Seed only the two public sector snapshots")
    args = parser.parse_args()
    build(args.dest, args.sector_db)
