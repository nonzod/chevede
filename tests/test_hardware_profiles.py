import pytest
from pydantic import ValidationError

from chevede.core.profile_schema import HardwareProfileInput


@pytest.mark.parametrize("gpu_count", [0, 1, 3])
def test_profile_accepts_any_configured_gpu_count(gpu_count: int) -> None:
    data = HardwareProfileInput.model_validate(
        {
            "name": "profilo di prova",
            "gpus": [
                {"device_index": index, "vram_mib": 8192 + index} for index in range(gpu_count)
            ],
        }
    )
    assert len(data.gpus) == gpu_count


def test_profile_rejects_duplicate_gpu_indices() -> None:
    with pytest.raises(ValidationError, match="univoci"):
        HardwareProfileInput.model_validate(
            {
                "name": "profilo di prova",
                "gpus": [
                    {"device_index": 0, "vram_mib": 8192},
                    {"device_index": 0, "vram_mib": 16384},
                ],
            }
        )
