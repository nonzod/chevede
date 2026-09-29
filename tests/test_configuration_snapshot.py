import pytest
from django.core.exceptions import ValidationError

from chevede.core.configuration import ModelSnapshot, PromptSnapshot
from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import HardwareGpu, HardwareProfile, PromptVersion, SystemSetting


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
    models = {
        "visual": ModelSnapshot(
            record_id=1,
            revision="revision-one",
            checksum="a" * 64,
            runtime="vllm",
            params={"temperature": 0.2},
        )
    }
    prompts = {
        "visual": PromptSnapshot(
            record_id=prompt.pk, version=prompt.version, checksum=prompt.checksum
        )
    }

    def capture() -> str:
        payload = build_configuration_payload(
            profile, model_snapshots=models, prompt_snapshots=prompts
        )
        return get_configuration_snapshot(payload).digest

    original = capture()
    assert original == capture()
    operational_setting.value = 6
    operational_setting.save()
    assert original == capture()

    result_setting.value = 0.6
    result_setting.save()
    assert original != capture()

    with_new_threshold = capture()
    models["visual"] = models["visual"].model_copy(update={"params": {"temperature": 0.3}})
    assert with_new_threshold != capture()

    with_new_model_params = capture()
    new_prompt = PromptVersion.objects.create(
        name="example-visual", version=2, template="Describe only visible details."
    )
    prompts["visual"] = PromptSnapshot(
        record_id=new_prompt.pk, version=new_prompt.version, checksum=new_prompt.checksum
    )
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
