from datetime import timedelta
from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.core.management import call_command
from django.db import connection
from django.test import TestCase
from django.utils import timezone

from .models import Battle, Campaign, Challenge, Commander, Planet, Reign, User
from .records import duration, hall_of_fame, record_control

DAY = timedelta(days=1)


class RecordsTest(TestCase):
    def setUp(self):
        self.ana, self.luis = [
            Commander.objects.create(user=User.objects.create_user(name)) for name in ("Ana", "Luis")]
        self.now = timezone.now()
        self.client.force_login(self.ana.user)

    def take(self, player, *planets, ago):
        Planet.objects.filter(pk__in=planets).update(owner=player)
        record_control(self.now - ago * DAY)

    def battle(self, planet="Nix", ago=1, **values):
        battle = Battle.objects.create(**{
            "reporter": self.ana, "opponent": self.luis, "planet": planet, "result": "W",
            "minerals": 1000, "rival_minerals": 1000, "confirmed": True, **values})
        Battle.objects.filter(pk=battle.pk).update(created=self.now - ago * DAY)
        return battle

    def test_domains_empires_and_peaks(self):
        self.take(self.ana, "Nix", ago=30)
        self.take(self.ana, "Eos", "Char", "Aiur", ago=20)
        self.assertFalse(Reign.objects.filter(planet=Reign.EMPIRE).exists())
        self.take(self.ana, "Oria", ago=18)
        self.take(self.ana, "Talos", ago=17)
        self.take(self.luis, "Talos", ago=15)
        self.assertTrue(Reign.objects.filter(planet=Reign.EMPIRE, end=None).exists())
        self.take(self.luis, "Oria", ago=11)
        hall = hall_of_fame(self.now)
        empire, = hall["empires"]
        self.assertEqual((empire.commander, empire.length), (self.ana, 7 * DAY))
        longest, = hall["longest_domains"]
        self.assertEqual((longest.planet, longest.end, longest.length), ("Nix", None, 30 * DAY))
        row, = hall["peaks"]
        self.assertEqual((row["player"], row["peak"]["count"]), (self.ana, 6))
        self.assertEqual(row["peak"]["length"], 2 * DAY)
        self.assertIn("Talos", row["peak"]["planets"])
        self.take(None, "Nix", ago=5)
        self.assertEqual(Reign.objects.get(planet="Nix").end, self.now - 5 * DAY)

    def test_ties_are_all_shown(self):
        self.take(self.ana, "Nix", "Eos", ago=9)
        self.assertEqual({r.planet for r in hall_of_fame(self.now)["longest_domains"]}, {"Nix", "Eos"})

    def test_conquest_and_forfeit_are_recorded(self):
        duel = Challenge.objects.create(planet_id="Nix", challenger=self.ana, defender=self.luis,
                                        deadline=self.now, status="accepted")
        self.client.post("/starcraft/partida/", {
            "planet": "Nix", "challenge": duel.pk, "opponent": self.luis.pk, "faction": "Terran",
            "rival_faction": "Zerg", "limit": 1000, "minerals": 1000, "rival_minerals": 1000,
            "points": 3, "rival_points": 12, "result": "L"})
        self.assertFalse(Reign.objects.exists())
        self.client.force_login(self.luis.user)
        self.client.post(f"/starcraft/resolver/{Battle.objects.get().pk}/", {"action": "accept"})
        reign = Reign.objects.get()
        self.assertEqual((reign.planet, reign.commander, reign.end), ("Nix", self.luis, None))
        self.assertContains(self.client.get("/starcraft/records/"), "+9 puntos")
        # The transfer counts from the deadline even if nobody visited the site for days.
        Reign.objects.update(start=self.now - 9 * DAY)
        deadline = self.now - 3 * DAY
        Challenge.objects.create(planet_id="Nix", challenger=self.ana, defender=self.luis, deadline=deadline)
        self.client.get("/starcraft/records/")
        self.assertEqual(Reign.objects.get(commander=self.luis).end, deadline)
        self.assertEqual(Reign.objects.get(commander=self.ana).start, deadline)

    def test_points_are_optional_but_come_in_pairs(self):
        data = {"opponent": self.luis.pk, "faction": "Terran", "rival_faction": "Zerg",
                "limit": 1000, "minerals": 1000, "rival_minerals": 1000, "result": "W"}
        page = self.client.post("/starcraft/partida/", {**data, "points": 5})
        self.assertContains(page, "de los dos o de ninguno")
        self.assertEqual(self.client.post("/starcraft/partida/", data).status_code, 302)

    def test_routs_ignore_draws_free_games_and_missing_points(self):
        self.battle(points=10, rival_points=4)
        self.battle(points=2, rival_points=11, result="L")
        self.battle(points=50, rival_points=0, planet="")
        self.battle(points=40, rival_points=1, result="D")
        self.battle(points=90, rival_points=0, confirmed=False)
        self.battle()
        rout, = hall_of_fame(self.now)["routs"]
        self.assertEqual((rout.winner, rout.loser, rout.margin), (self.luis, self.ana, 9))

    def test_new_campaign_keeps_the_records(self):
        self.take(self.ana, "Nix", "Eos", "Char", "Aiur", "Oria", ago=12)
        self.battle(points=9, rival_points=1)
        self.battle(confirmed=False)
        duel = Challenge.objects.create(planet_id="Nix", challenger=self.luis, defender=self.ana,
                                        deadline=self.now + DAY)
        self.assertContains(self.client.get("/starcraft/"), "Emperador:")
        call_command("new_campaign", stdout=SimpleNamespace(write=lambda text: None))
        duel.refresh_from_db()
        self.assertEqual(duel.status, "cancelled")
        self.assertFalse(Planet.objects.exclude(owner=None).exists())
        self.assertFalse(Reign.objects.filter(end=None).exists())
        self.assertEqual(Campaign.objects.filter(end=None).count(), 1)
        page = self.client.get("/starcraft/")
        self.assertEqual(page.context["history"], [])
        self.assertNotContains(page, "Emperador:")
        self.assertEqual(self.client.get("/starcraft/analisis/").context["played"], 0)
        page = self.client.get("/starcraft/records/")
        self.assertContains(page, "Trono vacante")
        self.assertContains(page, "+8 puntos")
        self.assertContains(page, "Campaña 1")
        self.assertEqual(page.context["longest_empires"][0].commander, self.ana)
        page = self.client.get("/starcraft/records/?campana=actual")
        self.assertFalse(page.context["domains"] or page.context["empires"] or page.context["routs"])

    def test_empty_page_is_public(self):
        self.client.logout()
        self.assertContains(self.client.get("/starcraft/records/"), "Sin dominios")

    def test_migration_rebuilds_past_control(self):
        Campaign.objects.all().delete()
        self.battle("Nix", ago=20)
        self.battle("Nix", ago=10, result="D")
        self.battle("Nix", ago=8, result="L")
        for planet in ("Eos", "Char", "Aiur", "Oria"):
            self.battle(planet, ago=15)
        Challenge.objects.create(planet_id="Eos", challenger=self.luis, defender=self.ana,
                                 deadline=self.now - 6 * DAY, status="forfeit")
        Planet.objects.filter(pk__in=["Nix", "Eos"]).update(owner=self.luis)
        Planet.objects.filter(pk__in=["Char", "Aiur", "Oria", "Silex"]).update(owner=self.ana)
        import_module("league.migrations.0016_sector_records").rebuild_history(
            apps, SimpleNamespace(connection=connection))
        spells = {(r.planet, r.commander.callsign): r.end and (r.end - r.start).days
                  for r in Reign.objects.select_related("commander")}
        self.assertEqual(spells, {
            ("Nix", "Ana"): 12, ("Nix", "Luis"): None, ("Eos", "Ana"): 9, ("Eos", "Luis"): None,
            ("Char", "Ana"): None, ("Aiur", "Ana"): None, ("Oria", "Ana"): None, ("Silex", "Ana"): None,
            ("", "Ana"): 7})
        self.assertEqual(Campaign.objects.get().end, None)

    def test_duration(self):
        for minutes, text in [(0, "menos de 1 min"), (59, "59 min"), (180, "3 h"), (1440, "1 día"),
                              (1500, "1 día y 1 h"), (30000, "20 días")]:
            self.assertEqual(duration(timedelta(minutes=minutes)), text)
