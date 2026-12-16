from django.db import migrations


def create_beat_schedule(apps, schema_editor):
    IntervalSchedule = apps.get_model("django_celery_beat", "IntervalSchedule")
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")

    schedule, _ = IntervalSchedule.objects.get_or_create(
        every=15,
        period="minutes",
    )

    PeriodicTask.objects.get_or_create(
        name="Rescue Stuck Jobs",
        defaults={
            "interval": schedule,
            "task": "django_app.apps.controlpanel.tasks.notification.rescue_stuck_jobs",
            "queue": "celery",
        },
    )


def remove_beat_schedule(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(
        task="django_app.apps.controlpanel.tasks.notification.rescue_stuck_jobs"
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("controlpanel", "0011_watchfreshconfig_alter_unique_together_and_more"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(create_beat_schedule, remove_beat_schedule),
    ]
