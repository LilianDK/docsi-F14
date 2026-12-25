"""Bilder im Text: hochladen, säubern, einfrieren, exportieren."""
import io
import zipfile

import figures
from conftest import release, write
from test_sphinx_export import build

SVG = b"""<?xml version="1.0"?><!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="40" height="20" onload="boese()" content="&lt;mxfile&gt;url(x)&lt;/mxfile&gt;">
<style>@import url(https://fremd.example/a.css); .a { fill: red }</style><script>boese()</script>
<a href="javascript:boese()"><rect class="a" width="40" height="20" fill="url(#g)" onclick="boese()"/></a>
<image xlink:href="https://fremd.example/x.png"/><rect style="fill:url(https://fremd.example/y)"/>
<foreignObject><div xmlns="http://www.w3.org/1999/xhtml">Text</div></foreignObject></svg>"""


def send(client, project, data, book="kern"):
    return client.post(f"{project}/books/{book}/images", files={"file": ("x", data)})


def block(image, title="Aufbau", descr="Zwei Kästen"):
    return f"```bild\ndatei: {image}\ntitel: {title}\nbeschreibung: {descr}\n```"


def test_svg_loses_everything_that_acts():
    clean = figures.clean_svg(SVG).decode()
    assert not any(x in clean for x in ("boese", "fremd.example", "<script", "javascript"))
    assert "<mxfile>" in clean.replace("&lt;", "<").replace("&gt;", ">") and 'fill="url(#g)"' in clean and "Text" in clean
    assert figures.clean_svg(b'<!DOCTYPE svg [<!ENTITY a "aa">]><svg xmlns="http://www.w3.org/2000/svg">&a;</svg>') is None
    assert figures.clean_svg(b"<svg") is None and figures.clean_svg(b"<html/>") is None


def test_picture_is_frozen_with_the_release(client, project, member, tmp_path):
    image = send(client, project, SVG).json()["id"]
    assert send(client, project, b"<html></html>").status_code == 400
    got = client.get(f"{project}/books/kern/images/{image}")
    assert got.headers["content-type"].startswith("image/svg+xml") and "sandbox" in got.headers["content-security-policy"] and b"boese" not in got.content
    write(client, project, "kern-installation", f"Davor.\n\n{block(image)}\n\nDanach.")
    reader = member("Leo", kern=1)
    assert reader.get(f"{project}/books/kern/images/{image}").status_code == 404   # noch in keinem Release
    first = release(client, project)
    assert reader.get(f"{project}/books/kern/images/{image}").status_code == 200
    data = client.get(f"{project}/books/kern/export?release={first}").content
    assert f"bilder/{image}.svg" in zipfile.ZipFile(io.BytesIO(data)).namelist()
    page = build(data, tmp_path)["kapitel/kern-installation.html"]
    assert 'alt="Zwei Kästen"' in page and "Abbildung 1: Aufbau" in page and "Danach." in page

    other = send(client, project, SVG.replace(b"40", b"50")).json()["id"]
    write(client, project, "kern-installation", f"Davor.\n\n{block(other)}\n\nDanach.", rev=1)
    changes = client.get(f"{project}/releases/{release(client, project)}").json()["changes"]["list"]
    assert changes[0]["lines"] == [[{"op": "", "t": "Ein Bild wurde ausgetauscht."}]]


def test_missing_picture_does_not_break_the_export(client, project, tmp_path):
    write(client, project, "kern-installation", block("0" * 32, "Weg [x](y)"))
    page = build(client.get(f"{project}/books/kern/export").content, tmp_path)["kapitel/kern-installation.html"]
    assert "Weg [x](y) fehlt." in page


def test_drawio_is_shut_in(client):
    page = client.get("/vendor/drawio/index.html")
    assert page.status_code == 200 and "sandbox allow-scripts" in page.headers["content-security-policy"] and "allow-same-origin" not in page.headers["content-security-policy"]
    assert "sandbox" not in client.get("/").headers["content-security-policy"]
