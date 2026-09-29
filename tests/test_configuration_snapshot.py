import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import (
    HardwareGpu,
    HardwareProfile,
    ModelProfileValidation,
    ModelRecord,
    PromptVersion,
    SnapshotModel,
    SystemSetting,
)


@pytest.mark.django_db
def test_snapshot_changes_only_with_result_configuration() -> None:
    profile = HardwareProfile.objects.create(name="test")
    HardwareGpu.objects.create(profile=profile, device_index=0, vram_mib=4096)
    result_setting = SystemSetting(
        key="example-threshold",
        value_type=SystemSetting.ValueType.FLOAT,
        default_value=0.5,
        value=0.5,
        validation={"minimum": 0.0, "maximum": 1.0},
        effect=SystemSetting.Effect.NEXT_BATCH,
        affects_results=True,
    )
    result_setting.save()
    operational_setting = SystemSetting(
        key="example-display-count",
        value_type=SystemSetting.ValueType.INTEGER,
        default_value=5,
        value=5,
        validation={"minimum": 1},
        effect=SystemSetting.Effect.IMMEDIATE,
        affects_results=False,
    )
    operational_setting.save()
    prompt = PromptVersion.objects.create(name="example-visual", version=1, template="Describe.")
    reviewer = get_user_model().objects.create_user(username="reviewer")
    now = timezone.now()

    def activated_model(revision: str, parameters: dict[str, int]) -> ModelRecord:
        record = ModelRecord.objects.create(
            name="visual test",
            type=ModelRecord.Type.VLM,
            runtime=ModelRecord.Runtime.VLLM,
            local_path=f"/models/{revision}",
            revision=revision,
            checksum="a" * 64,
            license_name="test license",
            runtime_parameters=parameters,
        )
        ModelProfileValidation.objects.create(
            model=record,
            profile=profile,
            measured_vram_mib=100,
            benchmark_passed=True,
            benchmarked_at=now,
            license_reviewed_by=reviewer,
            license_reviewed_at=now,
            enabled=True,
            activated_by=reviewer,
            activated_at=now,
        )
        return record

    models = {"visual": activated_model("revision-one", {"max_model_len": 1024})}
    prompts = {"visual": prompt}

    def capture() -> str:
        payload = build_configuration_payload(
            profile, model_records=models, prompt_versions=prompts
        )
        return get_configuration_snapshot(payload).digest

    original = capture()
    assert original == capture()
    assert (
        SnapshotModel.objects.get(snapshot__digest=original, role="visual").model
        == models["visual"]
    )
    with pytest.raises(ProtectedError):
        ModelRecord.objects.filter(pk=models["visual"].pk).delete()
    operational_setting.value = 6
    operational_setting.save()
    assert original == capture()

    result_setting.value = 0.6
    result_setting.save()
    assert original != capture()

    with_new_threshold = capture()
    models["visual"] = activated_model("revision-two", {"max_model_len": 2048})
    assert with_new_threshold != capture()

    with_new_model_params = capture()
    new_prompt = PromptVersion.objects.create(
        name="example-visual", version=2, template="Describe only visible details."
    )
    prompts["visual"] = new_prompt
    assert with_new_model_params != capture()


@pytest.mark.django_db
def test_prompt_version_cannot_be_replaced() -> None:
    prompt = PromptVersion.objects.create(name="example", version=1, template="One")
    original_checksum = prompt.checksum
    prompt.template = "Two"
    with pytest.raises(ValidationError, match="immutabile"):
        prompt.save()
    prompt.refresh_from_db()
    assert prompt.checksum == original_checksum


@pytest.mark.django_db
def test_snapshot_rejects_model_without_profile_validation() -> None:
    profile = HardwareProfile.objects.create(name="test")
    model = ModelRecord.objects.create(
        name="example",
        type=ModelRecord.Type.ASR,
        runtime=ModelRecord.Runtime.FASTER_WHISPER,
        local_path="/models/not-yet-approved",
        revision="one",
        checksum="b" * 64,
        license_name="test license",
    )
    with pytest.raises(ValidationError, match="non è abilitato"):
        build_configuration_payload(profile, model_records={"asr": model}, prompt_versions={})
