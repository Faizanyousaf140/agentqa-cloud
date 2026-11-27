"""Loopback-only checkout fixture for the bundled QA checks."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

SHIPPING_CENTS = 500


def quote(quantity: int) -> int:
    if not 0 <= quantity <= 10:
        raise ValueError("Enter a quantity from 0 to 10.")
    # Deliberate demo regression: an empty cart should not be charged for shipping.
    return quantity * 1200 + SHIPPING_CENTS


PAGE = b"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Demo checkout</title>
<style>body{font:18px system-ui;margin:48px;max-width:36rem} input,button{font:inherit;margin:8px 0}</style>
<h1>Demo checkout</h1><p>Sample item, $12.00 each. Standard shipping is $5.00.</p>
<form><label>Quantity <input name="quantity" type="number" value="1" required></label>
<button>Get total</button></form><p role="status"></p>
<script>document.querySelector('form').onsubmit=async(event)=>{
 event.preventDefault(); const form=new FormData(event.currentTarget);
 const response=await fetch('/quote?'+new URLSearchParams(form)); const data=await response.json();
 document.querySelector('[role=status]').textContent=data.error??`Total: $${(data.total_cents/100).toFixed(2)}`;
};</script></html>"""


class DemoHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            self.respond(200, "text/html; charset=utf-8", PAGE)
            return
        if url.path != "/quote":
            self.send_error(404)
            return
        try:
            quantity = int(parse_qs(url.query).get("quantity", [""])[0])
            response = {"total_cents": quote(quantity)}
        except ValueError:
            self.respond(400, "application/json", b'{"error":"Enter a quantity from 0 to 10."}')
        else:
            self.respond(200, "application/json", json.dumps(response).encode())

    def respond(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        pass


def demo_server():
    return ThreadingHTTPServer(("127.0.0.1", 0), DemoHandler)
