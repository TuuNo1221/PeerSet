"""Build the independently deployable public website from the shared PeerSet UI."""
import argparse
from pathlib import Path
from shutil import copyfile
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
    for asset in ("messages.js", "preferences.js", "app.js", "compare.js", "technicals.js", "styles.css"):
        text = text.replace('"/' + asset + '"', '"' + asset + '"')
    text = text.replace('href="/compare', 'href="index.html').replace('action="/compare"', 'action="index.html"')
    text = text.replace('href="/?', 'href="sector.html?').replace('href="/"', 'href="sector.html"')
    text = text.replace('class="brand" href="sector.html"', 'class="brand" href="index.html"')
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
    workflows = dest / ".github/workflows"
    site.mkdir(parents=True, exist_ok=True)
    workflows.mkdir(parents=True, exist_ok=True)
    for local, hosted in (("compare.html", "index.html"), ("index.html", "sector.html")):
        (site / hosted).write_text(page(local), "utf-8")
    for name in ("app.js", "compare.js", "technicals.js", "messages.js", "preferences.js", "styles.css"):
        copyfile(ROOT / "peerset/ui" / name, site / name)
    for name in ("worker.js", "web.js"):
        copyfile(HERE / name, site / name)
    pack(site / "engine.zip", ["peerset/" + n for n in ("__init__.py", "discovery.py", "market.py", "sectors.json", "peer_export.py", "export.py", "model.py", "templates/slide.pptx")], "browser_engine.py")
    pack(dest / ".github/sector-tools.zip", ["peerset/sector.py", "peerset/templates/model.xlsx", "cases/nexxen-adtech/case.json", "cases/nexxen-adtech/inputs.json"])
    copyfile(HERE / "pages.yml", workflows / "pages.yml")
    copyfile(HERE / "refresh.py", dest / ".github/refresh.py")
    copyfile(ROOT / "LICENSE", dest / "LICENSE")
    copyfile(HERE / "README.md", dest / "README.md")
    if db and not db.is_file():
        raise ValueError("The seed database does not exist.")
    publish(site / "data", SectorStore(db) if db else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--sector-db", type=Path, help="Seed only the two public sector snapshots")
    args = parser.parse_args()
    build(args.dest, args.sector_db)
