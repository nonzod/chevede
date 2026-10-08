"""Cattura una configurazione completa prima di avviare una run."""

from collections.abc import Mapping

from django.core.exceptions import ValidationError
from django.db import transaction

from chevede.core.configuration import (
    ConfigurationPayload,
    ModelSnapshot,
    PromptSnapshot,
    configuration_digest,
)
from chevede.core.models import (
    ConfigurationSnapshot,
    HardwareProfile,
    ModelProfileValidation,
    ModelRecord,
    PromptVersion,
    SnapshotModel,
    SystemSetting,
)


def build_configuration_payload(
    profile: HardwareProfile,
    *,
    model_records: Mapping[str, ModelRecord],
    prompt_versions: Mapping[str, PromptVersion],
    require_enabled: bool = True,
) -> ConfigurationPayload:
    if profile.pk is None:
        raise ValueError("Il profilo hardware deve essere salvato")
    models = {}
    for key, selected in model_records.items():
        if selected.pk is None:
            raise ValidationError(f"Il modello {key} non è registrato")
        record = ModelRecord.objects.get(pk=selected.pk)
        validation = ModelProfileValidation.objects.filter(model=record, profile=profile)
        if not validation.exists():
            if require_enabled:
                raise ValidationError(f"Il modello {key} non è abilitato sul profilo")
            raise ValidationError(f"Il modello {key} non ha una verifica sul profilo")
        if require_enabled and not validation.filter(enabled=True).exists():
            raise ValidationError(f"Il modello {key} non è abilitato sul profilo")
        if not require_enabled and not validation.filter(measured_vram_mib__isnull=False).exists():
            raise ValidationError(f"Il modello {key} non ha una misura VRAM sul profilo")
        models[key] = ModelSnapshot(
            record_id=record.pk,
            revision=record.revision,
            checksum=record.checksum,
            runtime=record.runtime,
            quantization=record.quantization or None,
            params=record.runtime_parameters,
        ).model_dump(mode="json")
    prompts = {}
    for key, selected in prompt_versions.items():
        if selected.pk is None:
            raise ValidationError(f"Il prompt {key} non è registrato")
        prompt = PromptVersion.objects.get(pk=selected.pk)
        prompts[key] = PromptSnapshot(
            record_id=prompt.pk, version=prompt.version, checksum=prompt.checksum
        ).model_dump(mode="json")
    settings = {
        setting.key: {"version": setting.version, "value": setting.value}
        for setting in SystemSetting.objects.filter(affects_results=True)
    }
    gpus = [
        {"device_index": gpu.device_index, "vram_mib": gpu.vram_mib}
        for gpu in profile.gpus.order_by("device_index")
    ]
    return ConfigurationPayload.model_validate(
        {
            "settings": settings,
            "hardware": {
                "profile_id": profile.pk,
                "strategy": profile.strategy,
                "gpus": gpus,
            },
            "models": models,
            "prompts": prompts,
        }
    )


@transaction.atomic
def get_configuration_snapshot(payload: ConfigurationPayload) -> ConfigurationSnapshot:
    digest = configuration_digest(payload)
    snapshot, _ = ConfigurationSnapshot.objects.get_or_create(
        digest=digest, defaults={"payload": payload.model_dump(mode="json")}
    )
    if snapshot.payload != payload.model_dump(mode="json"):
        raise ValueError("Hash di configurazione già associato a dati diversi")
    for role, selected in payload.models.items():
        reference, _ = SnapshotModel.objects.get_or_create(
            snapshot=snapshot,
            role=role,
            defaults={"model_id": selected.record_id},
        )
        if reference.model_id != selected.record_id:
            raise ValidationError("Lo snapshot ha un riferimento a un altro modello")
    return snapshot
