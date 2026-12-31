from calendar import monthrange
from collections import Counter, defaultdict
from urllib.parse import urlencode

from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Q
from django.http import Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from .models import Battle, Challenge, Commander, CommanderIcon, Planet, Reign, SC_FACTIONS
from .portraits import PortraitField
from .records import campaign_start, duration, hall_of_fame, majority, record_control


PLANETS = ("Korhal", "Nix", "Oria", "Talos", "Véspera", "Char", "Aiur", "Silex", "Eos")
ACTIVE = ("waiting", "accepted")


def next_month(now):
    local = timezone.localtime(now)
    month = local.month % 12 + 1
    year = local.year + (month == 1)
    return local.replace(year=year, month=month, day=min(local.day, monthrange(year, month)[1]))


def expire(duel, now):
    # The caller holds the challenge row lock until the transfer is committed.
    if duel.status != "waiting" or duel.deadline > now:
        return
    transferred = Planet.objects.filter(pk=duel.planet_id, owner=duel.defender_id).update(
        owner_id=duel.challenger_id, faction="")
    duel.status = "forfeit" if transferred else "cancelled"
    duel.save(update_fields=["status"])
    if transferred:
        # The planet changed hands at the deadline, not when somebody opened the page.
        record_control(duel.deadline)


@transaction.atomic
def settle_deadlines():
    now = timezone.now()
    due = Challenge.objects.select_for_update().filter(status="waiting", deadline__lte=now)
    for duel in due.order_by("deadline", "pk"):
        expire(duel, now)


def opponents(commander):
    return Commander.objects.exclude(pk=commander.pk).order_by("callsign")


def agreements(commander):
    sent = set(commander.ready_for_2000.values_list("pk", flat=True))
    received = set(commander.proposals.values_list("pk", flat=True))
    agreed = sent & received
    return [{"player": rival, "sent": rival.pk in sent, "received": rival.pk in received,
             "limit": 2000 if rival.pk in agreed else 1000}
            for rival in opponents(commander)]


class CommanderForm(forms.ModelForm):
    photo = PortraitField(label="Subir icono", required=False,
                          widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
    remove_photo = forms.BooleanField(label="Volver al icono de la plantilla", required=False)

    class Meta:
        model = Commander
        fields = ["callsign", "faction"]

    def clean_callsign(self):
        name = self.cleaned_data["callsign"]
        if Commander.objects.exclude(pk=self.instance.pk).filter(callsign__iexact=name).exists():
            raise forms.ValidationError("Ya hay un jugador con ese nombre en StarCraft.")
        return name


@login_required
@transaction.atomic
def profile(request):
    player = get_object_or_404(Commander.objects.select_for_update(), user=request.user)
    form = CommanderForm(request.POST if request.method == "POST" else None,
                         request.FILES or None, instance=player)
    if form.is_valid():
        form.save()
        if form.cleaned_data["photo"]:
            CommanderIcon.objects.update_or_create(commander=player,
                                                   defaults={"image": form.cleaned_data["photo"]})
        elif form.cleaned_data["remove_photo"]:
            CommanderIcon.objects.filter(commander=player).delete()
        return redirect("galaxy")
    return render(request, "commander.html", {
        "galaxy": True, "commander": player, "editor": form, "factions": SC_FACTIONS,
        "has_icon": CommanderIcon.objects.filter(commander=player).exists(),
    })


@require_safe
@never_cache
def icon(request, pk):
    player = get_object_or_404(Commander.objects.select_related("commandericon"), pk=pk)
    upload = getattr(player, "commandericon", None)
    if upload:
        return HttpResponse(bytes(upload.image), content_type="image/jpeg")
    return render(request, "commander_icon.svg", {"faction": player.faction}, content_type="image/svg+xml")


@login_required
@require_POST
@permission_required("league.change_planet", raise_exception=True)
def rename_planet(request, name):
    label = request.POST.get("display_name", "").strip()
    with transaction.atomic():
        # Lock in a consistent order so concurrent edits cannot claim the same name.
        worlds = {p.pk: p for p in Planet.objects.select_for_update().order_by("pk")}
        if name not in worlds:
            raise Http404
        if not label or len(label) > 30:
            error = "El nombre debe tener entre 1 y 30 caracteres."
        elif any(p.label.casefold() == label.casefold() for p in worlds.values() if p.pk != name):
            error = "Ya hay un planeta con ese nombre."
        else:
            world = worlds[name]
            world.display_name = label
            world.save(update_fields=["display_name"])
            return redirect(reverse("galaxy") + "?" + urlencode({"planeta": name}) + "#registro")
    return galaxy(request, error=error, selected=name)


@login_required
@require_POST
def set_faction(request, name):
    faction = request.POST.get("faction")
    if faction != "" and faction not in dict(SC_FACTIONS):
        return HttpResponseBadRequest("Facción desconocida.")
    settle_deadlines()
    player = get_object_or_404(Commander, user=request.user)
    if not Planet.objects.filter(pk=name, owner=player).update(faction=faction):
        raise Http404
    return redirect(reverse("galaxy") + "?" + urlencode({"planeta": name}) + "#registro")


class BattleForm(forms.ModelForm):
    limit = forms.TypedChoiceField(label="Tamaño de la partida", coerce=int,
                                   choices=[(1000, "1.000 minerales"), (2000, "2.000 minerales")])
    faction = forms.ChoiceField(label="Tu facción", choices=SC_FACTIONS)
    rival_faction = forms.ChoiceField(label="Facción rival", choices=SC_FACTIONS)
    minerals = forms.IntegerField(label="Tus minerales", min_value=1)
    rival_minerals = forms.IntegerField(label="Minerales del rival", min_value=1)
    points = forms.IntegerField(label="Tus puntos (opcional)", min_value=0, max_value=9999, required=False)
    rival_points = forms.IntegerField(label="Puntos del rival (opcional)", min_value=0, max_value=9999,
                                      required=False)

    class Meta:
        model = Battle
        fields = ["opponent", "limit", "faction", "rival_faction", "minerals", "rival_minerals",
                  "points", "rival_points", "result"]
        labels = {"opponent": "Rival", "result": "Tu resultado"}

    def __init__(self, commander, data=None, duel=None):
        battle = Battle(reporter=commander, faction=commander.faction, rival_faction="Zerg",
                        minerals=1000, rival_minerals=1000, challenge=duel,
                        planet=duel.planet_id if duel else "")
        super().__init__(data, instance=battle, label_suffix="")
        self.fields["opponent"].queryset = opponents(commander)
        self.fields["opponent"].empty_label = "Elige rival"

    def clean(self):
        data = super().clean()
        if (data.get("points") is None) != (data.get("rival_points") is None) and not (
                {"points", "rival_points"} & self.errors.keys()):
            self.add_error("points", "Indica los puntos de los dos o de ninguno.")
        rival = data.get("opponent")
        if not rival:
            return data
        player = self.instance.reporter
        duel = self.instance.challenge
        if duel and {duel.challenger_id, duel.defender_id} != {player.pk, rival.pk}:
            raise forms.ValidationError("El rival debe ser el del desafío.")
        limit = data.get("limit")
        if not limit:
            return data
        # The agreement unlocks 2000, but each battle still chooses its own size.
        if limit == 2000 and not (player.ready_for_2000.filter(pk=rival.pk).exists()
                                  and rival.ready_for_2000.filter(pk=player.pk).exists()):
            self.add_error("limit", "Para jugar a 2.000 tenéis que aceptarlo los dos en Acuerdos.")
        for field in ("minerals", "rival_minerals"):
            if data.get(field, 0) > limit:
                self.add_error(field, f"El límite de esta partida es de {limit} minerales.")
        return data


def galaxy(request, battle_form=None, error="", selected=""):
    settle_deadlines()
    commander = getattr(request.user, "commander", None)
    since = campaign_start()
    battles = Battle.objects.select_related("reporter", "opponent").order_by("-pk")
    history = list(battles.filter(confirmed=True))
    worlds = Planet.objects.select_related("owner").in_bulk()
    pending = list(battles.filter(Q(opponent=commander) | Q(reporter=commander),
                                  confirmed=False)) if commander else []
    for game in history + pending:
        game.planet_label = worlds[game.planet].label if game.planet in worlds else game.planet
    challenges = Challenge.objects.select_related("challenger", "defender")
    active = {d.planet_id: d for d in challenges.filter(status__in=ACTIVE).select_related("battle")}
    forfeits = challenges.filter(status="forfeit").order_by("-deadline")
    if since:
        history = [game for game in history if game.created >= since]
        forfeits = forfeits.filter(deadline__gte=since)
    now = timezone.now()
    reigns = {r.planet: r for r in Reign.objects.filter(end=None).select_related("commander")}
    for reign in reigns.values():
        reign.time = duration(now - reign.start)
    events = defaultdict(list)
    participants = defaultdict(set)
    counts = Counter()
    for game in history:
        if game.planet:
            events[game.planet].append({"date": game.created, "game": game})
            participants[game.planet].update((game.reporter_id, game.opponent_id))
            counts[game.planet] += 1
    for transfer in forfeits:
        transfer.planet_label = worlds[transfer.planet_id].label
        events[transfer.planet_id].append({"date": transfer.deadline, "transfer": transfer})
    planets = []
    for name in PLANETS:
        duel = active.get(name)
        rival = None
        if duel and commander:
            if commander == duel.challenger:
                rival = duel.defender
            elif commander == duel.defender:
                rival = duel.challenger
        world = worlds[name]
        planets.append({"name": name, "label": world.label, "owner": world.owner, "count": counts[name],
                        "faction": (world.faction or world.owner.faction) if world.owner else "",
                        "override": world.faction,
                        "players": len(participants[name]),
                        "events": sorted(events[name], key=lambda event: event["date"], reverse=True),
                        "duel": duel, "rival": rival, "reign": reigns.get(name)})
    totals = Counter(p.owner_id for p in worlds.values())
    players = Commander.objects.order_by("pk")
    ranking = sorted(((p, totals[p.pk]) for p in players), key=lambda row: -row[1])
    context = {"galaxy": True, "commander": commander, "planets": planets, "error": error,
               "ranking": ranking, "history": history, "active_count": len(active),
               "forfeits": forfeits, "factions": SC_FACTIONS, "emperor": reigns.get(Reign.EMPIRE),
               "selected": battle_form.instance.planet if battle_form is not None else selected or request.GET.get("planeta", "")}
    if commander:
        context.update({
            "battle_form": battle_form or BattleForm(commander),
            "agreements": agreements(commander),
            "pending": pending,
        })
    return render(request, "starcraft.html", context)


@require_safe
def analysis(request):
    settle_deadlines()
    include_free = request.GET.get("libres") == "1"
    games = Battle.objects.filter(confirmed=True)
    since = campaign_start()
    if since:
        games = games.filter(created__gte=since)
    if not include_free:
        games = games.exclude(planet="")
    results = defaultdict(Counter)
    for reporter, opponent, result in games.values_list("reporter_id", "opponent_id", "result"):
        results[reporter][result] += 1
        results[opponent][{"W": "L", "L": "W", "D": "D"}[result]] += 1

    owned = defaultdict(list)
    for world in sorted(Planet.objects.all(), key=lambda p: p.label.casefold()):
        owned[world.owner_id].append(world)

    rows = []
    for player in Commander.objects.order_by("callsign"):
        result = results[player.pk]
        played = sum(result.values())
        rows.append({
            "player": player, "worlds": owned[player.pk], "planets": len(owned[player.pk]),
            "played": played, "wins": result["W"], "draws": result["D"], "losses": result["L"],
            "rate": round(100 * result["W"] / played) if played else None,
        })

    def leaders(metric):
        highest = max((row[metric] for row in rows), default=0)
        return [row for row in rows if highest and row[metric] == highest]

    order = request.GET.get("orden", "planetas")
    if order not in ("planetas", "victorias"):
        order = "planetas"
    metric = "wins" if order == "victorias" else "planets"
    rows.sort(key=lambda row: -row[metric])
    for index, row in enumerate(rows):
        if index == 0 or row[metric] != rows[index - 1][metric]:
            rank = index + 1
        row["rank"] = rank
    return render(request, "sector_analysis.html", {
        "galaxy": True, "commander": getattr(request.user, "commander", None),
        "rows": rows, "order": order, "include_free": include_free,
        "planet_leaders": leaders("planets"), "win_leaders": leaders("wins"),
        "neutral": owned[None], "total": len(PLANETS),
        "controlled": len(PLANETS) - len(owned[None]),
        "played": sum(row["played"] for row in rows) // 2,
    })


@require_safe
def records(request):
    settle_deadlines()
    now = timezone.now()
    since = campaign_start()
    current = request.GET.get("campana") == "actual"
    totals = Counter(Planet.objects.exclude(owner=None).values_list("owner", flat=True))
    emperor = Reign.objects.filter(end=None, planet=Reign.EMPIRE).select_related("commander").first()
    if emperor:
        emperor.time = duration(now - emperor.start)
        emperor.planets = totals[emperor.commander_id]
    return render(request, "sector_records.html", {
        "galaxy": True, "commander": getattr(request.user, "commander", None),
        "current": current, "emperor": emperor, "needed": majority(len(PLANETS)),
        "closest": max(totals.values(), default=0), "total": len(PLANETS),
        **hall_of_fame(now, since if current else None),
    })


@login_required
@require_POST
def join(request):
    Commander.objects.get_or_create(user=request.user)
    return redirect("galaxy")


@login_required
@require_POST
def agree(request, pk):
    player = get_object_or_404(Commander, user=request.user)
    rival = get_object_or_404(opponents(player), pk=pk)
    player.ready_for_2000.add(rival)
    return redirect("/starcraft/#acuerdos")


@login_required
@require_POST
def challenge(request):
    player = get_object_or_404(Commander, user=request.user)
    settle_deadlines()
    with transaction.atomic():
        world = get_object_or_404(Planet.objects.select_for_update(), pk=request.POST.get("planet"))
        defender = request.POST.get("defender", "")
        if world.challenge_set.filter(status__in=ACTIVE).exists():
            error = "Ya hay un desafío activo en ese planeta."
        elif world.owner_id and str(world.owner_id) != defender:
            error = "Solo puedes desafiar al jugador que controla el planeta."
        elif not defender.isdecimal() or len(defender) > 18 or not opponents(player).filter(pk=defender).exists():
            error = "Elige a otro jugador de la campaña."
        else:
            Challenge.objects.create(planet=world, challenger=player, defender_id=defender,
                                     deadline=next_month(timezone.now()))
            return redirect("/starcraft/#desafios")
    return galaxy(request, error=error)


@login_required
@require_POST
@transaction.atomic
def answer(request, pk):
    player = get_object_or_404(Commander, user=request.user)
    settle_deadlines()
    duel = get_object_or_404(Challenge.objects.select_for_update(), pk=pk)
    expire(duel, timezone.now())
    action = request.POST.get("action")
    if duel.status == "waiting":
        if player == duel.defender and action == "accept":
            duel.status = "accepted"
        elif player == duel.challenger and action == "withdraw":
            duel.status = "cancelled"
        elif player == duel.defender and action == "decline" and not duel.planet.owner_id:
            duel.status = "cancelled"
        else:
            return redirect("galaxy")
        duel.save(update_fields=["status"])
    return redirect("galaxy")


@login_required
@require_POST
@transaction.atomic
def report(request):
    commander = get_object_or_404(Commander, user=request.user)
    duel = None
    challenge_id = request.POST.get("challenge", "")
    if challenge_id or request.POST.get("planet"):
        if not challenge_id.isdecimal() or len(challenge_id) > 18:
            raise Http404
        duel = get_object_or_404(Challenge.objects.select_for_update().filter(
            Q(challenger=commander) | Q(defender=commander)), pk=challenge_id,
            status="accepted", planet_id=request.POST.get("planet"))
    form = BattleForm(commander, request.POST, duel)
    if form.is_valid():
        rival = form.cleaned_data["opponent"]
        Commander.objects.select_for_update().get(pk=min(commander.pk, rival.pk))
        if Battle.objects.filter(reporter__in=[commander, rival], opponent__in=[commander, rival],
                                 challenge=duel, confirmed=False).exists():
            form.add_error("opponent", "Ya hay una partida pendiente con este rival.")
        else:
            form.save()
            return redirect("/starcraft/#pendientes")
    return galaxy(request, form)


@login_required
@require_POST
@transaction.atomic
def resolve(request, pk):
    # Earlier forfeits must reach the history before this result does.
    settle_deadlines()
    game = Battle.objects.select_for_update().filter(
        pk=pk, opponent__user=request.user, confirmed=False).first()
    if not game:
        return redirect("galaxy")
    action = request.POST.get("action")
    if action == "accept":
        if game.challenge_id:
            duel = get_object_or_404(Challenge.objects.select_for_update(), pk=game.challenge_id,
                                     status="accepted")
            if game.winner:
                Planet.objects.filter(pk=duel.planet_id).exclude(owner=game.winner).update(
                    owner=game.winner, faction="")
                record_control(timezone.now())
            duel.status = "completed"
            duel.save(update_fields=["status"])
        game.confirmed = True
        game.save(update_fields=["confirmed"])
    elif action == "reject":
        game.delete()
    return redirect("galaxy")
