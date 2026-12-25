from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from league.records import new_campaign
from league.starcraft import settle_deadlines


class Command(BaseCommand):
    help = "Cerrar la campaña de StarCraft y vaciar el mapa conservando los récords."

    @transaction.atomic
    def handle(self, **options):
        settle_deadlines()
        new_campaign(timezone.now())
        self.stdout.write("Campaña nueva iniciada. Los récords anteriores se conservan.")
