from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0034_foreigntenderrequirement_receipt_and_accrued")]

    operations = [
        migrations.AddField(
            model_name="foreigntenderprocess",
            name="reported_uncommitted_amount",
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=18,
                null=True,
                verbose_name="Saldo sin comprometer informado por el destino",
            ),
        ),
    ]
