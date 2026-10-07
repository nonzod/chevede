from typing import ClassVar

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies: ClassVar[list[tuple[str, str]]] = [("core", "0016_batch_controls")]
    operations: ClassVar[list[object]] = [
        migrations.AddField(
            model_name="analysisbatch",
            name="controller_failures",
            field=models.PositiveIntegerField(default=0, verbose_name="errori del controllore"),
        ),
        migrations.AddField(
            model_name="analysisbatch",
            name="controller_error_code",
            field=models.CharField(
                blank=True, max_length=80, verbose_name="codice errore controllore"
            ),
        ),
        migrations.AddField(
            model_name="analysisbatch",
            name="controller_error_message",
            field=models.TextField(blank=True, verbose_name="errore controllore"),
        ),
        migrations.AddField(
            model_name="analysisbatch",
            name="controller_retryable",
            field=models.BooleanField(default=False, verbose_name="errore controllore transitorio"),
        ),
    ]
