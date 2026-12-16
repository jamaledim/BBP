from django.db import migrations


def create_beat_schedule(apps, schema_editor):
    IntervalSchedule = apps.get_model("django_celery_beat", "IntervalSchedule")
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")

    schedule, _ = IntervalSchedule.objects.get_or_create(
        every=24,
        period="hours",
    )

    PeriodicTask.objects.get_or_create(
        name="Cleanup: Purge old data",
        defaults={
            "interval": schedule,
            "task": "django_app.apps.controlpanel.tasks.cleanup.cleanup_all",
            "queue": "celery",
        },
    )


def remove_beat_schedule(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(
        task="django_app.apps.controlpanel.tasks.cleanup.cleanup_all"
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("controlpanel", "0012_create_stuck_job_monitor_beat"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(create_beat_schedule, remove_beat_schedule),
    ]
