"""Lasting history of the sector: who ruled what, and for how long."""
from collections import Counter, defaultdict
from datetime import timedelta
from itertools import groupby
from operator import itemgetter

from django.db import transaction
from django.db.models import Max

from .models import Battle, Campaign, Challenge, Commander, Planet, Reign


def majority(planets):
    """Planets needed to hold at least half of the sector."""
    return (planets + 1) // 2


@transaction.atomic
def record_control(when):
    """Bring the open reigns in line with the current planet owners."""
    # The open campaign doubles as the lock for every change of control.
    Campaign.objects.select_for_update().get(end=None)
    holders = dict(Planet.objects.values_list("pk", "owner_id"))
    totals = Counter(owner for owner in holders.values() if owner)
    # The sector has an odd number of planets, so two emperors are impossible.
    holders[Reign.EMPIRE] = next(
        (owner for owner, count in totals.items() if count >= majority(len(holders))), None)
    reigns = {reign.planet: reign for reign in Reign.objects.filter(end=None)}
    for planet, holder in holders.items():
        reign = reigns.get(planet)
        if reign and reign.commander_id == holder:
            continue
        moment = when
        if reign:
            moment = max(when, reign.start)
            reign.end = moment
            reign.save(update_fields=["end"])
        if holder:
            Reign.objects.create(planet=planet, commander_id=holder, start=moment)


@transaction.atomic
def new_campaign(now):
    """Empty the map for a fresh start. Reigns and confirmed battles are kept."""
    campaign = Campaign.objects.select_for_update().get(end=None)
    Battle.objects.filter(confirmed=False).delete()
    Challenge.objects.filter(status__in=["waiting", "accepted"]).update(status="cancelled")
    Planet.objects.update(owner=None, faction="")
    record_control(now)
    campaign.end = now
    campaign.save(update_fields=["end"])
    Campaign.objects.create()


def campaign_start():
    """When the current campaign began, or None during the first one."""
    return Campaign.objects.aggregate(last=Max("end"))["last"]


def duration(delta):
    minutes = int(delta.total_seconds()) // 60
    days, hours = minutes // 1440, minutes % 1440 // 60
    if days:
        text = "1 día" if days == 1 else f"{days} días"
        return f"{text} y {hours} h" if hours and days < 10 else text
    if hours:
        return f"{hours} h"
    return f"{minutes} min" if minutes else "menos de 1 min"


def best(items, key):
    """Every item that shares the highest value, so ties are never hidden."""
    highest = max(map(key, items), default=None)
    return [item for item in items if key(item) == highest]


def peak(reigns, now):
    """Most planets held at once by one player, and the longest spell at that number."""
    steps = [(r.start, 1) for r in reigns] + [(r.end or now, -1) for r in reigns]
    level, since, top = 0, None, (0, timedelta(0), None)
    for moment, changes in groupby(sorted(steps), key=itemgetter(0)):
        change = sum(step for _, step in changes)
        if not change:
            continue
        if level:
            top = max(top, (level, moment - since, since))
        level, since = level + change, moment
    count, length, start = top
    return {"count": count, "length": length, "time": duration(length), "start": start,
            "end": start + length if start and start + length < now else None,
            "planets": [r.label for r in reigns
                        if start and r.start <= start and (r.end or now) > start]}


def hall_of_fame(now, since=None):
    """Records of every campaign, or only of those that began at `since`."""
    reigns = Reign.objects.select_related("commander").order_by("start", "pk")
    battles = Battle.objects.select_related("reporter", "opponent").filter(
        confirmed=True, points__isnull=False, rival_points__isnull=False).exclude(planet="")
    if since:
        reigns = reigns.filter(start__gte=since)
        battles = battles.filter(created__gte=since)
    labels = {planet.pk: planet.label for planet in Planet.objects.all()}
    ends = list(Campaign.objects.exclude(end=None).order_by("end").values_list("end", flat=True))
    domains, empires = [], []
    for reign in reigns:
        reign.length = (reign.end or now) - reign.start
        reign.time = duration(reign.length)
        reign.label = labels.get(reign.planet, reign.planet)
        reign.campaign = 1 + sum(end <= reign.start for end in ends)
        (domains if reign.planet else empires).append(reign)

    routs = []
    for game in battles.order_by("created"):
        margin = game.points - game.rival_points
        game.margin = margin if game.result == "W" else -margin if game.result == "L" else 0
        if game.margin > 0:
            game.label = labels.get(game.planet, game.planet)
            game.loser = game.opponent if game.result == "W" else game.reporter
            routs.append(game)

    held = defaultdict(list)
    for reign in domains:
        held[reign.commander_id].append(reign)
    rows = []
    for player in Commander.objects.filter(pk__in=held).order_by("callsign"):
        crowns = [reign for reign in empires if reign.commander_id == player.pk]
        rows.append({"player": player, "peak": peak(held[player.pk], now),
                     "conquests": len(held[player.pk]),
                     "longest": best(held[player.pk], lambda r: r.length)[0],
                     "crowns": len(crowns),
                     "crown_time": duration(sum((r.length for r in crowns), timedelta(0)))})
    rows.sort(key=lambda row: (-row["peak"]["count"], -row["peak"]["length"]))
    return {
        "rows": rows, "empires": empires[::-1],
        "domains": sorted(domains, key=lambda r: -r.length)[:8],
        "longest_domains": best(domains, lambda r: r.length),
        "longest_empires": best(empires, lambda r: r.length),
        "peaks": best(rows, lambda row: row["peak"]["count"]),
        "routs": best(routs, lambda game: game.margin),
        "campaigns": len(ends) + 1,
    }
