from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0031_foreigntenderprocess_receipt_percentage")]

    operations = [
        migrations.AlterField(
            model_name="foreigntenderupdate",
            name="document_type",
            field=models.CharField(
                choices=[
                    ("GDE", "GDE"),
                    ("GFH", "GFH"),
                    ("LOA", "LOA"),
                    ("LOR", "LOR"),
                    ("NOTA", "Nota"),
                    ("DISPOSICION", "Disposicion"),
                    ("INFORME", "Informe"),
                    ("OTRO", "Otro"),
                ],
                default="GFH",
                max_length=20,
                verbose_name="Tipo de documento",
            ),
        ),
    ]
