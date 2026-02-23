from django.db import migrations


def _column_names(schema_editor, table_name: str) -> set[str]:
    with schema_editor.connection.cursor() as cursor:
        return {c.name for c in schema_editor.connection.introspection.get_table_description(cursor, table_name)}


def forwards(apps, schema_editor):
    # We only want to run this against Postgres (Cloud SQL).
    if schema_editor.connection.vendor != "postgresql":
        return

    introspection = schema_editor.connection.introspection
    existing_tables = set(introspection.table_names())

    # 1) Ensure terminal_postmedia table exists (matches your current model definition)
    PostMedia = apps.get_model("terminal", "PostMedia")
    if PostMedia._meta.db_table not in existing_tables:
        schema_editor.create_model(PostMedia)

    # 2) Ensure terminal_feeditem.location_name column exists
    FeedItem = apps.get_model("terminal", "FeedItem")
    feed_table = FeedItem._meta.db_table
    cols = _column_names(schema_editor, feed_table)

    if "location_name" not in cols:
        field = FeedItem._meta.get_field("location_name")
        schema_editor.add_field(FeedItem, field)


class Migration(migrations.Migration):
    dependencies = [
        # IMPORTANT: set this to your latest terminal migration filename
        ("terminal", "0011_alter_feeditem_type"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]