import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from pydantic import ValidationError as PydanticValidationError

from chevede.core.models import SystemSetting
from chevede.core.setting_catalog import CATALOG, seed_system_settings
from chevede.core.setting_schema import validate_setting_value


def test_setting_value_is_strict_and_respects_bounds() -> None:
    assert validate_setting_value("integer", 3, {"minimum": 1, "maximum": 5}) == 3
    with pytest.raises(PydanticValidationError):
        validate_setting_value("integer", "3", {"minimum": 1})
    with pytest.raises(ValueError, match="inferiore"):
        validate_setting_value("integer", 0, {"minimum": 1})
    with pytest.raises(PydanticValidationError):
        validate_setting_value("integer", 3, {"unknown": True})


@pytest.mark.django_db
def test_setting_records_each_change_and_preserves_definition() -> None:
    user = get_user_model().objects.create_user(username="operator", password="local-test-only")
    setting = SystemSetting(
        key="example-limit",
        value_type=SystemSetting.ValueType.INTEGER,
        default_value=2,
        value=2,
        validation={"minimum": 1, "maximum": 8},
        effect=SystemSetting.Effect.NEXT_BATCH,
        affects_results=True,
        updated_by=user,
    )
    setting.save()
    assert list(setting.revisions.values_list("version", "value")) == [(1, 2)]

    setting.value = 3
    setting.save()
    assert setting.version == 2
    assert list(setting.revisions.order_by("version").values_list("version", "value")) == [
        (1, 2),
        (2, 3),
    ]
    setting.save()
    assert setting.revisions.count() == 2

    setting.effect = SystemSetting.Effect.IMMEDIATE
    with pytest.raises(DjangoValidationError, match="immutabile"):
        setting.save()
    setting.refresh_from_db()
    assert setting.effect == SystemSetting.Effect.NEXT_BATCH


@pytest.mark.django_db
def test_setting_catalog_is_idempotent_and_preserves_operator_values() -> None:
    assert seed_system_settings() == len(CATALOG)
    batch_size = SystemSetting.objects.get(key="batch_video_hours")
    assert batch_size.value == 8.0
    batch_size.value = 4.0
    batch_size.save()
    assert seed_system_settings() == 0
    batch_size.refresh_from_db()
    assert batch_size.value == 4.0
    assert batch_size.revisions.count() == 2

    vad = SystemSetting.objects.get(key="asr_vad_enabled")
    vad.value = False
    with pytest.raises(DjangoValidationError):
        vad.save()
