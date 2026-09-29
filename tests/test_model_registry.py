import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone

from chevede.core.models import HardwareProfile, ModelProfileValidation, ModelRecord


def model_record(**overrides: object) -> ModelRecord:
    values: dict[str, object] = {
        "name": "Modello di prova",
        "type": ModelRecord.Type.ASR,
        "runtime": ModelRecord.Runtime.FASTER_WHISPER,
        "local_path": "/models/example",
        "revision": "revision-one",
        "checksum": "a" * 64,
        "license_name": "Licenza di prova",
        "runtime_parameters": {"beam_size": 4, "vad_filter": True},
        "supported_languages": ["it"],
    }
    values.update(overrides)
    return ModelRecord(**values)


@pytest.mark.django_db
def test_model_record_validates_runtime_path_and_parameters() -> None:
    record = model_record()
    record.save()
    assert record.runtime_parameters == {"beam_size": 4, "vad_filter": True}

    invalid_cases: tuple[dict[str, object], ...] = (
        {"runtime": ModelRecord.Runtime.VLLM},
        {"local_path": "/archives/example"},
        {"runtime_parameters": {"vad_filter": False}},
        {"runtime_parameters": {"unknown": 1}},
        {"checksum": "invalid"},
    )
    for index, changes in enumerate(invalid_cases):
        values: dict[str, object] = {"local_path": f"/models/invalid-{index}"}
        values.update(changes)
        with pytest.raises(ValidationError):
            model_record(**values).save()


@pytest.mark.django_db
def test_registered_model_cannot_be_replaced_in_place() -> None:
    record = model_record()
    record.save()
    record.revision = "revision-two"
    with pytest.raises(ValidationError, match="immutabile"):
        record.save()
    record.refresh_from_db()
    assert record.revision == "revision-one"


@pytest.mark.django_db
def test_profile_activation_requires_license_and_benchmark() -> None:
    model = model_record()
    model.save()
    profile = HardwareProfile.objects.create(name="test")
    validation = ModelProfileValidation(model=model, profile=profile, enabled=True)
    with pytest.raises(ValidationError, match="benchmark"):
        validation.save()

    user = get_user_model().objects.create_user(username="reviewer")
    now = timezone.now()
    validation.measured_vram_mib = 0
    validation.benchmark_passed = True
    validation.benchmarked_at = now
    validation.license_reviewed_by = user
    validation.license_reviewed_at = now
    validation.activated_by = user
    validation.activated_at = now
    validation.save()
    assert validation.enabled
