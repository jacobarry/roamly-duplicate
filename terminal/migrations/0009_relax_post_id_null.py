# terminal/migrations/0009_relax_post_id_null.py
from django.db import migrations


FORWARD_SQL = """
DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name='terminal_save' AND column_name='feed_item_id'
  ) THEN
    ALTER TABLE terminal_save ALTER COLUMN feed_item_id DROP NOT NULL;
  ELSIF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name='terminal_save' AND column_name='post_id'
  ) THEN
    ALTER TABLE terminal_save ALTER COLUMN post_id DROP NOT NULL;
  END IF;
END $$;
"""

REVERSE_SQL = """
DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name='terminal_save' AND column_name='feed_item_id'
  ) THEN
    ALTER TABLE terminal_save ALTER COLUMN feed_item_id SET NOT NULL;
  ELSIF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_name='terminal_save' AND column_name='post_id'
  ) THEN
    ALTER TABLE terminal_save ALTER COLUMN post_id SET NOT NULL;
  END IF;
END $$;
"""


def forwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(FORWARD_SQL)


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(REVERSE_SQL)


class Migration(migrations.Migration):
    dependencies = [
        ("terminal", "0008_alter_feeditem_type"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]