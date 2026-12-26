"""Unit tests for homeapps-hub (stdlib unittest + Flask test client)."""
import datetime
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app")))

import admin
import config_store
import hub
import nutrislice
import render


def sample_config():
    cfg = config_store.defaults()
    cfg["parents_title"] = "Family Hub"
    cfg["kids_title"] = "Kids Space"
    cfg["hostnames"] = {
        "parents": "hub.example.com",
        "kids": "kids.example.com",
        "menus": "menus.example.com",
    }
    cfg["links"] = [
        {
            "active": True,
            "icon": "📚",
            "title": "Library",
            "subtitle": "Books & audio",
            "url": "https://books.example.com",
            "placement": "grid",
            "kids": True,
        },
        {
            "active": True,
            "icon": "🔒",
            "title": "Admin Tool",
            "subtitle": "Parents only",
            "url": "https://tool.example.com",
            "placement": "above",
            "kids": False,
        },
        {
            "active": False,
            "icon": "🎬",
            "title": "Hidden",
            "subtitle": "",
            "url": "https://hidden.example.com",
            "placement": "grid",
            "kids": True,
        },
    ]
    cfg["menus"].update({
        "enabled": True,
        "title": "School Menus",
        "icon": "🍕",
        "placement": "below",
        "kids": True,
        "district": "yourdistrict",
        "school_slug": "your-school",
        "school_name": "Your School",
        "breakfast_slug": "breakfast",
        "breakfast_name": "Breakfast",
        "lunch_slug": "lunch",
        "lunch_name": "Lunch",
    })
    return cfg


class ConfigStoreTests(unittest.TestCase):
    def test_defaults_on_empty_or_invalid_input(self):
        cfg, errors = config_store.validate(None)
        self.assertEqual(errors, {})
        self.assertEqual(cfg, config_store.defaults())

    def test_choice_fallbacks_and_empty_menu_icon(self):
        cfg, errors = config_store.validate({
            "palette": "unknown",
            "menus": {"icon": "", "placement": "invalid"},
        })
        self.assertEqual(errors, {})
        self.assertEqual(cfg["palette"], "midnight")
        self.assertEqual(cfg["menus"]["icon"], "")
        self.assertEqual(cfg["menus"]["placement"], "below")

    def test_hostnames_normalized_and_unique(self):
        cfg, errors = config_store.validate({
            "hostnames": {
                "parents": "https://Hub.Example.com/",
                "kids": "bad host/path",
                "menus": "hub.example.com",
            }
        })
        self.assertEqual(cfg["hostnames"]["parents"], "hub.example.com")
        self.assertIn("hostnames.kids", errors)
        self.assertIn("hostnames", errors)

    def test_links_validation_skips_empty_and_preserves_row_index(self):
        cfg, errors = config_store.validate({
            "links": [
                {"title": "", "url": "https://"},
                {"title": "", "url": "javascript:alert(1)"},
                {"title": "Good", "url": "https://app.example.com", "icon": "bogus", "placement": "bogus"},
            ]
        })
        self.assertIn("links.1.title", errors)
        self.assertIn("links.1.url", errors)
        self.assertEqual(len(cfg["links"]), 2)
        self.assertEqual(cfg["links"][1]["icon"], "")
        self.assertEqual(cfg["links"][1]["placement"], "grid")

    def test_menus_validation_requires_school_and_meal_when_enabled(self):
        _, errors = config_store.validate({"menus": {"enabled": True}})
        self.assertIn("menus.school", errors)
        _, errors = config_store.validate({
            "menus": {"enabled": True, "district": "yourdistrict", "school_slug": "your-school"}
        })
        self.assertIn("menus.meals", errors)


class NutrisliceTests(unittest.TestCase):
    def setUp(self):
        with nutrislice._lock:
            nutrislice._cache.clear()

    def test_parse_district_input(self):
        self.assertEqual(nutrislice.parse_district_input("YourDistrict"), ("yourdistrict", ""))
        self.assertEqual(
            nutrislice.parse_district_input("https://yourdistrict.nutrislice.com/menu/your-school/lunch"),
            ("yourdistrict", "your-school"),
        )
        self.assertEqual(
            nutrislice.parse_district_input("yourdistrict.api.nutrislice.com/menu/your-school"),
            ("yourdistrict", "your-school"),
        )
        with self.assertRaises(nutrislice.NutrisliceError):
            nutrislice.parse_district_input("https://example.com/menu/foo")
        with self.assertRaises(nutrislice.NutrisliceError):
            nutrislice.parse_district_input("   ")

    def test_school_menu_types_reuses_district_cache(self):
        payload = [
            {
                "name": "Your School",
                "slug": "your-school",
                "active_menu_types": [{"name": "Lunch", "slug": "lunch"}],
            }
        ]
        with mock.patch.object(nutrislice, "_get_json", return_value=payload) as mocked:
            schools = nutrislice.list_schools("yourdistrict")
            info = nutrislice.school_menu_types("yourdistrict", "your-school")
        self.assertEqual(len(schools), 1)
        self.assertEqual(info["menu_types"], [{"name": "Lunch", "slug": "lunch"}])
        self.assertEqual(mocked.call_count, 1)

    def test_school_menu_types_rejects_invalid_slug(self):
        with self.assertRaises(nutrislice.NutrisliceError):
            nutrislice.school_menu_types("yourdistrict", "../bad")

    def test_fetch_week_validates_and_retries_empty_weeks(self):
        monday = datetime.date(2026, 9, 7)
        with mock.patch.object(nutrislice, "_get_json") as mocked:
            self.assertEqual(nutrislice.fetch_week("bad/dist", "your-school", "lunch", monday), {})
            mocked.assert_not_called()

        empty_payload = {"days": [{"date": "2026-09-07", "menu_items": []}]}
        full_payload = {
            "days": [{
                "date": "2026-09-07",
                "menu_items": [
                    {"is_section_title": True, "text": "Entree"},
                    {"food": {"name": "Pizza"}},
                ],
            }]
        }
        with mock.patch.object(nutrislice, "_get_json", side_effect=[empty_payload, full_payload]) as mocked:
            now = nutrislice.time.monotonic()
            with mock.patch.object(nutrislice.time, "monotonic", side_effect=lambda: now):
                self.assertEqual(nutrislice.fetch_week("yourdistrict", "your-school", "lunch", monday), {})
                self.assertEqual(nutrislice.fetch_week("yourdistrict", "your-school", "lunch", monday), {})
                self.assertEqual(mocked.call_count, 1)  # an empty week is remembered briefly
                now += nutrislice.FAILED_WEEK_CACHE_SECONDS + 1
                result = nutrislice.fetch_week("yourdistrict", "your-school", "lunch", monday)
                cached = nutrislice.fetch_week("yourdistrict", "your-school", "lunch", monday)
        self.assertEqual(mocked.call_count, 2)
        self.assertEqual(result, cached)
        self.assertEqual(result["2026-09-07"], [
            {"section": "Entree", "name": None},
            {"section": None, "name": "Pizza"},
        ])


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.cfg_path = os.path.join(self.tmpdir.name, "config.json")
        self.old_path = config_store.CONFIG_PATH
        config_store.CONFIG_PATH = self.cfg_path
        hub._state["mtime"] = object()
        hub._state["cfg"] = None
        config_store.save(sample_config())
        self.hub_client = hub.app.test_client()
        self.admin_client = admin.app.test_client()

    def tearDown(self):
        config_store.CONFIG_PATH = self.old_path
        hub._state["mtime"] = object()
        hub._state["cfg"] = None
        self.tmpdir.cleanup()

    def test_hub_routes_hostnames_and_headers(self):
        r = self.hub_client.get("/healthz")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.text, "ok")
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")

        r = self.hub_client.get("/", headers={"Host": "hub.example.com"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Family Hub", r.text)
        self.assertIn("Admin Tool", r.text)
        self.assertNotIn("Hidden", r.text)
        self.assertIn("https://kids.example.com/", r.text)
        self.assertIn("https://menus.example.com/", r.text)

        r = self.hub_client.get("/", headers={"Host": "kids.example.com"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Kids Space", r.text)
        self.assertIn("Library", r.text)
        self.assertNotIn("Admin Tool", r.text)

        with mock.patch.object(nutrislice, "fetch_week", return_value={}) as mocked:
            r = self.hub_client.get("/", headers={"Host": "menus.example.com"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("🍕 School Menus", r.text)
        self.assertEqual(mocked.call_count, 2)

    def test_hub_404_when_disabled_and_live_reload(self):
        cfg = sample_config()
        cfg["kids_enabled"] = False
        cfg["menus"]["enabled"] = False
        cfg["parents_title"] = "<script>alert(1)</script>"
        config_store.save(cfg)
        # Ensure mtime advances even on fast filesystems
        st = os.stat(self.cfg_path)
        os.utime(self.cfg_path, (st.st_atime, st.st_mtime + 2))

        self.assertEqual(self.hub_client.get("/kids").status_code, 404)
        self.assertEqual(self.hub_client.get("/menus").status_code, 404)
        r = self.hub_client.get("/parents")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("<script>alert(1)</script>", r.text)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", r.text)

    def test_admin_security_defenses(self):
        self.assertEqual(self.admin_client.get("/", headers={"Host": "evil.example.com"}).status_code, 403)
        self.assertEqual(self.admin_client.get("/", headers={"Host": "[::1]:8095"}).status_code, 200)

        # Missing X-HomeApps header
        r = self.admin_client.post(
            "/api/config",
            headers={"Host": "localhost:8095", "Origin": "http://localhost:8095"},
            json=sample_config(),
        )
        self.assertEqual(r.status_code, 403)

        # Foreign Origin & userinfo-spoofed Origin & null Origin
        for bad_origin in ("https://evil.example.com", "http://localhost@evil.example.com", "null", ""):
            r = self.admin_client.post(
                "/api/config",
                headers={
                    "Host": "localhost:8095",
                    "X-HomeApps": "1",
                    "Origin": bad_origin,
                },
                json=sample_config(),
            )
            self.assertEqual(r.status_code, 403, f"Expected 403 for Origin={bad_origin!r}")

        # Valid save updates file
        updated = sample_config()
        updated["parents_title"] = "Updated Hub"
        r = self.admin_client.post(
            "/api/config",
            headers={
                "Host": "localhost:8095",
                "X-HomeApps": "1",
                "Origin": "http://localhost:8095",
            },
            json=updated,
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.get_json()["ok"])
        self.assertEqual(config_store.load()["parents_title"], "Updated Hub")

    def test_preview_links_stay_in_preview(self):
        r = self.admin_client.get("/preview/parents", headers={"Host": "localhost:8095"})
        self.assertEqual(r.status_code, 200)
        self.assertIn('href="/preview/kids"', r.text)
        self.assertIn('href="/preview/menus"', r.text)
        self.assertNotIn("https://kids.example.com/", r.text)

        with mock.patch.object(nutrislice, "fetch_week", return_value={}):
            r = self.admin_client.get("/preview/menus", headers={"Host": "localhost:8095"})
        self.assertEqual(r.status_code, 200)
        self.assertIn('href="/preview/parents"', r.text)
        self.assertIn('href="/preview/kids"', r.text)

    def test_public_pages_allow_no_scripts(self):
        r = hub.app.test_client().get("/parents")
        self.assertIn("default-src 'none'", r.headers["Content-Security-Policy"])
        self.assertNotIn("script-src", r.headers["Content-Security-Policy"])
        self.assertNotIn("<script", r.text)


if __name__ == "__main__":
    unittest.main()
