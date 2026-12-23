from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("licitaciones", "0029_alter_tenderprocess_status_en_vista")]

    operations = [
        migrations.AddField(
            model_name="foreigntenderprocess",
            name="module",
            field=models.CharField(
                choices=[("EXTERIOR", "Licitaciones en el Exterior"), ("FMS", "CASOS FMS")],
                db_index=True,
                default="EXTERIOR",
                max_length=10,
            ),
        ),
    ]
