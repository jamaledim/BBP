from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):
    dependencies = [
        ("controlpanel", "0007_alter_globalsetting_value"),
    ]

    operations = [
        migrations.CreateModel(
            name="WatchFreshConfig",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("program_id", models.CharField(max_length=100)),
                ("job_type", models.CharField(choices=[("live", "Watch Fresh Live"), ("http", "Watch Fresh HTTP")], max_length=10)),
                ("mode", models.CharField(choices=[("auto", "Automatic"), ("manual", "Manual")], default="auto", max_length=10)),
                ("status", models.CharField(choices=[("active", "Active"), ("paused", "Paused"), ("disabled", "Disabled")], default="active", max_length=10)),
                ("interval_minutes", models.IntegerField(default=60)),
                ("max_per_run", models.IntegerField(default=500)),
                ("last_run_at", models.DateTimeField(blank=True, null=True)),
                ("last_cursor", models.CharField(blank=True, max_length=100, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "unique_together": {("program_id", "job_type", "mode")},
            },
        ),
        migrations.CreateModel(
            name="WatchFreshTarget",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("value", models.CharField(max_length=255)),
                ("interval_minutes", models.IntegerField(blank=True, null=True)),
                ("last_checked_at", models.DateTimeField(blank=True, null=True)),
                ("last_status", models.CharField(blank=True, max_length=20, null=True)),
                ("status", models.CharField(choices=[("active", "Active"), ("paused", "Paused"), ("expired", "Expired")], default="active", max_length=10)),
                ("discovered_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("config", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="targets", to="controlpanel.watchfreshconfig")),
            ],
        ),
        migrations.CreateModel(
            name="WatchFreshLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("mode", models.CharField(max_length=10)),
                ("ran_at", models.DateTimeField(auto_now_add=True)),
                ("items_targeted", models.IntegerField(default=0)),
                ("items_found", models.IntegerField(default=0)),
                ("duration_sec", models.IntegerField(default=0)),
                ("status", models.CharField(default="success", max_length=10)),
                ("config", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="logs", to="controlpanel.watchfreshconfig")),
            ],
        ),
    ]
