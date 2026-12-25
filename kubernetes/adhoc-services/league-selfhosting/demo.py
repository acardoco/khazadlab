"""Demo local con datos efímeros y credenciales ficticias."""
import os
import secrets

import django
from django.conf import settings
from django.core.management import call_command
from django.core.servers.basehttp import run

os.environ["DJANGO_SETTINGS_MODULE"] = "settings"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["POSTGRES_PASSWORD"] = "demo"
settings.DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
settings.ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
settings.SESSION_COOKIE_SECURE = settings.CSRF_COOKIE_SECURE = False
settings.SESSION_COOKIE_NAME = "league_demo_session"
settings.MIDDLEWARE.append("__main__.autologin")
django.setup()

from league.models import Competition, Match, User


def autologin(get_response):
    from django.contrib.auth import login

    def enter(request):
        if "demo" in request.GET:
            player = User.objects.order_by("pk")[3 if request.GET["demo"] == "Elena" else 0]
            login(request, player)
        return get_response(request)

    return enter


def main():
    from wsgi import application
    call_command("migrate", verbosity=0)
    league = Competition.objects.get(pk=1)
    players = [User.objects.create_user(name) for name in
               ["Andre", "Marta", "Grom", "Elena", "Borin", "Nora", "Iria", "Dani"]]
    players[0].set_password("Reinos2026!")
    players[0].save()
    league.players.add(*players)
    from league.schedule import launch
    launch()
    armies = dict(zip(players, ["Stormcast Eternals", "Skaven", "Gloomspite Gitz", "Sylvaneth",
                                "Soulblight Gravelords", "Khazalite Holds", "Seraphon", "Helsmiths of Hashut"]))
    from league.models import Profile
    for player in players:
        Profile.objects.create(user=player, faction=armies[player])
    rosters = {
        "Stormcast Eternals": ["Stardrake", "Liberators", "Vindictors"],
        "Skaven": ["Clanrats", "Rat Ogors", "Stormfiends"],
        "Gloomspite Gitz": ["Squig Herd", "Rockgut Troggoths", "Boingrot Bounderz"],
        "Sylvaneth": ["Dryads", "Treelord", "Kurnoth Hunters"],
        "Soulblight Gravelords": ["Blood Knights", "Deathrattle Skeletons", "Dire Wolves"],
        "Seraphon": ["Kroxigor", "Saurus Warriors", "Skinks"],
        "Khazalite Holds": ["Hearthguard", "Flameseekers", "Magmadroth"],
        "Helsmiths of Hashut": ["Infernal Cohort", "Bull Centaurs", "Dominator Engine"],
    }

    def roster(player, index):
        names = rosters[armies[player]]
        return "\n".join([names[0], names[1 + index % 2], names[index % 3]])

    for i, game in enumerate(league.fixture_set.order_by("round_number", "pk")[:40]):
        first, second = game.first, game.second
        if {first, second} == {players[0], players[3]}:
            continue
        if game.round_number == 10:
            if players[0] not in (first, second):
                continue
            if first == players[0]:
                first, second = second, first
        result = "WWLDL"[i % 5]
        score = 20 + i % 9
        Match.objects.create(competition=league, fixture=game, reporter=first, opponent=second,
                             army=roster(first, i), rival_army=roster(second, i + 1),
                             faction=armies[first], rival_faction=armies[second],
                             result=result, confirmed=game.round_number < 10, score=score,
                             rival_score=score + {"W": -4, "L": 3, "D": 0}[result],
                             tactics=i % 5, rival_tactics=(i + 2) % 5)
    example = league.fixture_set.filter(first__in=[players[0], players[3]],
                                        second__in=[players[0], players[3]]).order_by("-round_number").first()
    print(f"Encuentro: /encuentro/{example.pk}/?demo=Andre", flush=True)
    print("http://localhost:8778/?demo  Andre / Reinos2026!", flush=True)
    run("127.0.0.1", 8778, application, threading=False)


if __name__ == "__main__":
    main()
