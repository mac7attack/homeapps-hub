"""Configuration app: the settings page, served only on this computer.

Run it bound to the host's loopback address (compose publishes 127.0.0.1:8095), and
never route it through a tunnel. As defense in depth it also refuses requests whose Host
header isn't localhost (blocks DNS rebinding) and requires a custom header on every
POST (blocks other websites from submitting the form in your browser).
"""
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, render_template, request

import config_store
import nutrislice
import render
from palettes import PALETTES

app = Flask(__name__)
app.json.ensure_ascii = False

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _hostname(value, has_scheme=False):
    value = (value or "").strip()
    if not value:
        return ""
    try:
        return (urlparse(value if has_scheme else f"//{value}").hostname or "").lower()
    except ValueError:
        return ""


@app.before_request
def local_only():
    if _hostname(request.host) not in LOCAL_HOSTS:
        return Response("The configuration page only answers on localhost.", status=403, mimetype="text/plain")
    if request.method == "POST":
        if request.headers.get("X-HomeApps") != "1" or not request.is_json:
            return Response("Forbidden", status=403, mimetype="text/plain")
        origin = request.headers.get("Origin")
        if origin is not None and _hostname(origin, has_scheme=True) not in LOCAL_HOSTS:
            return Response("Forbidden", status=403, mimetype="text/plain")
    return None


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Cache-Control", "no-store")
    return resp


@app.route("/healthz")
def healthz():
    return Response("ok", mimetype="text/plain")


@app.route("/favicon.ico")
def favicon():
    return Response(status=204)


@app.route("/")
def index():
    cfg = config_store.load()
    rows = cfg["links"] + [None] * (config_store.MAX_LINKS - len(cfg["links"]))
    return render_template(
        "admin.html",
        cfg=cfg,
        rows=rows,
        palettes=PALETTES,
        icons=config_store.ICONS,
        placements=config_store.PLACEMENTS,
        saved=config_store.config_mtime() is not None,
    )


@app.route("/api/config", methods=["POST"])
def save_config():
    clean, errors = config_store.validate(request.get_json(silent=True))
    if errors:
        return jsonify({"ok": False, "errors": errors}), 400
    try:
        config_store.save(clean)
    except OSError as e:
        return jsonify({"ok": False, "errors": {"_": f"Couldn't write the config file: {e.strerror}. "
                                                     "Check that the data folder is writable."}}), 500
    return jsonify({"ok": True, "config": clean})


@app.route("/api/nutrislice/schools")
def schools():
    """Step 1: list a district's schools (from a district code or a pasted Nutrislice link)."""
    try:
        district, hint = nutrislice.parse_district_input(request.args.get("q", ""))
        found = nutrislice.list_schools(district)
    except nutrislice.NutrisliceError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    return jsonify({"ok": True, "district": district, "school_hint": hint,
                    "schools": [{"name": s["name"], "slug": s["slug"]} for s in found]})


@app.route("/api/nutrislice/school")
def school():
    """Step 2: the chosen school's menu types (to pick breakfast and lunch)."""
    district = request.args.get("district", "").strip().lower()
    slug = request.args.get("slug", "").strip().lower()
    try:
        info = nutrislice.school_menu_types(district, slug)
    except nutrislice.NutrisliceError as e:
        return jsonify({"ok": False, "error": str(e)}), 400
    return jsonify({"ok": True, "school": info})


@app.route("/preview/<any(parents, kids, menus):page>", strict_slashes=False)
def preview(page):
    """Shows the saved pages exactly as visitors will see them."""
    cfg = config_store.load()
    if page == "menus":
        if not render.menus_ready(cfg):
            return Response("School Menus is off or no school is selected yet.", mimetype="text/plain")
        return render.render_menus(cfg, request.args.get("week"), prefix="/preview")
    return render.render_hub(cfg, page, prefix="/preview")
