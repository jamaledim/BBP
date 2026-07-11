from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('controlpanel', '0005_globalsetting'),
    ]

    operations = [
        migrations.AddField(
            model_name='scanjob',
            name='log_output',
            field=models.TextField(blank=True, default=''),
        ),
    ]
