import django
import os
from django.core.management import call_command
from django.db import connection

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
django.setup()

# Serialize migrations across replicas during rollouts.
with connection.cursor() as cursor:
    cursor.execute("SELECT pg_advisory_lock(873401)")
    try:
        call_command("migrate", interactive=False)
    finally:
        cursor.execute("SELECT pg_advisory_unlock(873401)")
