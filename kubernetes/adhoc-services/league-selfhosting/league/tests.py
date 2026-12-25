from django.test import TestCase
from .models import Match, User


class LeagueTest(TestCase):
    def test_season(self):
        for name in ("Ana", "Luis"):
            password = "test-Strong-987"
            self.assertRedirects(self.client.post("/registro/", {
                "username": name, "password1": password, "password2": password}), "/login/")
            self.assertRedirects(self.client.post("/login/", {
                "username": name, "password": password}), "/")
            self.client.post("/unirse/")
            self.client.post("/logout/")
        ana, luis = User.objects.order_by("pk")
        self.client.force_login(ana)
        self.client.post("/partida/", {"opponent": ana.pk, "result": "W"})
        self.assertFalse(Match.objects.exists())
        for index, result in enumerate("WWDL"):
            self.client.post("/partida/", {"opponent": luis.pk, "result": result, "score": 12, "tactics": 2, "rival_score": 10, "rival_tactics": 1})
            match = Match.objects.get(confirmed=False)
            url = f"/resolver/{match.pk}/"
            self.client.post(url, {"action": "accept"})
            match.refresh_from_db()
            self.assertFalse(match.confirmed)
            self.client.force_login(luis)
            action = "reject" if index == 0 else "accept"
            self.client.post(url, {"action": action})
            self.client.force_login(ana)
        self.assertEqual(Match.objects.count(), 3)
        self.assertEqual([row.points for row in self.client.get("/").context["rows"]], [4, 4])


class CalendarTest(TestCase):
    def test_schedule(self):
        from .schedule import Competition, START, END, launch
        from itertools import permutations
        from .models import User
        league = Competition.objects.get(pk=1)
        players = [User.objects.create_user(f"user{i}") for i in range(8)]
        league.players.add(*players)
        launch()
        fixtures = list(league.fixture_set.order_by("round_number"))
        self.assertEqual(len(fixtures), 56)
        self.assertEqual(fixtures[0].start, START)
        self.assertEqual(fixtures[-1].end, END)
        self.assertCountEqual([(f.first_id, f.second_id) for f in fixtures],
                              permutations([p.pk for p in players], 2))
        for number in range(1, 15):
            self.assertEqual(len({p for f in fixtures if f.round_number == number
                                  for p in (f.first_id, f.second_id)}), 8)
        with self.assertRaises(ValueError):
            launch()
        game = fixtures[0]
        self.client.force_login(game.first)
        url = f"/encuentro/{game.pk}/"
        self.assertTrue(all(f.start == START and f.end == END for f in fixtures))
        self.assertEqual(self.client.get(f"/encuentro/{next(f.pk for f in fixtures if game.first not in (f.first, f.second))}/").status_code, 404)
        self.client.post(url, {"action": "prepare", "faction": "Skaven", "army": "Clanrats"})
        self.client.force_login(game.second)
        self.assertNotContains(self.client.get(url), "Clanrats")
        self.client.post(url, {"action": "prepare", "faction": "Sylvaneth", "army": "Dryads"})
        self.assertContains(self.client.get(url), "Clanrats")
        self.client.force_login(game.first)
        self.client.post(url, {"action": "score", "score": 28, "rival_score": 24,
                                       "tactics": 4, "rival_tactics": 2, "result": "W"})
        self.client.force_login(game.second)
        self.assertEqual(game.match.rival_army, "Dryads")
        self.assertEqual(game.match.result, "W")
        self.client.post(f"/resolver/{game.match.pk}/", {"action": "accept"})
        rows = self.client.get("/").context["rows"]
        self.assertEqual((rows[0].points, rows[0].score, rows[0].tactics), (3, 28, 4))
        self.assertEqual(sum(row.score for row in rows), 52)
        self.assertEqual(len(self.client.get("/analisis/", {"jugador": ""}).context["games"]), 2)
        self.assertContains(self.client.get("/calendario/"), game.battleplan)


class AnalysisTest(TestCase):
    def test_opponent_perspective(self):
        from .models import Competition
        league = Competition.objects.get(pk=1)
        ana = User.objects.create_user("Ana")
        luis = User.objects.create_user("Luis")
        league.players.add(ana, luis)
        for confirmed in (True, False):
            Match.objects.create(competition=league, reporter=ana, opponent=luis,
                                 faction="Skaven", rival_faction="Seraphon",
                                 score=22, rival_score=30, result="L", confirmed=confirmed)
        response = self.client.get("/analisis/", {"jugador": "Luis"})
        self.assertEqual(response.context["stats"]["rate"], 100)
        self.assertEqual(response.context["played"], 1)
        self.assertEqual(response.context["charts"][0][1][0]["label"], "Skaven")
        self.assertEqual(response.context["charts"][1][1][0]["label"], "Ana")
        self.assertContains(response, "30 PV")
        self.assertEqual(self.client.get("/analisis/").context["stats"]["score"], 52)


class ArmyTest(TestCase):
    def test_armies_and_profile(self):
        from .models import Competition
        from .armies import unit_stats
        league = Competition.objects.get(pk=1)
        ana, bob, other = [User.objects.create_user(name) for name in ("Ana", "Bob", "Eva")]
        league.players.add(ana, bob, other)
        game = Match.objects.create(competition=league, reporter=ana, opponent=bob,
                                    result="W", confirmed=True, faction="Seraphon",
                                    army="Stardrake\nSTARDRAKE (300 pts)")
        url = f"/listas/{game.pk}/"
        self.client.force_login(other)
        self.assertEqual(self.client.post(url, {"army": "Skinks"}).status_code, 404)
        self.client.force_login(bob)
        self.assertRedirects(self.client.post(url, {"rival_army": "Stardrake",
            "rival_faction": "Skaven", "army": "Skinks"}), "/listas/")
        game.refresh_from_db()
        self.assertEqual(unit_stats([game]), [{"name": "Stardrake", "copies": 3,
            "played": 2, "wins": 1, "losses": 1, "draws": 0, "rate": 50}])
        self.client.force_login(ana)
        self.assertRedirects(self.client.post("/perfil/", {"username": "Anita",
                             "faction": "Sylvaneth"}), "/")
        game.refresh_from_db()
        self.assertEqual(game.faction, "Seraphon")
        self.assertEqual(game.reporter.username, "Anita")
        self.assertEqual(self.client.get("/").context["form"].initial["faction"], "Sylvaneth")
        self.assertContains(self.client.get("/"), "/arte/sylvaneth.jpg")
        self.assertContains(self.client.get("/listas/"), "/arte/seraphon.jpg")

    def test_artwork_for_every_faction(self):
        from contextlib import closing
        from .armies import ICONS
        from django.utils.text import slugify

        for faction in ICONS:
            with self.subTest(faction=faction):
                url = f"/arte/{slugify(faction)}.jpg"
                with closing(self.client.get(url)) as image:
                    self.assertEqual(image.status_code, 200)
                    self.assertEqual(image["Content-Type"], "image/jpeg")
                    self.assertTrue(next(iter(image.streaming_content)).startswith(b"\xff\xd8"))


class PhotoTest(TestCase):
    def test_photo_lifecycle(self):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        user = User.objects.create_user("Ana")
        self.client.force_login(user)
        self.assertFalse(self.client.get("/perfil/").context["form"].is_bound)
        data = {"username": "Ana", "faction": "Skaven"}
        bad = SimpleUploadedFile("error.jpg", b"invalid")
        self.assertTrue(self.client.post("/perfil/", dict(data, photo=bad)).context["form"].errors)
        upload = BytesIO()
        picture = Image.new("RGB", (320, 160), "white")
        picture.paste("red", (0, 0, 40, 160))
        picture.paste("blue", (280, 0, 320, 160))
        picture.save(upload, "PNG")
        photo = SimpleUploadedFile("icon.png", upload.getvalue())
        self.assertRedirects(self.client.post("/perfil/", dict(data, photo=photo)), "/")
        url = f"/fotos/{user.pk}.jpg"
        self.assertContains(self.client.get("/perfil/"), url)
        self.assertRedirects(self.client.post("/perfil/", dict(data, faction="Seraphon")), "/")
        with Image.open(BytesIO(self.client.get(url).content)) as avatar:
            self.assertEqual(avatar.size, (160, 160))
            self.assertEqual(avatar.format, "JPEG")
            self.assertGreater(avatar.getpixel((10, 80))[0], 230)
            self.assertLess(avatar.getpixel((10, 80))[2], 30)
            self.assertGreater(avatar.getpixel((150, 80))[2], 230)
            self.assertLess(avatar.getpixel((150, 80))[0], 30)
        self.assertRedirects(self.client.post("/perfil/", dict(data, remove_photo="on")), "/")
        self.assertEqual(self.client.get(url).status_code, 404)


class LateEnrollmentTest(TestCase):
    def test_only_new_games_are_appended(self):
        from datetime import date
        from itertools import permutations
        from unittest.mock import patch
        from .schedule import Competition, END, launch

        league = Competition.objects.get(pk=1)
        players = [User.objects.create_user(f"player{i}") for i in range(10)]
        league.players.add(*players[:8])
        launch()
        initial = league.fixture_set.order_by("pk")
        first = initial.first()
        first.first_army = "Stardrake"
        first.save()
        Match.objects.create(competition=league, fixture=first, reporter=first.first,
                             opponent=first.second, confirmed=True, result="W", score=28)
        snapshot = list(initial.values())
        results = list(league.match_set.values())
        joined = date(2027, 5, 10)
        with patch("league.schedule.timezone.localdate", return_value=joined):
            self.client.force_login(players[8])
            self.assertContains(self.client.get("/"), "16 partidas")
            self.assertRedirects(self.client.post("/unirse/"), "/")
            self.client.post("/unirse/")
            self.assertEqual(self.client.get("/").context["total_games"], 16)
            self.assertEqual(initial.count(), 72)
            self.assertEqual(list(initial.values()[:56]), snapshot)
            self.assertEqual(list(league.match_set.values()), results)
            added = list(initial.filter(round_number__gt=14))
            self.assertEqual(len(added), 16)
            self.assertTrue(all(f.start == joined and f.end == END for f in added))
            for rival in players[:8]:
                maps = {f.battleplan for f in added if rival.pk in (f.first_id, f.second_id)}
                self.assertEqual(len(maps), 2)
            self.client.force_login(players[9])
            self.client.post("/unirse/")
            self.assertCountEqual(initial.values_list("first_id", "second_id"),
                                  permutations([p.pk for p in players], 2))
            self.client.force_login(players[0])
            self.assertEqual(self.client.get("/").context["total_games"], 18)

    def test_after_season(self):
        from datetime import timedelta
        from unittest.mock import patch
        from .schedule import Competition, END, launch

        league = Competition.objects.get(pk=1)
        league.players.add(User.objects.create_user("A"), User.objects.create_user("B"))
        launch()
        self.client.force_login(User.objects.create_user("C"))
        with patch("league.schedule.timezone.localdate", return_value=END + timedelta(days=1)):
            self.assertContains(self.client.get("/"), "Inscripción cerrada")
            self.client.post("/unirse/")
        self.assertEqual(league.players.count(), 2)
        self.assertEqual(league.fixture_set.count(), 2)
