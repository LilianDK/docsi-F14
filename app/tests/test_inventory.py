import pytest

import inventory
from conftest import SOURCE, make_zip


def test_code_is_read_but_never_executed():
    modules = inventory.build({"evil.py": b"raise SystemExit('ausgefuehrt')"})["modules"]
    assert modules[0]["name"] == "evil"


def test_signatures_and_visibility():
    items = {i["name"]: i for i in inventory.build({"cart.py": SOURCE.encode()})["modules"][0]["items"]}
    assert items["Cart.add"]["signature"] == "def add(self, price: float, *, count: int=1) -> None"
    assert items["total"]["signature"].startswith("async def total(")
    assert items["Cart.add"]["kind"] == "Methode" and not items["Cart._secret"]["public"]


def test_coverage_counts_only_public_elements():
    result = inventory.coverage(inventory.build({"cart.py": SOURCE.encode()})["modules"])
    assert (result["documented"], result["total"]) == (3, 4)
    assert [m["name"] for m in result["missing"]] == ["cart.total"]


def test_archive_root_is_removed_and_foreign_code_skipped():
    data = make_zip({"p-main/a.py": "", "p-main/pkg/__init__.py": "", "p-main/.venv/x.py": "", "p-main/node_modules/y.py": ""})
    files, _ = inventory.read_sources([("p.zip", data)], 1000)
    assert sorted(files) == ["a.py", "pkg/__init__.py"]


def test_package_root_is_kept():
    files, _ = inventory.read_sources([("p.zip", make_zip({"pkg/__init__.py": "", "pkg/a.py": ""}))], 1000)
    assert "pkg/a.py" in files


def test_broken_file_is_reported_and_rest_kept():
    found = inventory.build({"ok.py": b"", "kaputt.py": b"def ("})
    assert len(found["modules"]) == 1 and "kaputt.py" in found["notes"][0]


def test_limits_and_errors():
    with pytest.raises(inventory.InventoryError, match="zu groß"):
        inventory.read_sources([("p.zip", make_zip({"a.py": "#" * 2000}))], 1000)
    with pytest.raises(inventory.InventoryError, match="ZIP"):
        inventory.read_sources([("p.zip", b"nein")], 1000)
    with pytest.raises(inventory.InventoryError, match="Keine"):
        inventory.build({})
