from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.middleware import LoginRequiredMiddleware
from django.contrib.auth.models import Permission
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils.html import escape

from .catalog import load_atlas
from .models import Game, Location
from .planning import default_state, recommend
from .views import home


@override_settings(ALLOWED_HOSTS=["testserver"])
class AtlasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.atlas = load_atlas()
        cls.profile = cls.atlas["profiles"]["palworld"]

    def settings(self, **changes):
        state = default_state(self.profile)
        return {
            **{f"weight_{key}": value for key, value in state["weights"].items()},
            **{f"role_{i}": role for i, role in enumerate(state["roles"])},
            **{f"pin_{i}": "" for i in range(3)},
            **changes,
        }

    def test_home_and_game_pages(self):
        response = self.client.get(reverse("atlas:home"))
        self.assertEqual(len(response.context["games"]), 19)
        self.assertContains(self.client.get("/?q=palworld"), "/games/palworld/locations/")
        self.assertNotContains(self.client.get("/?q=palworld"), "Enshrouded")
        for slug, profile in self.atlas["profiles"].items():
            self.assertRedirects(self.client.get(f"/games/{slug}/"), f"/games/{slug}/locations/")
            for page in ("locations", "compare", "planner", "layouts", "checklist"):
                response = self.client.get(reverse(f"atlas:{page}", args=[slug]))
                self.assertEqual(response.status_code, 200, f"{slug}/{page}")
                self.assertNotContains(response, 'href="https://')
                self.assertNotContains(response, 'src="https://')
            for site in profile["sites"]:
                response = self.client.get(reverse("atlas:location", args=[slug, site["id"]]))
                self.assertContains(response, escape(site["name"]))
        self.assertEqual(self.client.get("/games/unknown/locations/").status_code, 404)

    def test_photos_and_facility_assets(self):
        static = Path(__file__).parent / "static" / "atlas" / "media"
        self.assertEqual(len(self.atlas["photos"]), 80)
        for site in self.atlas["photos"]:
            self.assertTrue((static / "location-photos" / f"{site}.webp").is_file(), site)
        response = self.client.get("/games/palworld/layouts/1/")
        self.assertContains(response, "Palbox")
        self.assertContains(response, "item-terminal.webp")
        self.assertContains(response, "Layout sketch")

    def test_compare_caps_and_deduplicates_selection(self):
        response = self.client.get("/games/palworld/compare/?site=sunlit&site=sunlit&site=invalid&site=shield&site=frostbound&site=oilfield")
        self.assertEqual([site["id"] for site in response.context["sites"]], ["sunlit", "shield", "frostbound"])
        self.assertEqual(self.client.get("/games/palworld/compare/?submitted=1").context["sites"], [])

    def test_priorities_change_recommendations(self):
        baseline = recommend(self.profile, default_state(self.profile))
        self.assertEqual([s["id"] for s in baseline["trio"]], ["sakurajima", "cinnamoth", "oilfield"])
        weights = {f"weight_{key}": value for key, value in self.profile["presets"]["oil"].items()}
        response = self.client.post("/games/palworld/planner/", self.settings(**weights), follow=True)
        self.assertEqual([s["id"] for s in response.context["result"]["trio"]], ["sakurajima", "cinnamoth", "sunlit"])
        self.assertEqual(self.client.get("/games/palworld/planner/").context["form"]["weight_oil"].value(), 5)

    def test_roles_per_slot_and_plan_isolation(self):
        response = self.client.post(
            "/games/palworld/planner/",
            self.settings(pin_0="sakurajima", role_1="breeding", pin_1="cinnamoth"),
            follow=True,
        )
        self.assertEqual(
            [(row["site"]["id"], row["role"]) for row in response.context["entries"]][:2],
            [("sakurajima", "production"), ("cinnamoth", "breeding")],
        )
        self.assertContains(self.client.get("/games/palworld/layouts/2/"), "Breeding Farm")
        self.assertNotIn("atlas:ark", self.client.session)
        self.assertNotIn("atlas:palworld", Client().session)

    def test_pins_need_unique_sites_and_unlock(self):
        url = "/games/palworld/planner/"
        response = self.client.post(url, self.settings(pin_0="sakurajima", pin_1="sakurajima", pin_2="farcry"))
        self.assertContains(response, "Choose a different location")
        self.assertContains(response, "access setting first")
        self.assertNotIn("atlas:palworld", self.client.session)
        response = self.client.post(url, self.settings(pin_2="farcry", sunreach="on"), follow=True)
        self.assertEqual(response.context["entries"][2]["site"]["id"], "farcry")

    def test_alternatives_and_pvp_mode(self):
        response = self.client.get("/games/oncehuman/planner/")
        self.assertContains(response, "Option 1")
        self.assertEqual(len({row["site"]["id"] for row in response.context["entries"]}), 3)
        self.assertContains(response, "alternative sites")
        ark = self.atlas["profiles"]["ark"]
        state = {**default_state(ark), "pins": ["footpaw", "hiddenlake", "southhaven"]}
        pve = recommend(ark, state)
        pvp = recommend(ark, {**state, "mode": "pvp"})
        self.assertNotEqual(pve["coverage"]["access"], pvp["coverage"]["access"])

    def test_waypoint_checklist_and_download(self):
        url = "/games/palworld/locations/sakurajima/"
        self.assertContains(self.client.post(url, {"note": "West ridge"}, follow=True), "West ridge")
        self.assertContains(self.client.get("/games/palworld/compare/?site=sakurajima"), "West ridge")
        checklist = "/games/palworld/checklist/"
        response = self.client.post(checklist, {"done": ["setup:0", "unknown"]}, follow=True)
        self.assertEqual(response.context["completed"], 1)
        self.assertEqual(self.client.session["atlas:palworld"]["checks"], {"setup:0": True})
        download = self.client.get("/games/palworld/plan.txt?download=1")
        self.assertEqual(download["Content-Disposition"], 'attachment; filename="palworld-base-plan.txt"')
        self.assertContains(download, "West ridge")
        self.assertContains(download, "[x]")
        self.client.post(checklist, {"done": []})
        self.assertEqual(self.client.get(checklist).context["completed"], 0)

    def test_calculator_and_route_availability(self):
        response = self.client.get("/games/satisfactory/rate-calculator/", {
            "machine": 3, "purity": 2, "clock": 100, "capacity": 120,
        })
        self.assertEqual(response.context["result"]["raw"], 480)
        self.assertEqual(response.context["result"]["delivered"], 120)
        self.assertTrue(response.context["result"]["limited"])
        self.assertEqual(self.client.get("/games/palworld/rate-calculator/").status_code, 404)
        self.assertContains(self.client.get("/games/palworld/resource-routes/"), "Shield Dragon Tunnel")

    def test_private_mode_redirect_and_csrf(self):
        request = RequestFactory().get("/")
        request.user = type("Visitor", (), {"is_authenticated": False})()
        middleware = LoginRequiredMiddleware(home)
        result = middleware.process_view(request, home, (), {})
        self.assertEqual(result.status_code, 302)
        self.assertTrue(result.url.startswith("/login/?next="))
        secure_client = Client(enforce_csrf_checks=True)
        self.assertEqual(secure_client.post("/games/palworld/planner/", self.settings()).status_code, 403)

    def test_visitors_and_regular_accounts_cannot_change_admin_content(self):
        location = Location.objects.get(game__slug="palworld", slug="oilfield")
        change_url = reverse("admin:atlas_location_change", args=[location.pk])
        self.assertEqual(self.client.get(reverse("atlas:planner", args=["palworld"])).status_code, 200)
        self.assertRedirects(self.client.get(change_url), reverse("admin:login") + "?next=" + change_url)
        user = get_user_model().objects.create_user(username="player")
        self.client.force_login(user)
        self.assertEqual(self.client.post(change_url, {"name": "Changed"}).status_code, 302)
        location.refresh_from_db()
        self.assertEqual(location.name, "Feybreak Oilfield Overlook")

    def test_staff_editor_updates_location_in_browser(self):
        user = get_user_model().objects.create_user(username="map-editor", is_staff=True)
        user.user_permissions.add(Permission.objects.get(content_type__app_label="atlas", codename="change_location"))
        self.client.force_login(user)
        location = Location.objects.get(game__slug="palworld", slug="sakurajima")
        change_url = reverse("admin:atlas_location_change", args=[location.pk])
        self.assertContains(self.client.get(change_url), "sakurajima.webp")
        fields = ("name", "region", "terrain", "resources", "build_considerations", "evidence",
                  "map_label", "map_source", "photo_caption", "photo_credit")
        edits = {key: getattr(location, key) for key in fields}
        edits.update(terrain="Rechecked plateau survey.", photo_caption="Sakurajima survey capture", _save="Save")
        self.assertRedirects(self.client.post(change_url, edits), reverse("admin:atlas_location_changelist"))
        details = Client().get(reverse("atlas:location", args=["palworld", "sakurajima"]))
        self.assertContains(details, "Rechecked plateau survey.")
        self.assertContains(details, "Sakurajima survey capture")
        self.assertEqual(self.client.get(reverse("admin:atlas_game_changelist")).status_code, 403)

    def test_game_visibility_and_title_take_effect(self):
        game = Game.objects.get(slug="palworld")
        self.assertEqual(Game.objects.count(), 19)
        self.assertEqual(Location.objects.count(), 80)
        game.name = "Palworld — Atlas edition"
        game.save(update_fields=["name"])
        self.assertContains(self.client.get(reverse("atlas:home")), game.name)
        game.is_visible = False
        game.save(update_fields=["is_visible"])
        self.assertNotContains(self.client.get(reverse("atlas:home")), game.name)
        for route in ("game", "locations", "planner", "compare", "layouts", "checklist", "export"):
            self.assertEqual(self.client.get(reverse(f"atlas:{route}", args=["palworld"])).status_code, 404)
