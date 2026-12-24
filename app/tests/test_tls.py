"""KI-Server mit internem Zertifikat: echter HTTPS-Server mit eigener Zertifizierungsstelle."""
import asyncio
import json
import ssl
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import trustme

import llm
from llm.client import LLMSettings


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = json.dumps({"data": [{"id": "gemma4"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


@pytest.fixture(scope="module")
def url():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    trustme.CA().issue_cert("localhost").configure_cert(context)
    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"https://localhost:{server.server_port}/v1"
    server.shutdown()
    server.server_close()


def test_unknown_certificate_is_rejected_with_hint(url):
    assert "LLM_VERIFY_TLS=false" in asyncio.run(llm.check(LLMSettings(url, "gemma4")))["llm"]


def test_verify_off_accepts_certificate(url):
    assert asyncio.run(llm.check(LLMSettings(url, "gemma4", verify_tls=False)))["llm"] == "ok"
