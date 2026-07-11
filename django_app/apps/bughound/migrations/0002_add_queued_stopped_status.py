from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("bughound", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="bughoundlog",
            name="celery_task_id",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AlterField(
            model_name="bughoundlog",
            name="status",
            field=models.CharField(
                choices=[
                    ("running", "Running"),
                    ("success", "Success"),
                    ("failed", "Failed"),
                    ("stopped", "Stopped"),
                    ("queued", "Queued"),
                ],
                default="running",
                max_length=20,
            ),
        ),
    ]
