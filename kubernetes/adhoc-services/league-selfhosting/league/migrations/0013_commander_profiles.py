from django.db import migrations, models


def copy_names(apps, schema_editor):
    commanders = apps.get_model("league", "Commander").objects.using(schema_editor.connection.alias)
    for player in commanders.select_related("user"):
        commanders.filter(pk=player.pk).update(callsign=player.user.username)


class Migration(migrations.Migration):
    dependencies = [("league", "0012_planet_challenges")]

    operations = [
        migrations.AddField(
            model_name="commander",
            name="callsign",
            field=models.CharField(max_length=150, null=True),
        ),
        migrations.RunPython(copy_names, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="commander",
            name="callsign",
            field=models.CharField("Nombre en StarCraft", max_length=150, unique=True),
        ),
    ]
