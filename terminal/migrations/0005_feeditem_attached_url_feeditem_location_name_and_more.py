# terminal/migrations/0005_feeditem_attached_url_feeditem_location_name_and_more.py

import django.db.models.deletion
from django.db import migrations, models
from django.db.migrations.operations.special import SeparateDatabaseAndState


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0002_review_place_review_title"),
        ("terminal", "0004_feeditem_attached_url_feeditem_location_name_and_more"),
    ]

    operations = [
        SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                # These fields and table ALREADY exist in the database.
                # We only update Django's *state* to match.

                migrations.AddField(
                    model_name="feeditem",
                    name="attached_url",
                    field=models.URLField(blank=True, null=True),
                ),
                migrations.AddField(
                    model_name="feeditem",
                    name="location_name",
                    field=models.CharField(max_length=255, blank=True, default=""),
                ),
                migrations.CreateModel(
                    name="PostMedia",
                    fields=[
                        (
                            "id",
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        (
                            "image",
                            models.ImageField(
                                upload_to="terminal/post_media/%Y/%m/%d/"
                            ),
                        ),
                        (
                            "alt_text",
                            models.CharField(
                                max_length=200, blank=True, default=""
                            ),
                        ),
                        ("order", models.PositiveSmallIntegerField(default=0)),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        (
                            "feed_item",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="media",
                                to="terminal.feeditem",
                            ),
                        ),
                    ],
                    options={
                        "ordering": ["order", "-created_at", "id"],
                    },
                ),
                # FeedMedia is already gone in the DB; we only drop it
                # from the *state* so Django stops thinking it exists.
                migrations.DeleteModel(
                    name="FeedMedia",
                ),
            ],
        ),
    ]