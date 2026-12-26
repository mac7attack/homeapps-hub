"""Public app: serves the Parents hub, Kids hub and School Menus pages. Read-only.

Pages are always available at /parents, /kids and /menus. A hostname assigned to a page
on the config page also serves that page at "/". Any other hostname serves the Parents
hub at "/".
"""
import threading
from urllib.parse import urlparse

from flask import Flask, Response, abort, request

import config_store
import render

app = Flask(__name__)
app.json.ensure_ascii = False

_state = {"mtime": object(), "cfg": None}
_lock = threading.Lock()


def current_config():
    """The saved config, re-read only when data/config.json changes."""
    mtime = config_store.config_mtime()
    with _lock:
        if mtime != _state["mtime"]:
            _state["cfg"] = config_store.load()
            _state["mtime"] = mtime
        return _state["cfg"]


def serve(page):
    cfg = current_config()
    if page == "kids" and not cfg["kids_enabled"]:
        abort(404)
    if page == "menus":
        if not render.menus_ready(cfg):
            abort(404)
        resp = Response(render.render_menus(cfg, request.args.get("week")), mimetype="text/html")
    else:
        resp = Response(render.render_hub(cfg, page), mimetype="text/html")
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    # These pages have no scripts, so allow none.
    resp.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
        "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    )
    return resp


@app.route("/healthz")
def healthz():
    return Response("ok", mimetype="text/plain")


@app.route("/favicon.ico")
def favicon():
    return Response(status=204)  # pages use an inline emoji favicon


def _request_host():
    try:
        return (urlparse(f"//{(request.host or '').strip()}").hostname or "").lower()
    except ValueError:
        return ""


@app.route("/")
def root():
    host = _request_host()
    cfg = current_config()
    for page, assigned in cfg["hostnames"].items():
        if assigned and assigned == host:
            return serve(page)
    return serve("parents")


@app.route("/<any(parents, kids, menus):page>", strict_slashes=False)
def by_path(page):
    return serve(page)
