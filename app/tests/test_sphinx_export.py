"""Das exportierte Projekt wird wirklich mit Sphinx gebaut."""
import io
import subprocess
import sys
import zipfile

import inventory
import sphinx_export
from conftest import SOURCE


def test_export_builds_without_warnings_and_includes_no_files(tmp_path):
    secret = tmp_path / "geheim.txt"
    secret.write_text("STRENG-GEHEIM")
    source = SOURCE + f'\n\ndef trick():\n    """```\n    ```{{include}} {secret.as_posix()}\n    ```\n    """\n'
    found = inventory.build({"shop/__init__.py": b"", "shop/cart.py": source.encode()})
    text = f"## Start\n\n```{{include}} {secret.as_posix()}\n```\n\n~~~ {{literalinclude}} {secret.as_posix()}\n~~~\n"
    project = {"name": 'Shop "\'\\ *neu*', **found, "pages": {"anwender": {"text": text}}}
    docs = tmp_path / "docs"
    zipfile.ZipFile(io.BytesIO(sphinx_export.build_zip(project, ["anwender"], True))).extractall(docs)
    run = subprocess.run([sys.executable, "-m", "sphinx", "-W", "--keep-going", "-b", "html", str(docs), str(tmp_path / "html")],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    pages = {p.relative_to(tmp_path / "html").as_posix(): p.read_text(encoding="utf-8") for p in (tmp_path / "html").rglob("*.html")}
    assert run.returncode == 0, run.stderr
    assert "Warenkorb" in pages["referenz/shop.cart.html"]
    assert not any("STRENG-GEHEIM" in html for html in pages.values())
