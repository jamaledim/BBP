from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bxss", "0002_nullable_targeturl_browsertime"),
    ]

    operations = [
        migrations.AlterField(
            model_name="report",
            name="targetUrl",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="report",
            name="referer",
            field=models.TextField(blank=True, null=True),
        ),
    ]
