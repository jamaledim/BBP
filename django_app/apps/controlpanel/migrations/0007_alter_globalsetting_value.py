from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("controlpanel", "0006_log_output"),
    ]

    operations = [
        migrations.AlterField(
            model_name="globalsetting",
            name="value",
            field=models.TextField(),
        ),
    ]
