from django.db import migrations
from django.db.models.functions import Lower, Trim


def normalize_factions(apps, schema_editor):
    fields = {
        "Profile": ["faction"],
        "Match": ["faction", "rival_faction"],
        "Fixture": ["first_faction", "second_faction"],
    }
    for model, names in fields.items():
        records = apps.get_model("league", model).objects.using(schema_editor.connection.alias)
        for name in names:
            records.alias(previous=Lower(Trim(name))).filter(
                previous__in=["fyreslayers", "khazalid holds", "khazalite holds"]
            ).update(**{name: "Khazalite Holds"})


class Migration(migrations.Migration):
    dependencies = [("league", "0008_open_calendar")]
    operations = [migrations.RunPython(normalize_factions, migrations.RunPython.noop)]
