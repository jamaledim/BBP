from django.db import migrations


def deduplicate_configs(apps, schema_editor):
    WatchFreshConfig = apps.get_model("controlpanel", "WatchFreshConfig")
    WatchFreshTarget = apps.get_model("controlpanel", "WatchFreshTarget")
    WatchFreshLog = apps.get_model("controlpanel", "WatchFreshLog")

    seen = {}
    to_delete = []
    for cfg in WatchFreshConfig.objects.all().order_by("-created_at"):
        key = (cfg.program_id, cfg.job_type)
        if key in seen:
            keep = seen[key]
            WatchFreshTarget.objects.filter(config=cfg).update(config=keep)
            WatchFreshLog.objects.filter(config=cfg).update(config=keep)
            to_delete.append(cfg.id)
        else:
            seen[key] = cfg
    WatchFreshConfig.objects.filter(id__in=to_delete).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("controlpanel", "0009_create_watch_fresh_beat"),
    ]

    operations = [
        migrations.RunPython(deduplicate_configs, migrations.RunPython.noop),
    ]
