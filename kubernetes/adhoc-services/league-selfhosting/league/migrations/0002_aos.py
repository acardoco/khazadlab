from django.db import migrations


def seed(apps, schema_editor):
    apps.get_model("league", "Competition").objects.create(
        pk=1, game="Warhammer · Age of Sigmar", name="Liga de los Reinos")


class Migration(migrations.Migration):
    dependencies = [("league", "0001_initial")]
    operations = [migrations.RunPython(seed)]
