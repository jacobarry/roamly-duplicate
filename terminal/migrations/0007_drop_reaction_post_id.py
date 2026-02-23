# terminal/migrations/0007_drop_reaction_post_id.py
from django.db import migrations


POSTGRES_SQL = "ALTER TABLE terminal_reaction DROP COLUMN IF EXISTS post_id;"
POSTGRES_REVERSE_SQL = """
    ALTER TABLE terminal_reaction
    ADD COLUMN post_id integer NULL;
"""


def forwards(apps, schema_editor):
    # SQLite test DB can't run this (and doesn't need to).
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(POSTGRES_SQL)


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(POSTGRES_REVERSE_SQL)


class Migration(migrations.Migration):

    dependencies = [
        ("terminal", "0006_feeditem_rating_alter_feeditem_type"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]