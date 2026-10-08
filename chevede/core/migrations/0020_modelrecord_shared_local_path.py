from typing import ClassVar

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies: ClassVar[list[tuple[str, str]]] = [("core", "0019_coresident_validation")]

    operations: ClassVar[list[object]] = [
        migrations.AlterField(
            model_name="modelrecord",
            name="local_path",
            field=models.CharField(
                help_text="Directory nel container sotto /models; effetto: prossima run.",
                max_length=1024,
                verbose_name="percorso locale",
            ),
        ),
    ]
