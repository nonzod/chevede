"""Cattura una configurazione completa prima di avviare una run."""

from collections.abc import Mapping

from chevede.core.configuration import (
    ConfigurationPayload,
    ModelSnapshot,
    PromptSnapshot,
    configuration_digest,
)
from chevede.core.models import ConfigurationSnapshot, HardwareProfile, SystemSetting


def build_configuration_payload(
    profile: HardwareProfile,
    *,
    model_snapshots: Mapping[str, ModelSnapshot],
    prompt_snapshots: Mapping[str, PromptSnapshot],
) -> ConfigurationPayload:
    if profile.pk is None:
        raise ValueError("Il profilo hardware deve essere salvato")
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
            "models": {
                key: value.model_dump(mode="json") for key, value in model_snapshots.items()
            },
            "prompts": {
                key: value.model_dump(mode="json") for key, value in prompt_snapshots.items()
            },
        }
    )


def get_configuration_snapshot(payload: ConfigurationPayload) -> ConfigurationSnapshot:
    digest = configuration_digest(payload)
    snapshot, _ = ConfigurationSnapshot.objects.get_or_create(
        digest=digest, defaults={"payload": payload.model_dump(mode="json")}
    )
    if snapshot.payload != payload.model_dump(mode="json"):
        raise ValueError("Hash di configurazione già associato a dati diversi")
    return snapshot
