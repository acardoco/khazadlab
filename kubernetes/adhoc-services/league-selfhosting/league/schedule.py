from datetime import date
from random import SystemRandom

from django.db import transaction
from django.db.models import Max, Min
from django.utils import timezone
from .models import Competition, Fixture

MAPS = [
    "Into the Fire", "Bloodstained Coasts", "Avalanche of Ash",
    "Caverns of Slaughter", "What’s Yours Is Ours", "Hidden Under Ash-Clouds",
    "Warped Ruins", "Curse of the Gnaw", "Seize the Embers",
    "Treacherous Ground", "Escape From the Coast", "Power of the Realms",
]
START = date(2027, 1, 10)
END = date(2027, 6, 15)


def round_maps(half):
    maps = SystemRandom().sample(MAPS, len(MAPS))
    # Shift the return leg when the rotation would repeat the first map.
    shift = int(half % len(maps) == 0)
    return [maps[(i + (shift if i >= half else 0)) % len(maps)] for i in range(2 * half)]


@transaction.atomic
def enroll(player):
    # Join and launch take the same lock, including across web replicas.
    league = Competition.objects.select_for_update().get(pk=1)
    if league.players.filter(pk=player.pk).exists():
        return
    season = league.fixture_set.aggregate(
        first_day=Min("start"), last_day=Max("end"), last_round=Max("round_number"))
    if season["last_round"] is not None:
        today = timezone.localdate()
        if today > season["last_day"]:
            return
        opponents = list(league.players.all())
        SystemRandom().shuffle(opponents)
        fixtures = []
        for index, battleplan in enumerate(round_maps(len(opponents))):
            rival = opponents[index % len(opponents)]
            first, second = (player, rival) if index < len(opponents) else (rival, player)
            fixtures.append(Fixture(
                competition=league, first=first, second=second,
                round_number=season["last_round"] + index + 1,
                battleplan=battleplan, start=max(today, season["first_day"]),
                end=season["last_day"]))
        Fixture.objects.bulk_create(fixtures)
    league.players.add(player)


@transaction.atomic
def launch():
    league = Competition.objects.select_for_update().get(pk=1)
    if league.fixture_set.exists() or league.match_set.exists():
        raise ValueError("Ya hay un calendario o partidas registradas.")
    players = list(league.players.all())
    if len(players) < 2:
        raise ValueError("Se necesitan al menos dos jugadores.")
    SystemRandom().shuffle(players)
    if len(players) % 2:
        players.append(None)
    half = len(players) - 1
    fixtures = []
    for index, battleplan in enumerate(round_maps(half)):
        for first, second in zip(players[:len(players) // 2], reversed(players)):
            if not first or not second:
                continue
            if index >= half:
                first, second = second, first
            fixtures.append(Fixture(
                competition=league, first=first, second=second, round_number=index + 1,
                battleplan=battleplan,
                start=START, end=END))
        players.insert(1, players.pop())
    Fixture.objects.bulk_create(fixtures)
