from typing import ClassVar

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies: ClassVar[list[tuple[str, str]]] = [("core", "0015_conversations")]
    operations: ClassVar[list[object]] = [
        migrations.AlterField(
            model_name="systemsetting",
            name="default_value",
            field=models.JSONField(blank=True, verbose_name="valore predefinito"),
        ),
        migrations.AlterField(
            model_name="systemsetting",
            name="value",
            field=models.JSONField(blank=True, verbose_name="valore attuale"),
        ),
        migrations.AddField(
            model_name="analysisbatch",
            name="pause_requested",
            field=models.BooleanField(default=False, verbose_name="sospensione richiesta"),
        ),
        migrations.AddField(
            model_name="analysisbatch",
            name="stop_requested",
            field=models.BooleanField(default=False, verbose_name="stop richiesto"),
        ),
        migrations.AddField(
            model_name="analysisbatch",
            name="next_retry_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="prossimo tentativo"),
        ),
        migrations.AddField(
            model_name="pipelinestep",
            name="retryable",
            field=models.BooleanField(default=False, verbose_name="errore transitorio"),
        ),
        migrations.AddField(
            model_name="pipelinestep",
            name="next_retry_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="prossimo tentativo"),
        ),
        migrations.AlterField(
            model_name="analysisbatch",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "In attesa"),
                    ("running", "In corso"),
                    ("complete", "Completato"),
                    ("with_errors", "Completato con errori"),
                    ("failed", "Errore"),
                    ("paused", "Sospeso"),
                    ("stopped", "Fermato"),
                ],
                default="pending",
                max_length=16,
                verbose_name="stato",
            ),
        ),
    ]
