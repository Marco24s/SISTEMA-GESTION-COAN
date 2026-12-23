from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0030_foreigntenderprocess_module")]

    operations = [
        migrations.AddField(
            model_name="foreigntenderprocess",
            name="receipt_percentage",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=5,
                null=True,
                verbose_name="Porcentaje de recepción",
            ),
        ),
    ]
