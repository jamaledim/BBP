from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('controlpanel', '0004_add_current_step'),
    ]

    operations = [
        migrations.CreateModel(
            name='GlobalSetting',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('key', models.CharField(max_length=100, unique=True)),
                ('value', models.CharField(max_length=500)),
            ],
        ),
    ]
