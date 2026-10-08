from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0020_modelrecord_shared_local_path")]  # noqa: RUF012

    operations = [  # noqa: RUF012
        migrations.AddField(
            model_name="analysisrun",
            name="trial",
            field=models.BooleanField(
                default=False, editable=False, verbose_name="prova non validata"
            ),
        ),
    ]
