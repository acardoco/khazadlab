from django.db import models
from django.contrib.auth.models import User

RESULTS = [("W", "Victoria"), ("D", "Empate"), ("L", "Derrota")]


class Competition(models.Model):
    game = models.CharField(max_length=100)
    mode = models.CharField(max_length=40, default="league")
    name = models.CharField(max_length=100)
    players = models.ManyToManyField(User)


class Fixture(models.Model):
    first_faction = models.CharField(max_length=70, blank=True)
    second_faction = models.CharField(max_length=70, blank=True)
    first_army = models.TextField(max_length=5000, blank=True)
    second_army = models.TextField(max_length=5000, blank=True)
    competition = models.ForeignKey(Competition, on_delete=models.CASCADE)
    first = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    second = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    round_number = models.PositiveIntegerField()
    battleplan = models.CharField(max_length=80)
    start = models.DateField()
    end = models.DateField()

    def __str__(self):
        return f"J{self.round_number} · {self.first} vs {self.second} · {self.battleplan}"


class Match(models.Model):
    army = models.TextField("Tu lista (opcional)", max_length=5000, blank=True)
    rival_army = models.TextField("Lista del rival", max_length=5000, blank=True)
    faction = models.CharField("Tu facción", max_length=70, blank=True)
    rival_faction = models.CharField("Facción del rival", max_length=70, blank=True)
    fixture = models.OneToOneField(Fixture, null=True, blank=True, on_delete=models.PROTECT)
    score = models.PositiveIntegerField(default=0)
    tactics = models.PositiveIntegerField(default=0)
    rival_score = models.PositiveIntegerField(default=0)
    rival_tactics = models.PositiveIntegerField(default=0)
    competition = models.ForeignKey(Competition, on_delete=models.CASCADE)
    reporter = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reports")
    opponent = models.ForeignKey(User, on_delete=models.CASCADE)
    result = models.CharField(max_length=1, choices=RESULTS)
    confirmed = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(reporter=models.F("opponent")),
                                   name="different_players"),
            models.UniqueConstraint(fields=["competition", "reporter", "opponent"],
                                    condition=models.Q(confirmed=False, fixture__isnull=True),
                                    name="one_pending_report"),
        ]


class Profile(models.Model):
    photo = models.BinaryField(null=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    faction = models.CharField("Facción habitual", max_length=70, blank=True)


SC_FACTIONS = [(name, name) for name in ("Terran", "Zerg", "Protoss")]


class Commander(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    callsign = models.CharField("Nombre en StarCraft", max_length=150, unique=True)
    faction = models.CharField("Facción", max_length=16, choices=SC_FACTIONS, default="Terran")
    # Each player consents independently for each opponent.
    ready_for_2000 = models.ManyToManyField("self", symmetrical=False, related_name="proposals", blank=True)

    def save(self, *args, **kwargs):
        if self._state.adding and not self.callsign:
            self.callsign = self.user.username
            suffix = 1
            while Commander.objects.filter(callsign=self.callsign).exists():
                suffix += 1
                self.callsign = f"{self.user.username[:135]}-{suffix}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.callsign

    @property
    def color(self):
        palette = ("#5bd9ff", "#ffae58", "#61edac", "#d397ff", "#ff7797", "#e5ec71")
        if self.pk <= len(palette):
            return palette[self.pk - 1]
        # Golden-angle spacing for larger campaigns.
        return f"hsl({(self.pk * 137.508) % 360:.3f}deg 85% 72%)"


class CommanderIcon(models.Model):
    commander = models.OneToOneField(Commander, primary_key=True, on_delete=models.CASCADE)
    image = models.BinaryField()


class Planet(models.Model):
    name = models.CharField(max_length=30, primary_key=True)
    display_name = models.CharField("Nombre del planeta", max_length=30, blank=True)
    owner = models.ForeignKey(Commander, null=True, blank=True, on_delete=models.PROTECT)
    faction = models.CharField(max_length=16, choices=SC_FACTIONS, blank=True)

    @property
    def label(self):
        return self.display_name or self.name


class Challenge(models.Model):
    planet = models.ForeignKey(Planet, on_delete=models.PROTECT)
    challenger = models.ForeignKey(Commander, related_name="challenges", on_delete=models.PROTECT)
    defender = models.ForeignKey(Commander, related_name="defenses", on_delete=models.PROTECT)
    deadline = models.DateTimeField()
    status = models.CharField(max_length=12, default="waiting", choices=[
        ("waiting", "Pendiente"), ("accepted", "Aceptado"), ("completed", "Finalizado"),
        ("forfeit", "Abandono"), ("cancelled", "Cancelado")])

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(challenger=models.F("defender")),
                                   name="different_challengers"),
            models.UniqueConstraint(fields=["planet"], condition=models.Q(status__in=["waiting", "accepted"]),
                                    name="one_active_challenge_per_planet"),
        ]


class Campaign(models.Model):
    """The open campaign has no end. Each one begins when the previous one ends."""
    end = models.DateTimeField(null=True, blank=True)


class Reign(models.Model):
    """An unbroken spell in control of a planet, or of the title of emperor."""
    EMPIRE = ""

    # Not a foreign key, like Battle.planet, so the record outlives the map.
    planet = models.CharField(max_length=30, blank=True)
    commander = models.ForeignKey(Commander, on_delete=models.PROTECT)
    start = models.DateTimeField()
    end = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["planet"], condition=models.Q(end=None),
                                    name="one_open_reign_per_planet"),
        ]


class Battle(models.Model):
    challenge = models.OneToOneField(Challenge, null=True, blank=True, on_delete=models.PROTECT)
    reporter = models.ForeignKey(Commander, on_delete=models.PROTECT, related_name="reports")
    opponent = models.ForeignKey(Commander, on_delete=models.PROTECT, related_name="received")
    planet = models.CharField(max_length=30, blank=True)
    faction = models.CharField(max_length=16)
    rival_faction = models.CharField(max_length=16)
    limit = models.PositiveIntegerField(default=1000)
    minerals = models.PositiveIntegerField()
    rival_minerals = models.PositiveIntegerField()
    points = models.PositiveIntegerField(null=True, blank=True)
    rival_points = models.PositiveIntegerField(null=True, blank=True)
    upgrades = models.TextField(max_length=500, blank=True)
    result = models.CharField(max_length=1, choices=RESULTS)
    confirmed = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~models.Q(reporter=models.F("opponent")),
                                   name="different_commanders"),
        ]

    @property
    def winner(self):
        if self.result == "W":
            return self.reporter
        if self.result == "L":
            return self.opponent
        return None
