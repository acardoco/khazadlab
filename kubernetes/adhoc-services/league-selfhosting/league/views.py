from io import BytesIO

from PIL import Image, ImageOps
from django.contrib.auth.models import User
from .armies import ICONS, unit_stats, FACTIONS
from .models import Profile
from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from django.db import transaction
from django.db.models import Q, Max
from django.utils import timezone
from .schedule import enroll
from .models import Competition, Match, Fixture
from .services import standings


class ReportForm(forms.ModelForm):
    class Meta:
        model = Match
        fields = ["fixture", "opponent", "result", "faction", "rival_faction", "army", "score", "tactics", "rival_score", "rival_tactics"]
        labels = {"opponent": "Rival", "result": "Tu resultado", "fixture": "Partida",
                  "score": "Tus puntos", "tactics": "Tus tácticas",
                  "rival_score": "Puntos del rival", "rival_tactics": "Tácticas del rival"}

    def __init__(self, competition, player, data=None):
        instance = Match(competition=competition, reporter=player)
        super().__init__(data, instance=instance)
        self.initial["faction"] = Profile.objects.filter(user=player).values_list("faction", flat=True).first() or ""
        self.fields["army"].help_text = "Una unidad por línea. Repite la línea por cada copia."
        for name in ("faction", "rival_faction"):
            self.fields[name] = forms.ChoiceField(label=self.fields[name].label, choices=FACTIONS, required=False)
        if competition.fixture_set.exists():
            del self.fields["opponent"]
            field = self.fields["fixture"]
            field.required = True
            field.queryset = competition.fixture_set.filter(
                Q(first=player) | Q(second=player), match__isnull=True
            ).select_related("first", "second").order_by("round_number")
        else:
            del self.fields["fixture"]
        if "opponent" in self.fields:
            self.fields["opponent"].queryset = competition.players.exclude(pk=player.pk)


    def clean(self):
        data = super().clean()
        fixture = data.get("fixture")
        if fixture:
            self.instance.opponent = (fixture.second if fixture.first == self.instance.reporter
                                      else fixture.first)
        return data


def competition():
    return Competition.objects.get(pk=1)


def home(request, form=None):
    league = competition()
    matches = league.match_set.select_related("reporter", "opponent").order_by("-pk")
    member = request.user.is_authenticated and league.players.filter(pk=request.user.pk).exists()
    deadline = league.fixture_set.aggregate(end=Max("end"))["end"]
    if member and form is None and not deadline:
        form = ReportForm(league, request.user)
    rivals = {}
    if member:
        games = league.fixture_set.filter(Q(first=request.user) | Q(second=request.user))
        for game in games.select_related("first", "second", "match").order_by("round_number"):
            rival = game.second if game.first == request.user else game.first
            rivals.setdefault(rival.username, []).append(game)
    return render(request, "home.html", {
        "rivals": sorted(rivals.items()), "total_games": sum(map(len, rivals.values())),
        "scheduled": deadline is not None, "deadline": deadline,
        "closed": deadline is not None and timezone.localdate() > deadline,
        "icons": ICONS, "league": league, "member": member, "form": form,
        "rows": standings(league.players.select_related("profile").defer("profile__photo"), matches),
        "recent": matches.filter(confirmed=True)[:10],
        "pending": matches.filter(opponent=request.user, confirmed=False) if member else [],
        "sent": matches.filter(reporter=request.user, confirmed=False) if member else [],
    })


def register(request):
    form = UserCreationForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        form.save()
        return redirect("/login/")
    return render(request, "registration/login.html", {"form": form, "signup": True})


@login_required
@require_POST
def join(request):
    enroll(request.user)
    return redirect("/")


@login_required
@require_POST
@transaction.atomic
def report(request):
    league = get_object_or_404(Competition.objects.select_for_update(), pk=1, players=request.user)
    if league.fixture_set.exists():
        fixture = get_object_or_404(league.fixture_set.select_for_update().filter(
            Q(first=request.user) | Q(second=request.user)), pk=request.POST.get("fixture"))
        return redirect("duel", pk=fixture.pk)
    form = ReportForm(league, request.user, request.POST)
    if not form.is_valid():
        return home(request, form)
    game = form.instance
    if Match.objects.filter(competition=league, reporter=request.user,
                            opponent=game.opponent, confirmed=False).exists():
        form.add_error(None, "Ya tienes una partida pendiente con ese rival.")
        return home(request, form)
    form.save()
    return redirect("/")


@login_required
@require_POST
def resolve(request, pk):
    pending = Match.objects.filter(pk=pk, opponent=request.user, confirmed=False)
    fixture_id = pending.values_list("fixture_id", flat=True).first()
    action = request.POST.get("action")
    if action == "accept":
        pending.update(confirmed=True)
    elif action == "reject":
        pending.delete()
    if fixture_id:
        return redirect("duel", pk=fixture_id)
    return redirect("/")


def calendar(request):
    fixtures = competition().fixture_set.select_related(
        "first", "second", "match", "match__reporter").order_by("round_number", "pk")
    return render(request, "calendar.html", {"fixtures": fixtures})


def analysis(request):
    from .analytics import comparisons, radar_axes, summarize

    league = competition()
    players = dict(league.players.order_by("username").values_list("username", "profile__faction"))
    selected = request.GET.get("jugador", request.user.get_username())
    if selected not in players:
        selected = ""
    metrics = {"rate": "% de victorias", "wins": "Victorias", "score": "PV totales",
               "average": "PV por partida", "tactics": "Tácticas", "points": "Puntos de liga"}
    metric = request.GET.get("metric", "rate")
    if metric not in metrics:
        metric = "rate"
    matches = league.match_set.filter(confirmed=True).select_related(
        "reporter", "opponent", "fixture").order_by("fixture__round_number", "pk")
    games = []
    player_games = {player: [] for player in players}
    for match in matches:
        for player, rival, faction, score, tactics, result in [
            (match.reporter, match.opponent, match.rival_faction, match.score,
             match.tactics, match.result),
            (match.opponent, match.reporter, match.faction, match.rival_score,
             match.rival_tactics, {"W": "L", "L": "W", "D": "D"}[match.result]),
        ]:
            game = {"player": player.username, "rival": rival.username,
                          "pk": match.pk, "rivalScore": match.rival_score if player == match.reporter else match.score,
                          "faction": faction or "Sin registrar", "score": score,
                          "tactics": tactics, "result": result,
                          "map": match.fixture.battleplan if match.fixture else "Sin mapa",
                          "round": match.fixture.round_number if match.fixture else match.pk}
            player_games[player.username].append(game)
            if not selected or player.username == selected:
                games.append(game)
    groups = [("faction", "Contra facciones"), ("rival", "Contra jugadores")]
    if selected:
        groups.append(("map", "Por mapa"))
    else:
        groups.append(("player", "Rendimiento individual"))
    return render(request, "analysis.html", {
        "players": players, "banner": players.get(selected), "selected": selected, "games": games,
        "radar": radar_axes(player_games, selected),
        "metrics": metrics, "metric": metric, "indicator": metrics[metric],
        "stats": summarize(games), "played": len(games) if selected else len(games) // 2,
        "icons": ICONS, "charts": [(title, comparisons(games, key, metric)) for key, title in groups],
    })


class ProfileForm(forms.ModelForm):
    photo = forms.FileField(
        label="Foto de jugador", required=False,
        help_text="JPG, PNG o WebP de hasta 5 MB. La foto se ajusta al marco de tu perfil público.",
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
    remove_photo = forms.BooleanField(label="Quitar foto", required=False)

    def clean_photo(self):
        upload = self.cleaned_data["photo"]
        if not upload:
            return None
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Elige una imagen de hasta 5 MB.")
        try:
            with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as image:
                if image.width * image.height > 20000000:
                    raise forms.ValidationError("Elige una imagen de hasta 20 megapíxeles.")
                image.thumbnail((600, 600))
                portrait = ImageOps.pad(ImageOps.exif_transpose(image).convert("RGB"),
                                        (160, 160), color="#101719")
                output = BytesIO()
                portrait.save(output, "JPEG", quality=88)
                return output.getvalue()
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise forms.ValidationError("Elige una foto JPG, PNG o WebP válida.") from error

    faction = forms.ChoiceField(label="Facción habitual", choices=FACTIONS, required=False)

    class Meta:
        model = User
        fields = ["username"]
        labels = {"username": "Nombre de jugador y de acceso"}


@login_required
@transaction.atomic
def profile(request):
    player = User.objects.get(pk=request.user.pk)
    current = Profile.objects.defer("photo").filter(user=player).first()
    form = ProfileForm(request.POST if request.method == "POST" else None, request.FILES or None, instance=player,
                       initial={"faction": current.faction if current else ""})
    if form.is_valid():
        form.save()
        changes = {"faction": form.cleaned_data["faction"]}
        if form.cleaned_data["remove_photo"] or form.cleaned_data["photo"]:
            changes["photo"] = None if form.cleaned_data["remove_photo"] else form.cleaned_data["photo"]
        Profile.objects.update_or_create(user=player, defaults=changes)
        return redirect("/")
    return render(request, "edit.html", {"form": form, "icons": ICONS, "title": "Mi perfil", "active_faction": form["faction"].value()})


def armies(request):
    import json
    from django.urls import reverse
    from django.utils.text import slugify
    from .artwork import UNIT_ICONS
    from .armies import units
    matches = competition().match_set.filter(confirmed=True).select_related(
        "reporter", "opponent", "fixture").order_by("-fixture__round_number", "-pk")
    names = {}
    for game in matches:
        keys = []
        for name in units(game.army + "\n" + game.rival_army):
            names.setdefault(name.casefold(), name)
            keys.append(names[name.casefold()])
        game.unit_keys = json.dumps(keys)
    ranking = unit_stats(matches)
    for row in ranking:
        slug = slugify(row["name"])
        if slug in UNIT_ICONS:
            row["icon"] = reverse("unit-icon", args=[slug])
    return render(request, "armies.html", {"matches": matches, "ranking": ranking,
                                            "icons": ICONS})


@login_required
@transaction.atomic
def edit_army(request, pk):
    game = get_object_or_404(Match.objects.select_for_update().filter(
        Q(reporter=request.user) | Q(opponent=request.user)), pk=pk, confirmed=True)
    prefix = "" if game.reporter_id == request.user.pk else "rival_"
    fields = [prefix + "faction", prefix + "army"]
    army_form = forms.modelform_factory(Match, fields=fields,
        labels={fields[0]: "Facción de esta partida", fields[1]: "Lista opcional"},
        widgets={fields[0]: forms.Select(choices=FACTIONS)},
        help_texts={fields[1]: "Una unidad por línea. Repite la línea por cada copia."})
    form = army_form(request.POST if request.method == "POST" else None, instance=game)
    form.fields[fields[0]] = forms.ChoiceField(label="Facción de esta partida", choices=FACTIONS, required=False)
    if form.is_valid():
        form.save()
        return redirect("/listas/")
    return render(request, "edit.html", {"form": form, "icons": ICONS, "title": "Mi ejército",
                                         "game": game, "active_faction": form[fields[0]].value()})


class PreparationForm(forms.Form):
    faction = forms.ChoiceField(label="Facción de esta jornada", choices=FACTIONS)
    army = forms.CharField(label="Lista opcional", required=False, max_length=5000,
                           widget=forms.Textarea(attrs={"rows": 7}),
                           help_text="Una unidad por línea. Repite la línea por cada copia.")


class ScoreForm(forms.ModelForm):
    class Meta:
        model = Match
        fields = ["score", "tactics", "rival_score", "rival_tactics"]
        labels = {"score": "Tus PV", "tactics": "Tus tácticas",
                  "rival_score": "PV del rival", "rival_tactics": "Tácticas del rival"}

    def clean(self):
        data = super().clean()
        if "score" in data and "rival_score" in data:
            difference = data["score"] - data["rival_score"]
            self.instance.result = "W" if difference > 0 else "L" if difference < 0 else "D"
        return data


@login_required
@transaction.atomic
def duel(request, pk):
    league = Competition.objects.get(pk=1)
    fixture = get_object_or_404(league.fixture_set.select_for_update().filter(
        Q(first=request.user) | Q(second=request.user)).select_related("first", "second"), pk=pk)
    is_first = fixture.first_id == request.user.pk
    side, other = ("first", "second") if is_first else ("second", "first")
    rival = getattr(fixture, other)
    match = Match.objects.filter(fixture=fixture).select_related("reporter", "opponent").first()
    faction = getattr(fixture, side + "_faction")
    army = getattr(fixture, side + "_army")
    rival_faction = getattr(fixture, other + "_faction")
    rival_army = getattr(fixture, other + "_army")
    action = request.POST.get("action")
    preparation = PreparationForm(request.POST if action == "prepare" else None, initial={
        "faction": faction or getattr(request.user, "profile", None) and request.user.profile.faction,
        "army": army})
    if not match and preparation.is_valid():
        for key, value in preparation.cleaned_data.items():
            setattr(fixture, side + "_" + key, value)
        fixture.save()
        return redirect("duel", pk=pk)
    ready = bool(faction and rival_faction)
    score_form = None
    if not match and ready:
        report = Match(competition=league, fixture=fixture, reporter=request.user, opponent=rival,
                       faction=faction, army=army, rival_faction=rival_faction, rival_army=rival_army)
        score_form = ScoreForm(request.POST if action == "score" else None, instance=report)
        if score_form.is_valid():
            score_form.save()
            return redirect("duel", pk=pk)
    if match:
        reported = match.reporter_id == request.user.pk
        faction, rival_faction = ((match.faction, match.rival_faction) if reported else
                                  (match.rival_faction, match.faction))
        army, rival_army = ((match.army, match.rival_army) if reported else
                            (match.rival_army, match.army))
    return render(request, "duel.html", {
        "fixture": fixture, "rival": rival, "match": match, "icons": ICONS,
        "preparation": preparation, "score_form": score_form, "faction": faction,
        "army": army, "rival_faction": rival_faction, "rival_army": rival_army,
        "ready": ready or bool(match),
    })
