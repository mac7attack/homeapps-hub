"""Builds the hub and menu pages from the configuration. Shared by both apps."""
from concurrent.futures import ThreadPoolExecutor
import datetime
import os
from zoneinfo import ZoneInfo

from flask import render_template

import nutrislice
from palettes import DEFAULT_PALETTE, PALETTES

TZ = ZoneInfo(os.getenv("TZ", "America/New_York"))
MAX_WEEK_OFFSET = 26


def palette(cfg):
    return PALETTES.get(cfg["palette"], PALETTES[DEFAULT_PALETTE])


def page_url(cfg, page, prefix=""):
    """Link to a page: its own hostname if one is set (outside preview), otherwise its path."""
    host = cfg["hostnames"].get(page)
    if host and not prefix:
        return f"https://{host}/"
    return f"{prefix}/{page}"


def menus_ready(cfg):
    m = cfg["menus"]
    return bool(m["enabled"] and m["district"] and m["school_slug"] and (m["breakfast_slug"] or m["lunch_slug"]))


def hub_items(cfg, page, prefix=""):
    """Visible items for a hub page, grouped by placement, each with its tile gradient."""
    items = []
    m = cfg["menus"]
    if menus_ready(cfg) and (page == "parents" or m["kids"]):
        items.append({
            "title": m["title"],
            "subtitle": m["subtitle"] or m["school_name"],
            "url": page_url(cfg, "menus", prefix),
            "icon": m["icon"],
            "placement": m["placement"],
        })
    for link in cfg["links"]:
        if link["active"] and (page == "parents" or link["kids"]):
            items.append(dict(link))

    tiles = palette(cfg)["tiles"]
    groups = {"above": [], "grid": [], "below": []}
    for i, item in enumerate(items):
        item["g1"], item["g2"] = tiles[i % len(tiles)]
        groups[item["placement"]].append(item)
    return groups


def render_hub(cfg, page, prefix=""):
    groups = hub_items(cfg, page, prefix)
    is_kids = page == "kids"
    return render_template(
        "hub.html",
        page=page,
        p=palette(cfg),
        title=cfg["kids_title"] if is_kids else cfg["parents_title"],
        subtitle="Tap where you want to go!" if is_kids else "",
        favicon="🚀" if is_kids else "🏠",
        above=groups["above"],
        grid=groups["grid"],
        below=groups["below"],
        switch_url=page_url(cfg, "kids", prefix) if (not is_kids and cfg["kids_enabled"]) else "",
        kids_title=cfg["kids_title"],
    )


def _format_range(mon, fri):
    if mon.year != fri.year:
        return f"{mon:%b} {mon.day}, {mon.year} – {fri:%b} {fri.day}, {fri.year}"
    if mon.month == fri.month:
        return f"{mon:%b} {mon.day} – {fri.day}, {fri.year}"
    return f"{mon:%b} {mon.day} – {fri:%b} {fri.day}, {fri.year}"


def render_menus(cfg, week_arg, prefix=""):
    m = cfg["menus"]
    try:
        offset = int(week_arg or 0)
    except ValueError:
        offset = 0
    offset = max(-MAX_WEEK_OFFSET, min(MAX_WEEK_OFFSET, offset))

    today = datetime.datetime.now(TZ).date()
    base_monday = today - datetime.timedelta(days=today.weekday())
    if today.weekday() >= 5:  # weekend: show the coming week
        base_monday += datetime.timedelta(days=7)
    monday = base_monday + datetime.timedelta(weeks=offset)
    friday = monday + datetime.timedelta(days=4)

    meal_defs = [
        (label, emoji, m[f"{key}_slug"])
        for key, label, emoji in (("breakfast", "Breakfast", "🥞"), ("lunch", "Lunch", "🍕"))
        if m[f"{key}_slug"]
    ]
    if len(meal_defs) > 1:
        with ThreadPoolExecutor(max_workers=len(meal_defs)) as pool:
            weeks = list(pool.map(
                lambda d: nutrislice.fetch_week(m["district"], m["school_slug"], d[2], monday),
                meal_defs,
            ))
    else:
        weeks = [nutrislice.fetch_week(m["district"], m["school_slug"], d[2], monday) for d in meal_defs]
    meals = [{"label": label, "emoji": emoji, "week": week}
             for (label, emoji, _), week in zip(meal_defs, weeks)]

    days = []
    for i in range(5):
        d = monday + datetime.timedelta(days=i)
        iso = d.isoformat()
        days.append({
            "weekday": f"{d:%A}",
            "short_date": f"{d:%b} {d.day}",
            "is_today": d == today,
            "meals": [{"label": x["label"], "emoji": x["emoji"], "rows": x["week"].get(iso, [])} for x in meals],
        })

    footer = []
    if cfg["kids_enabled"]:
        footer.append({"label": f"🚀 {cfg['kids_title']}", "url": page_url(cfg, "kids", prefix)})
    footer.append({"label": f"🏠 {cfg['parents_title']}", "url": page_url(cfg, "parents", prefix)})

    return render_template(
        "menus.html",
        p=palette(cfg),
        title=m["title"],
        icon=m["icon"],
        favicon=m["icon"] or "🍎",
        school_name=m["school_name"],
        days=days,
        offset=offset,
        min_offset=-MAX_WEEK_OFFSET,
        max_offset=MAX_WEEK_OFFSET,
        range_label=_format_range(monday, friday),
        footer=footer,
        calendar_url=nutrislice.calendar_url(m["district"], m["school_slug"]),
    )
