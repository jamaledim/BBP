from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("controlpanel", "0014_scanjob_last_activity"),
    ]

    operations = [
        migrations.DeleteModel(name="ScanResult"),
    ]
