"""Validazione dei profili prima dell'importazione nel database."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class GpuInput(BaseModel):
    device_index: int = Field(ge=0)
    vram_mib: int = Field(gt=0)


class HardwareProfileInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    strategy: Literal["phased", "coresident"] = "phased"
    active: bool = False
    gpus: list[GpuInput] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique_gpu_indices(self) -> "HardwareProfileInput":
        indices = [gpu.device_index for gpu in self.gpus]
        if len(indices) != len(set(indices)):
            raise ValueError("Gli indici GPU nel profilo devono essere univoci")
        return self


def load_hardware_profile(path: Path) -> HardwareProfileInput:
    return HardwareProfileInput.model_validate_json(path.read_text(encoding="utf-8"))
