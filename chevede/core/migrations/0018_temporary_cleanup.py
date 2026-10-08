from typing import ClassVar

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies: ClassVar[list[tuple[str, str]]] = [("core", "0017_controller_errors")]
    operations: ClassVar[list[object]] = [
        migrations.AddField(
            model_name="analysisbatch",
            name="cleanup_enabled",
            field=models.BooleanField(
                blank=True, null=True, verbose_name="pulizia temporanei del lotto"
            ),
        ),
        migrations.AlterField(
            model_name="pipelinestep",
            name="name",
            field=models.CharField(
                choices=[
                    ("inventory", "Inventario"),
                    ("preprocessing", "Preprocessing"),
                    ("audio", "Audio"),
                    ("transcript_embedding", "Embedding trascrizioni"),
                    ("visual", "Visiva"),
                    ("visual_embedding", "Embedding descrizioni"),
                    ("indexed", "Indicizzato"),
                    ("cleanup", "Pulizia temporanei"),
                ],
                max_length=32,
                verbose_name="passo",
            ),
        ),
    ]
