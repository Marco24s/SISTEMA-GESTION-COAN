from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0032_foreigntenderupdate_document_type_loa_lor")]

    operations = [
        migrations.AddField(
            model_name="foreigntenderprocess",
            name="loa_signed_date",
            field=models.DateField(blank=True, null=True, verbose_name="LOA firmada"),
        ),
    ]
