from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0035_foreigntenderprocess_reported_uncommitted_amount")]

    operations = [
        migrations.AddField(
            model_name="foreigntenderrequirement",
            name="is_active",
            field=models.BooleanField(default=True, verbose_name="Activo"),
        ),
    ]
