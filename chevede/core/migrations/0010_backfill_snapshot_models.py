"""Protegge anche i modelli citati da snapshot creati prima della tabella FK."""

from typing import ClassVar

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def backfill_snapshot_models(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    snapshot_model = apps.get_model("core", "ConfigurationSnapshot")
    model_record = apps.get_model("core", "ModelRecord")
    reference_model = apps.get_model("core", "SnapshotModel")
    database = schema_editor.connection.alias
    for snapshot in snapshot_model.objects.using(database).iterator():
        for role, selected in snapshot.payload.get("models", {}).items():
            model_id = selected["record_id"]
            if not model_record.objects.using(database).filter(pk=model_id).exists():
                raise ValueError(
                    f"Snapshot {snapshot.pk}: modello {model_id} assente per il ruolo {role}"
                )
            reference_model.objects.using(database).get_or_create(
                snapshot_id=snapshot.pk, role=role, defaults={"model_id": model_id}
            )


class Migration(migrations.Migration):
    dependencies: ClassVar[list[object]] = [("core", "0009_snapshotmodel")]
    operations: ClassVar[list[object]] = [
        migrations.RunPython(backfill_snapshot_models, migrations.RunPython.noop)
    ]
