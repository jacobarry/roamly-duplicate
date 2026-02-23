# places/migrations/0002_reshape_place_model.py
from django.db import migrations, models
import django.utils.timezone

class Migration(migrations.Migration):
    dependencies = [
        ("places", "0001_initial"),
    ]

    operations = [
        # (1) Options / indexes first
        migrations.AlterModelOptions(
            name="place",
            options={"ordering": ["name"]},
        ),
        migrations.RemoveIndex(
            model_name="place",
            name="places_plac_osm_id_355c3b_idx",
        ),

        # (2) Remove legacy fields
        migrations.RemoveField(model_name="place", name="admin1"),
        migrations.RemoveField(model_name="place", name="formatted_address"),
        migrations.RemoveField(model_name="place", name="lng"),
        migrations.RemoveField(model_name="place", name="locality"),
        migrations.RemoveField(model_name="place", name="osm_id"),
        migrations.RemoveField(model_name="place", name="osm_key"),
        migrations.RemoveField(model_name="place", name="osm_value"),
        migrations.RemoveField(model_name="place", name="props"),
        migrations.RemoveField(model_name="place", name="updated_at"),

        # (3) Add new fields (source/external_id BEFORE unique_together)
        migrations.AddField(
            model_name="place",
            name="source",
            field=models.CharField(
                choices=[("nominatim", "Nominatim"), ("photon", "Photon")],
                default="nominatim",
                max_length=20,
                db_index=True,
            ),
        ),
        migrations.AddField(
            model_name="place",
            name="external_id",
            field=models.CharField(max_length=64, db_index=True),
        ),
        migrations.AddField(
            model_name="place",
            name="display_name",
            field=models.TextField(default=""),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="place",
            name="lon",
            field=models.FloatField(default=0.0),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="place",
            name="city",
            field=models.CharField(max_length=120, blank=True, default=""),
        ),
        migrations.AddField(
            model_name="place",
            name="state",
            field=models.CharField(max_length=120, blank=True, default=""),
        ),
        migrations.AddField(
            model_name="place",
            name="country",
            field=models.CharField(max_length=120, blank=True, default=""),
        ),
        migrations.AddField(
            model_name="place",
            name="category",
            field=models.CharField(max_length=120, blank=True, default=""),
        ),
        migrations.AddField(
            model_name="place",
            name="subtype",
            field=models.CharField(max_length=120, blank=True, default=""),
        ),

        # (4) Alter existing fields
        migrations.AlterField(
            model_name="place",
            name="country_code",
            field=models.CharField(max_length=8, blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="place",
            name="lat",
            field=models.FloatField(),
        ),
        migrations.AlterField(
            model_name="place",
            name="osm_type",
            field=models.CharField(max_length=10, blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="place",
            name="slug",
            field=models.SlugField(max_length=280, blank=True),
        ),
        migrations.AlterField(
            model_name="place",
            name="created_at",
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),

        # (5) Set unique_together that references source/external_id
        migrations.AlterUniqueTogether(
            name="place",
            unique_together={("source", "external_id")},
        ),

        # (6) New indexes
        migrations.AddIndex(
            model_name="place",
            index=models.Index(fields=["source", "external_id"], name="places_plac_source_1fd6cc_idx"),
        ),
        migrations.AddIndex(
            model_name="place",
            index=models.Index(fields=["country", "state", "city"], name="places_plac_country_f05a9a_idx"),
        ),
        migrations.AddIndex(
            model_name="place",
            index=models.Index(fields=["name"], name="places_plac_name_39c762_idx"),
        ),
    ]