from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("terminal", "0012_repair_terminal_schema_missing_objects"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            DO $$
            BEGIN
              IF NOT EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name='terminal_feeditem'
                  AND column_name='attached_url'
              ) THEN
                ALTER TABLE terminal_feeditem
                ADD COLUMN attached_url varchar(500) NULL;
              END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE terminal_feeditem
            DROP COLUMN IF EXISTS attached_url;
            """,
        ),
    ]