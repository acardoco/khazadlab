from django.db import migrations
from django.db.models import Min, Max


def open_calendar(apps, schema_editor):
    fixtures = apps.get_model("league", "Fixture").objects
    for league in apps.get_model("league", "Competition").objects.filter(mode="league"):
        games = fixtures.filter(competition=league)
        dates = games.aggregate(start=Min("start"), end=Max("end"))
        if dates["start"]:
            games.update(**dates)


class Migration(migrations.Migration):
    dependencies = [("league", "0007_remove_match_one_pending_report_and_more")]
    operations = [migrations.RunPython(open_calendar)]
