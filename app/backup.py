"""Datenbank im laufenden Betrieb sichern: python backup.py data/docsi.db sicherung 14

Legt docsi-<Zeit>.db an, prüft die Kopie und behält die neuesten. Eine kaputte Kopie ersetzt nie eine gute.
"""
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path


def backup(source: Path, folder: Path, keep: int) -> Path:
    if not source.is_file():
        raise SystemExit(f"{source} gibt es nicht.")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"docsi-{datetime.now():%Y-%m-%d-%H%M%S}.db"
    part = target.with_suffix(".teil")
    part.unlink(missing_ok=True)
    with closing(sqlite3.connect(source, timeout=60)) as old, closing(sqlite3.connect(part)) as new:
        old.backup(new)
        if new.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("Die Kopie ist beschädigt, ältere Sicherungen bleiben.")
    part.replace(target)
    for file in sorted(folder.glob("docsi-????-??-??-??????.db"))[:-max(1, keep)]:
        file.unlink()
    return target


if __name__ == "__main__":
    print("Gesichert:", backup(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 14))
