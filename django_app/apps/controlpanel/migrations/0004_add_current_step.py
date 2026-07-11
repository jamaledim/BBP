from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('controlpanel', '0003_remove_scanjob_updated_at_scanjob_finished_at_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='scanjob',
            name='current_step',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
