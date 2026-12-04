"""Refresh only public sector observations and their matching dated downloads."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")), "utf-8")


def publish(data, source=None):
    from peerset.export import export_case
    from peerset.market import SECTORS, collect
    from peerset.sector import SectorStore, differences, valuation_case, valuation_view

    data.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        store = SectorStore(Path(tmp) / "public.sqlite3")
        for sector in SECTORS:
            dest = data / (sector + ".json")
            previous = json.loads(dest.read_text("utf-8"))["snapshot"] if dest.exists() else None
            if source:
                snap = source.read(sector)
            else:
                snap = collect(sector, previous)
                if previous and not any("fetched" in r["status"].values() for r in snap["companies"]):
                    snap = previous
            if not snap or not any(r.get("quote") for r in snap["companies"]):
                raise RuntimeError(f"No publishable sector snapshot for {sector}")
            for row in snap["companies"]:
                row.pop("errors", None)
            changes = snap.get("changes") if source or snap is previous else differences(previous, snap)
            snap = store.refresh(sector, lambda *_: snap)
            snap["changes"] = changes
            view = valuation_view(snap)
            write_json(dest, {"snapshot":snap, "history":[], "valuation":view})
            if view.get("result"):
                for omitted in view["peers"]:
                    files = export_case(valuation_case(snap), tmp, omitted)
                    with ZipFile(data / f"{sector}-{omitted}.zip", "w", ZIP_DEFLATED) as archive:
                        for key in ("workbook", "slide"):
                            file = Path(files[key])
                            archive.write(file, file.name)
                        archive.writestr("snapshot.json", json.dumps(snap, ensure_ascii=False))
            else:
                for obsolete in data.glob(f"{sector}-*.zip"):
                    obsolete.unlink()
        write_json(data / "desk.json", store.desk_overview())


if __name__ == "__main__":
    root = Path.cwd()
    with TemporaryDirectory() as tmp:
        for name in (root / "public/engine.zip", root / ".github/sector-tools.zip"):
            with ZipFile(name) as archive:
                archive.extractall(tmp)
        sys.path.insert(0, tmp)
        publish(root / "public/data")
