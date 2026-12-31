from datetime import datetime, timedelta, timezone
from io import BytesIO

from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone as local_time
from PIL import Image

from .models import Battle, Challenge, Commander, Competition, Match, Planet, Profile, User
from .starcraft import next_month


class CampaignTest(TestCase):
    def setUp(self):
        self.ana, self.luis, self.ines = [
            Commander.objects.create(user=User.objects.create_user(name))
            for name in ("Ana", "Luis", "Inés")
        ]
        self.client.force_login(self.ana.user)

    def report(self, **changes):
        data = dict(opponent=self.luis.pk, planet="", faction="Terran", rival_faction="Zerg",
                    limit=1000, minerals=1000, rival_minerals=1000, result="W")
        return self.client.post("/starcraft/partida/", {**data, **changes})

    def resolve(self, player, action="accept"):
        game = Battle.objects.get(confirmed=False)
        self.client.force_login(player.user)
        self.client.post(f"/starcraft/resolver/{game.pk}/", {"action": action})
        self.client.force_login(self.ana.user)

    def challenge(self, planet="Nix", defender=None):
        return self.client.post("/starcraft/desafiar/", {
            "planet": planet, "defender": (defender or self.luis).pk})

    def answer(self, player, duel, action="accept"):
        self.client.force_login(player.user)
        self.client.post(f"/starcraft/desafio/{duel.pk}/", {"action": action})
        self.client.force_login(self.ana.user)
        duel.refresh_from_db()

    def test_separate_membership(self):
        self.client.logout()
        for path in ("/login/", "/registro/"):
            self.assertContains(self.client.get(path + "?next=/starcraft/"), "StarCraft · Sector Sneaky")
            self.assertNotContains(self.client.get(path), "StarCraft · Sector Sneaky")
        self.assertContains(self.client.get("/starcraft/"), "Entrar para jugar")
        self.assertEqual(self.report().status_code, 302)
        player = User.objects.create_user("Pau")
        self.client.force_login(player)
        self.assertEqual(self.report().status_code, 404)
        for _ in range(2):
            self.assertRedirects(self.client.post("/starcraft/unirse/"), "/starcraft/")
        self.assertEqual(Commander.objects.filter(user=player).count(), 1)
        self.assertFalse(Competition.objects.get(pk=1).players.exists())
        self.assertContains(self.client.get("/"), 'href="/starcraft/"')

    def test_analysis_is_specific_to_each_game(self):
        for path in ("/", "/analisis/", "/calendario/"):
            page = self.client.get(path)
            self.assertContains(page, 'href="/analisis/"')
            self.assertNotContains(page, 'href="/starcraft/analisis/"')
        for path in ("/starcraft/", "/starcraft/analisis/"):
            page = self.client.get(path)
            self.assertContains(page, 'href="/starcraft/analisis/"')
            self.assertNotContains(page, 'href="/analisis/"')
            self.assertNotContains(page, 'href="/calendario/"')
        self.assertFalse(page.context["planet_leaders"])
        self.assertFalse(page.context["win_leaders"])
        self.assertIsNone(page.context["rows"][0]["rate"])

    def test_rename_keeps_planet_identity_and_history(self):
        url = "/starcraft/planeta/Nix/nombre/"
        Planet.objects.filter(pk="Nix").update(owner=self.luis)
        self.challenge()
        Battle.objects.create(reporter=self.ana, opponent=self.luis, planet="Nix", result="L",
                              confirmed=True, minerals=1000, rival_minerals=1000)
        self.assertNotContains(self.client.get("/starcraft/"), "Editar nombre")
        self.assertEqual(self.client.post(url, {"display_name": "Luna"}).status_code, 403)
        self.ana.user.user_permissions.add(Permission.objects.get(
            content_type__app_label="league", codename="change_planet"))
        for invalid in ("   ", "a" * 31, "aIuR"):
            self.client.post(url, {"display_name": invalid})
            self.assertEqual(Planet.objects.get(pk="Nix").label, "Nix")
        self.assertRedirects(self.client.post(url, {"display_name": " Luna Azul "}),
                             "/starcraft/?planeta=Nix#registro")
        page = self.client.get("/starcraft/")
        self.assertContains(page, "Sector Sneaky")
        self.assertContains(page, "<h2>Luna Azul</h2>")
        self.assertContains(page, "<strong>Luna Azul</strong>")
        self.assertContains(self.client.get("/starcraft/analisis/"), "?planeta=Nix#registro\">Luna Azul")
        self.assertEqual(Challenge.objects.get().planet.owner, self.luis)
        self.assertEqual(Challenge.objects.get().planet_id, "Nix")
        self.assertEqual(Battle.objects.get().planet, "Nix")

    def test_campaign_ranking_and_optional_free_games(self):
        Planet.objects.filter(pk="Aiur").update(owner=self.ana)
        Planet.objects.filter(pk="Nix").update(owner=self.ines)
        Match.objects.create(competition_id=1, reporter=self.ana.user, opponent=self.luis.user,
                             confirmed=True, result="W")
        for planet, result, confirmed in [
            ("Aiur", "L", True), ("Nix", "D", True), ("Nix", "W", False), ("", "W", True),
        ]:
            Battle.objects.create(reporter=self.ana, opponent=self.luis, planet=planet,
                                  result=result, confirmed=confirmed, minerals=1000, rival_minerals=1000)
        self.client.logout()
        page = self.client.get("/starcraft/analisis/")
        self.assertEqual(page.context["played"], 2)
        self.assertEqual([r["rank"] for r in page.context["rows"]], [1, 1, 3])
        self.assertCountEqual([r["player"] for r in page.context["planet_leaders"]], [self.ana, self.ines])
        self.assertEqual([r["player"] for r in page.context["win_leaders"]], [self.luis])
        self.assertEqual(page.context["win_leaders"][0]["rate"], 50)
        self.assertEqual(page.context["rows"][0]["losses"], 1)
        self.assertEqual(page.context["rows"][0]["draws"], 1)
        self.assertEqual(page.context["controlled"], 2)
        self.assertContains(page, 'href="/starcraft/?planeta=Aiur#registro"')
        page = self.client.get("/starcraft/analisis/?orden=victorias&libres=1")
        self.assertEqual(page.context["played"], 3)
        self.assertCountEqual([r["player"] for r in page.context["win_leaders"]], [self.ana, self.luis])
        self.assertEqual(page.context["rows"][-1]["player"], self.ines)
        self.assertEqual(page.context["rows"][0]["rate"], 33)

    def test_profiles_are_independent_with_one_login(self):
        user = self.ana.user
        Competition.objects.get(pk=1).players.add(user)
        aos = Profile.objects.create(user=user, faction="Skaven", photo=b"aos")
        url = f"/starcraft/icono/{self.ana.pk}/"
        self.assertContains(self.client.get(url), 'aria-label="Terran"')
        output = BytesIO()
        Image.new("RGB", (240, 200), "blue").save(output, "PNG")
        data = {"callsign": "Nova-42", "faction": "Zerg"}
        upload = SimpleUploadedFile("avatar.png", output.getvalue(), "image/png")
        self.assertRedirects(self.client.post("/starcraft/perfil/", dict(data, photo=upload)),
                             "/starcraft/")
        with Image.open(BytesIO(self.client.get(url).content)) as icon:
            self.assertEqual(icon.size, (160, 160))
            self.assertEqual(icon.format, "JPEG")
        user.refresh_from_db()
        aos.refresh_from_db()
        self.assertEqual((user.username, aos.faction, bytes(aos.photo)), ("Ana", "Skaven", b"aos"))
        self.assertNotContains(self.client.get("/"), "Nova-42")
        self.assertNotContains(self.client.get("/starcraft/"), "/fotos/")
        self.client.post("/perfil/", {"username": "Anita", "faction": "Seraphon", "remove_photo": "on"})
        self.ana.refresh_from_db()
        self.assertEqual((str(self.ana), self.ana.faction), ("Nova-42", "Zerg"))
        self.assertEqual(self.client.get(url)["Content-Type"], "image/jpeg")
        self.client.post("/starcraft/perfil/", dict(data, remove_photo="on"))
        self.assertContains(self.client.get(url), 'aria-label="Zerg"')
        self.assertEqual(self.client.get(f"/fotos/{user.pk}.jpg").status_code, 404)

    def test_only_members_edit_their_own_profile(self):
        invalid = SimpleUploadedFile("bad.jpg", b"invalid")
        response = self.client.post("/starcraft/perfil/", {
            "callsign": "Luis", "faction": "Protoss", "photo": invalid})
        self.assertIn("photo", response.context["editor"].errors)
        self.assertIn("callsign", response.context["editor"].errors)
        self.ana.refresh_from_db()
        self.assertEqual(str(self.ana), "Ana")
        self.client.force_login(User.objects.create_user("Pau"))
        self.assertEqual(self.client.get("/starcraft/perfil/").status_code, 404)
        self.assertNotContains(self.client.get("/starcraft/"), 'href="/perfil/"')

    def test_planet_faction_follows_current_owner(self):
        url = "/starcraft/planeta/Nix/"
        Planet.objects.filter(pk="Nix").update(owner=self.luis)
        self.assertEqual(self.client.post(url, {"faction": "Zerg"}).status_code, 404)
        self.client.force_login(self.luis.user)
        self.assertEqual(self.client.post(url, {"faction": "Skaven"}).status_code, 400)
        self.assertRedirects(self.client.post(url, {"faction": "Protoss"}),
                             "/starcraft/?planeta=Nix#registro")
        self.assertEqual(Planet.objects.get(pk="Nix").faction, "Protoss")
        self.client.force_login(self.ana.user)
        self.challenge()
        duel = Challenge.objects.get()
        self.answer(self.luis, duel)
        self.report(planet="Nix", challenge=duel.pk, result="L")
        self.resolve(self.luis)
        self.assertEqual(Planet.objects.get(pk="Nix").faction, "Protoss")
        self.challenge()
        duel = Challenge.objects.latest("pk")
        self.answer(self.luis, duel)
        self.report(planet="Nix", challenge=duel.pk)
        self.resolve(self.luis)
        self.assertEqual(Planet.objects.get(pk="Nix").faction, "")
        self.client.post("/starcraft/perfil/", {"callsign": "Ana", "faction": "Zerg"})
        page = self.client.get("/starcraft/")
        nix = next(p for p in page.context["planets"] if p["name"] == "Nix")
        self.assertEqual(nix["faction"], "Zerg")
        self.assertContains(page, f'src="/starcraft/icono/{self.ana.pk}/"')

    def test_only_opponent_can_resolve_and_repeat(self):
        self.assertRedirects(self.report(), "/starcraft/#pendientes")
        self.resolve(self.ana)
        self.resolve(self.ines, "reject")
        self.assertFalse(Battle.objects.get().confirmed)
        self.assertFalse(Planet.objects.exclude(owner=None).exists())
        self.client.force_login(self.luis.user)
        response = self.report(opponent=self.ana.pk)
        self.assertContains(response, "Ya hay una partida pendiente")
        self.resolve(self.luis, "reject")
        self.assertFalse(Battle.objects.exists())
        self.report()
        self.resolve(self.luis)
        self.report(result="L")
        self.resolve(self.luis)
        self.report(result="D")
        self.resolve(self.luis)
        self.report(planet="", upgrades="No corresponde")
        self.resolve(self.luis)
        self.assertFalse(Planet.objects.exclude(owner=None).exists())
        self.assertEqual(Battle.objects.filter(confirmed=True).count(), 4)
        self.assertFalse(Battle.objects.exclude(upgrades="").exists())
        self.assertFalse(Match.objects.exists())

    def test_consensus_is_bilateral_and_per_pair(self):
        self.report(planet="")
        self.resolve(self.luis)
        self.client.post(f"/starcraft/acuerdo/{self.luis.pk}/")
        self.assertContains(self.report(minerals=1001), "límite de esta partida")
        self.assertContains(self.report(rival_minerals=1001), "límite de esta partida")
        self.assertContains(self.report(limit=2000), "aceptarlo los dos")
        self.client.force_login(self.luis.user)
        self.assertContains(self.client.get("/starcraft/"), "Aceptar 2.000")
        self.client.post(f"/starcraft/acuerdo/{self.ana.pk}/")
        self.assertContains(self.client.get("/starcraft/"), "2.000 acordados")
        self.assertContains(self.report(opponent=self.ines.pk, limit=2000), "aceptarlo los dos")
        self.assertContains(self.report(opponent=self.ana.pk, limit=2000, minerals=2001), "límite de esta partida")
        self.assertRedirects(self.report(opponent=self.ana.pk, limit=2000, minerals=2000), "/starcraft/#pendientes")
        self.assertEqual(Battle.objects.get(confirmed=False).limit, 2000)
        self.assertEqual(Battle.objects.get(confirmed=True).limit, 1000)

    def test_size_is_chosen_in_every_battle(self):
        self.ana.ready_for_2000.add(self.luis)
        self.luis.ready_for_2000.add(self.ana)
        for limit in (2000, 1000, 2000):
            self.assertRedirects(self.report(limit=limit, minerals=limit), "/starcraft/#pendientes")
            self.resolve(self.luis)
        self.assertEqual(list(Battle.objects.order_by("pk").values_list("limit", flat=True)), [2000, 1000, 2000])
        self.assertContains(self.report(limit=1000, minerals=1001), "límite de esta partida")
        for limit in ("", 1500):
            self.assertIn("limit", self.report(limit=limit).context["battle_form"].errors)

    def test_neutral_challenge_and_control(self):
        self.assertEqual(Planet.objects.filter(owner=None).count(), 9)
        self.assertRedirects(self.challenge("Korhal"), "/starcraft/#desafios")
        duel = Challenge.objects.get()
        data = {"planet": "Korhal", "challenge": duel.pk}
        self.assertEqual(self.report(**data).status_code, 404)
        self.answer(self.ines, duel)
        self.assertEqual(duel.status, "waiting")
        self.answer(self.luis, duel)
        self.assertEqual(duel.status, "accepted")
        self.assertContains(self.report(**data, opponent=self.ines.pk), "rival debe ser")
        self.assertContains(self.report(**data, minerals=2000), "límite de esta partida")
        self.assertEqual(self.report(**data).status_code, 302)
        self.resolve(self.luis, "reject")
        self.report(**data, result="L")
        self.assertIsNone(Planet.objects.get(pk="Korhal").owner)
        self.resolve(self.luis)
        self.assertEqual(Planet.objects.get(pk="Korhal").owner, self.luis)
        self.assertEqual(self.report(**data).status_code, 404)
        self.assertContains(self.challenge("Korhal", self.ines), "controla el planeta")
        self.assertEqual(Challenge.objects.count(), 1)
        self.challenge("Korhal")
        self.assertContains(self.challenge("Korhal"), "desafío activo")
        duel = Challenge.objects.latest("pk")
        self.answer(self.luis, duel)
        self.report(planet="Korhal", challenge=duel.pk)
        self.resolve(self.luis)
        self.assertEqual(Planet.objects.get(pk="Korhal").owner, self.ana)
        page = self.client.get("/starcraft/")
        self.assertContains(page, f"--hue:{self.ana.color}")
        self.assertNotEqual(self.luis.color, self.ana.color)
        self.assertEqual(page.context["ranking"][0], (self.ana, 1))

    def test_owner_forfeits_after_month_but_neutral_stays_free(self):
        Planet.objects.filter(pk="Nix").update(owner=self.luis, faction="Zerg")
        self.challenge()
        self.challenge("Char")
        duel = Challenge.objects.get(planet_id="Nix")
        self.answer(self.luis, duel, "decline")
        self.assertEqual(duel.status, "waiting")
        self.assertEqual(Planet.objects.get(pk="Nix").owner, self.luis)
        Challenge.objects.update(deadline=local_time.now() - timedelta(seconds=1))
        self.answer(self.luis, duel)
        self.assertEqual(duel.status, "forfeit")
        stats = self.client.get("/starcraft/analisis/")
        self.assertEqual(stats.context["planet_leaders"][0]["player"], self.ana)
        self.assertFalse(stats.context["win_leaders"])
        self.assertContains(self.client.get("/starcraft/"), "por abandono")
        self.assertEqual(Planet.objects.get(pk="Nix").owner, self.ana)
        self.assertEqual(Planet.objects.get(pk="Nix").faction, "")
        self.assertIsNone(Planet.objects.get(pk="Char").owner)
        self.assertEqual(Challenge.objects.get(planet_id="Char").status, "cancelled")
        self.assertFalse(Battle.objects.exists())

    def test_accepted_challenge_never_expires_and_draw_preserves_control(self):
        Planet.objects.filter(pk="Aiur").update(owner=self.luis)
        self.challenge("Aiur")
        duel = Challenge.objects.get()
        self.answer(self.luis, duel)
        Challenge.objects.update(deadline=local_time.now() - timedelta(days=30))
        self.client.get("/starcraft/")
        self.report(planet="Aiur", challenge=duel.pk, result="D")
        self.resolve(self.luis)
        self.assertEqual(Planet.objects.get(pk="Aiur").owner, self.luis)
        self.assertEqual(Challenge.objects.get().status, "completed")

    def test_calendar_month_end(self):
        jan = datetime(2028, 1, 31, 12, 30, tzinfo=timezone.utc)
        self.assertEqual(next_month(jan), jan.replace(month=2, day=29))
        self.assertEqual(next_month(jan.replace(year=2027, month=12)), jan)

    def test_planet_history_only_includes_confirmed_local_battles(self):
        games = []
        for planet, rival, result, confirmed in [
            ("Nix", self.luis, "W", True), ("Nix", self.ines, "D", True),
            ("Nix", self.luis, "L", False), ("Char", self.ines, "W", True),
            ("", self.luis, "L", True),
        ]:
            games.append(Battle.objects.create(
                reporter=self.ana, opponent=rival, planet=planet, result=result,
                faction="Terran", rival_faction="Zerg", minerals=900, rival_minerals=1000,
                confirmed=confirmed))
        Planet.objects.filter(pk="Nix").update(owner=self.ana)
        self.client.logout()
        page = self.client.get("/starcraft/?planeta=Nix")
        cards = {card["name"]: card for card in page.context["planets"]}
        self.assertEqual(cards["Nix"]["owner"], self.ana)
        self.assertEqual(cards["Nix"]["count"], 2)
        self.assertEqual(cards["Nix"]["players"], 3)
        self.assertEqual([event["game"] for event in cards["Nix"]["events"]], games[1::-1])
        self.assertEqual(cards["Char"]["count"], 1)
        self.assertEqual(cards["Eos"]["events"], [])
        self.assertContains(page, "Terran · 900 minerales")

    def test_invalid_reports(self):
        for data in ({"opponent": self.ana.pk}, {"faction": "Skaven"}, {"minerals": 0}):
            with self.subTest(data=data):
                self.assertTrue(self.report(**data).context["battle_form"].errors)
        self.assertEqual(self.report(planet="Aiur").status_code, 404)
        self.assertEqual(self.report(planet="Aiur", challenge="invalid").status_code, 404)
        self.challenge(defender=self.ana)
        self.assertFalse(Challenge.objects.exists())
        self.assertFalse(Battle.objects.exists())

    def test_map_shows_the_state_of_each_challenge(self):
        page = self.client.get("/starcraft/")
        self.assertContains(page, 'data-player="Ana"')
        self.assertNotContains(page, "data-status=")
        self.challenge()
        self.assertContains(self.client.get("/starcraft/"), 'data-status="waiting"', count=1)
        self.assertContains(self.client.get("/starcraft/"), 'data-challenger="Ana"', count=1)
        Challenge.objects.update(status="accepted")
        self.assertContains(self.client.get("/starcraft/"), 'data-status="accepted"', count=1)
