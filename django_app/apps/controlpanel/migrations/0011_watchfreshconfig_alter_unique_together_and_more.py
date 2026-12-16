from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("controlpanel", "0010_deduplicate_configs"),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name="watchfreshconfig",
            unique_together={("program_id", "job_type")},
        ),
        migrations.AddField(
            model_name="watchfreshlog",
            name="targeted_assets",
            field=models.JSONField(default=list, blank=True),
        ),
    ]
