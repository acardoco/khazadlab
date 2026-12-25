from django.core.management.base import BaseCommand, CommandError
from league.schedule import launch


class Command(BaseCommand):
    help = "Publicar el calendario inicial de ida y vuelta."

    def handle(self, **options):
        try:
            launch()
        except ValueError as error:
            raise CommandError(str(error)) from error
