"""Website aus einem Release: Was js/website.js mitgibt, gibt es, und nichts darin zeigt nach außen."""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"
SOURCE = (STATIC / "js/website.js").read_text(encoding="utf-8")


def _list(name: str) -> list[str]:
    return re.findall(r'"([^"]+)"', re.search(rf"{name}: \[([^\]]*)\]", SOURCE)[1])


def test_every_file_exists():
    files = [f"css/{n}.css" for n in _list("STYLES")] + _list("SCRIPTS") + ["website/stil.css", "website/hell-dunkel.js", "design/bilder/symbol.svg"]
    files += [f"design/schriften/{n}-LIZENZ.txt" for n in ("lesen", "bedienung")]
    assert len(files) > 10 and not [f for f in files if not (STATIC / f).is_file()]


def test_no_server_and_no_other_address():
    for file in [*(STATIC / "website").iterdir(), *(STATIC / n for n in _list("SCRIPTS"))]:
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"https?://|\bfetch\(|XMLHttpRequest|\bimport\b", text), file.name
        assert not re.search(r"#[0-9a-fA-F]{6}\b|rgb\(", text), f"{file.name}: Farben stehen in design/theme.css"
