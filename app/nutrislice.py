"""Nutrislice API access: district school lists and weekly menus.

Nutrislice has no nationwide search. Each school district has its own code, the first
part of its menu site's address (for <code>.nutrislice.com). Given a district code:
  1. GET https://<code>.api.nutrislice.com/menu/api/schools/ lists every school in the
     district, with each school's active menu types (Breakfast, Lunch, ...).
  2. GET .../menu/api/weeks/school/<school>/menu-type/<menu>/<yyyy>/<mm>/<dd>/
     returns one week of a menu.
"""
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from config_store import DISTRICT_RE, SLUG_RE

SCHOOLS_URL = "https://{district}.api.nutrislice.com/menu/api/schools/"
WEEK_URL = ("https://{district}.api.nutrislice.com/menu/api/weeks/school/{school}"
            "/menu-type/{menu}/{y}/{m:02d}/{d:02d}/")
CALENDAR_URL = "https://{district}.nutrislice.com/menu/{school}"
SCHOOLS_CACHE_SECONDS = 3600
WEEK_CACHE_SECONDS = 1800
FAILED_WEEK_CACHE_SECONDS = 120

_cache = {}
_lock = threading.Lock()


class NutrisliceError(Exception):
    """A user-facing problem talking to Nutrislice."""


def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "homeapps-hub/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _cached(key, seconds, loader):
    now = time.monotonic()
    with _lock:
        hit = _cache.get(key)
        if hit and now < hit[0]:
            return hit[1]
    value = loader()
    now = time.monotonic()
    with _lock:
        for k in [k for k, v in _cache.items() if now >= v[0]]:
            del _cache[k]
        _cache[key] = (now + seconds, value)
    return value


def parse_district_input(text):
    """Accept a district code or any Nutrislice link. Returns (district, school_slug_hint)."""
    text = (text or "").strip().lower()
    if not text:
        raise NutrisliceError("Enter your district's Nutrislice code or paste a Nutrislice menu link.")
    school_hint = ""
    if "nutrislice.com" in text or "/" in text or "." in text:
        url = text if "://" in text else "https://" + text
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or ""
        match = re.match(r"^([a-z0-9-]+)\.(?:api\.)?nutrislice\.com$", host)
        if not match:
            raise NutrisliceError("That link isn't a Nutrislice address (it should look like yourdistrict.nutrislice.com).")
        district = match.group(1)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] == "menu" and SLUG_RE.match(parts[1]):
            school_hint = parts[1]
    else:
        district = text
    if not DISTRICT_RE.match(district):
        raise NutrisliceError("A district code uses only letters, numbers and dashes.")
    return district, school_hint


def list_schools(district):
    """First query: every school in the district, with its menu types."""
    if not DISTRICT_RE.match(district or ""):
        raise NutrisliceError("Invalid district code.")

    def load():
        try:
            data = _get_json(SCHOOLS_URL.format(district=district))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NutrisliceError(f"No Nutrislice district named “{district}” was found.") from e
            raise NutrisliceError(f"Nutrislice returned an error ({e.code}). Try again later.") from e
        except Exception as e:
            raise NutrisliceError("Couldn't reach Nutrislice. Check the internet connection and try again.") from e
        if not isinstance(data, list):
            raise NutrisliceError(f"No Nutrislice district named “{district}” was found.")
        schools = []
        for s in data:
            if not (s.get("slug") and s.get("name")):
                continue
            menus = [{"name": t.get("name", ""), "slug": t.get("slug", "")}
                     for t in s.get("active_menu_types") or [] if t.get("slug")]
            schools.append({"name": s["name"], "slug": s["slug"], "menu_types": menus})
        schools.sort(key=lambda s: s["name"].lower())
        return schools

    return _cached(("schools", district), SCHOOLS_CACHE_SECONDS, load)


def school_menu_types(district, school_slug):
    """Second query: the chosen school's breakfast/lunch menu types."""
    if not SLUG_RE.match(school_slug or ""):
        raise NutrisliceError("Invalid school slug.")
    for school in list_schools(district):
        if school["slug"] == school_slug:
            return school
    raise NutrisliceError("That school wasn't found in the district any more. Search again.")


def _parse_items(menu_items):
    items = []
    for entry in menu_items:
        if entry.get("is_section_title") and entry.get("text"):
            items.append({"section": entry["text"], "name": None})
        elif entry.get("food") and entry["food"].get("name"):
            items.append({"section": None, "name": entry["food"]["name"]})
        elif entry.get("text"):
            items.append({"section": None, "name": entry["text"]})
    return items


def fetch_week(district, school, menu, monday):
    """One week of one menu as {"YYYY-MM-DD": [items]}. Returns {} on any failure."""
    if not (DISTRICT_RE.match(district or "") and SLUG_RE.match(school or "") and SLUG_RE.match(menu or "")):
        return {}
    key = ("week", district, school, menu, monday.isoformat())

    def load():
        payload = _get_json(WEEK_URL.format(district=district, school=school, menu=menu,
                                            y=monday.year, m=monday.month, d=monday.day))
        by_date = {}
        for day in payload.get("days", []):
            if day.get("date"):
                by_date[day["date"]] = _parse_items(day.get("menu_items", []))
        if not any(by_date.values()):
            raise ValueError("empty week")  # handled below
        return by_date

    # Remember empty and failed weeks briefly, so repeated visits to the public page
    # don't each send Nutrislice another request or tie up the server waiting.
    failed_key = ("failed", *key)
    with _lock:
        failed = _cache.get(failed_key)
        if failed and time.monotonic() < failed[0]:
            return {}
    try:
        return _cached(key, WEEK_CACHE_SECONDS, load)
    except Exception:
        with _lock:
            _cache[failed_key] = (time.monotonic() + FAILED_WEEK_CACHE_SECONDS, {})
        return {}


def calendar_url(district, school):
    return CALENDAR_URL.format(district=district, school=school)
