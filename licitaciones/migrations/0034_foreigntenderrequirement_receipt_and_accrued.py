from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0033_foreigntenderprocess_loa_signed_date")]

    operations = [
        migrations.AddField(
            model_name="foreigntenderrequirement",
            name="receipt_percentage",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=5,
                null=True,
                verbose_name="Porcentaje de recepción",
            ),
        ),
        migrations.AddField(
            model_name="foreigntenderrequirement",
            name="accrued_amount",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=18,
                null=True,
                verbose_name="Monto devengado",
            ),
        ),
    ]
