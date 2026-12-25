from django.db import models
from django.contrib.auth.models import User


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
    result = models.CharField(max_length=1, choices=[
        ("W", "Victoria"), ("D", "Empate"), ("L", "Derrota")])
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
