"""Loading, validating and saving the site configuration (data/config.json)."""
import copy
import json
import os
import re
import tempfile

from palettes import DEFAULT_PALETTE, PALETTES

CONFIG_PATH = os.getenv("HOMEAPPS_CONFIG", "/data/config.json")
MAX_LINKS = 10
PLACEMENTS = {"grid": "Grid", "above": "Above Grid", "below": "Below Grid"}
PAGES = ("parents", "kids", "menus")

# Emoji offered in the Icon dropdown ("" means no icon).
ICONS = [
    "📚", "📖", "🎧", "🎵", "🎬", "📺", "🎮", "🧩", "🎨", "📷",
    "🔬", "🧪", "🌍", "🗺️", "🍎", "🍕", "🛒", "🏠", "🗂️", "📅",
    "✅", "⚔️", "🧹", "💡", "🌦️", "🚀", "⭐", "🏒", "⚽", "🏈",
    "🏀", "⚾", "💬", "🔒",
]

DEFAULT_CONFIG = {
    "version": 1,
    "palette": DEFAULT_PALETTE,
    "parents_title": "Parents Hub",
    "kids_title": "Kids Hub",
    "kids_enabled": True,
    "hostnames": {"parents": "", "kids": "", "menus": ""},
    "links": [],
    "menus": {
        "enabled": False,
        "title": "School Menus",
        "subtitle": "",
        "icon": "🍎",
        "placement": "below",
        "kids": True,
        "district": "",
        "school_slug": "",
        "school_name": "",
        "breakfast_slug": "",
        "breakfast_name": "",
        "lunch_slug": "",
        "lunch_name": "",
    },
}

URL_RE = re.compile(r"^https?://[^\s<>\"'`]+$", re.IGNORECASE)
HOST_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
DISTRICT_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,120}$")


def defaults():
    return copy.deepcopy(DEFAULT_CONFIG)


def load():
    """Return the saved config merged over the defaults (defaults if no file yet)."""
    cfg = defaults()
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
    except (FileNotFoundError, ValueError):
        return cfg
    clean, _ = validate(saved)
    return clean


def config_mtime():
    try:
        return os.stat(CONFIG_PATH).st_mtime
    except OSError:
        return None


def save(cfg):
    folder = os.path.dirname(CONFIG_PATH) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".config-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _text(value, limit):
    return str(value or "").strip()[:limit]


def _bool(value):
    return value is True or str(value).lower() in ("true", "1", "on", "yes")


def validate(raw):
    """Return (clean_config, errors). Errors are {"field": "message"} for the form."""
    raw = raw if isinstance(raw, dict) else {}
    cfg = defaults()
    errors = {}

    palette = str(raw.get("palette", DEFAULT_PALETTE))
    cfg["palette"] = palette if palette in PALETTES else DEFAULT_PALETTE
    cfg["parents_title"] = _text(raw.get("parents_title"), 40) or DEFAULT_CONFIG["parents_title"]
    cfg["kids_title"] = _text(raw.get("kids_title"), 40) or DEFAULT_CONFIG["kids_title"]
    cfg["kids_enabled"] = _bool(raw.get("kids_enabled", True))

    hostnames = raw.get("hostnames") if isinstance(raw.get("hostnames"), dict) else {}
    for page in PAGES:
        host = _text(hostnames.get(page), 253).lower()
        host = re.sub(r"^https?://", "", host).rstrip("/")
        if host and not HOST_RE.match(host):
            errors[f"hostnames.{page}"] = "Enter a hostname like hub.example.com (no https:// or path)."
            host = ""
        cfg["hostnames"][page] = host
    used = [h for h in cfg["hostnames"].values() if h]
    if len(used) != len(set(used)):
        errors["hostnames"] = "Each page needs a different hostname."

    links = raw.get("links") if isinstance(raw.get("links"), list) else []
    for i, link in enumerate(links[:MAX_LINKS]):
        if not isinstance(link, dict):
            continue
        title = _text(link.get("title"), 40)
        url = _text(link.get("url"), 400)
        if url.lower() in ("http://", "https://"):
            url = ""
        if not title and not url:
            continue  # an empty row
        icon = str(link.get("icon", ""))
        placement = str(link.get("placement", "grid"))
        entry = {
            "active": _bool(link.get("active", True)),
            "icon": icon if icon in ICONS else "",
            "title": title,
            "subtitle": _text(link.get("subtitle"), 60),
            "url": url,
            "placement": placement if placement in PLACEMENTS else "grid",
            "kids": _bool(link.get("kids", False)),
        }
        if not title:
            errors[f"links.{i}.title"] = "Every link needs a title."
        if not URL_RE.match(url):
            errors[f"links.{i}.url"] = "Enter a full link starting with https:// or http://."
        cfg["links"].append(entry)

    m = raw.get("menus") if isinstance(raw.get("menus"), dict) else {}
    menus = cfg["menus"]
    menus["enabled"] = _bool(m.get("enabled", False))
    menus["title"] = _text(m.get("title"), 40) or DEFAULT_CONFIG["menus"]["title"]
    menus["subtitle"] = _text(m.get("subtitle"), 60)
    icon = str(m.get("icon", "🍎"))
    menus["icon"] = icon if icon in ICONS else ""
    placement = str(m.get("placement", "below"))
    menus["placement"] = placement if placement in PLACEMENTS else "below"
    menus["kids"] = _bool(m.get("kids", True))
    for key, pattern in (("district", DISTRICT_RE), ("school_slug", SLUG_RE),
                         ("breakfast_slug", SLUG_RE), ("lunch_slug", SLUG_RE)):
        value = _text(m.get(key), 125).lower()
        menus[key] = value if value and pattern.match(value) else ""
    for key in ("school_name", "breakfast_name", "lunch_name"):
        menus[key] = _text(m.get(key), 100)
    if menus["enabled"]:
        if not (menus["district"] and menus["school_slug"]):
            errors["menus.school"] = "Search for and select a school, or turn School Menus off."
        elif not (menus["breakfast_slug"] or menus["lunch_slug"]):
            errors["menus.meals"] = "Choose a breakfast menu, a lunch menu, or both."

    return cfg, errors
