"""Snapshot canonico dei parametri che determinano i risultati."""

import hashlib
import json
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class SettingSnapshot(BaseModel):
    version: int = Field(gt=0)
    value: Any


class GpuSnapshot(BaseModel):
    device_index: int = Field(ge=0)
    vram_mib: int = Field(gt=0)


class HardwareSnapshot(BaseModel):
    profile_id: int = Field(gt=0)
    strategy: Literal["phased", "coresident"]
    gpus: list[GpuSnapshot]

    @model_validator(mode="after")
    def unique_gpu_indices(self) -> "HardwareSnapshot":
        indices = [gpu.device_index for gpu in self.gpus]
        if len(indices) != len(set(indices)):
            raise ValueError("Indici GPU duplicati nello snapshot")
        return self


class ModelSnapshot(BaseModel):
    record_id: int = Field(gt=0)
    revision: str = Field(min_length=1)
    checksum: Sha256
    runtime: str = Field(min_length=1)
    quantization: str | None = None
    params: dict[str, Any]


class PromptSnapshot(BaseModel):
    record_id: int = Field(gt=0)
    version: int = Field(gt=0)
    checksum: Sha256


class ConfigurationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    settings: dict[str, SettingSnapshot]
    hardware: HardwareSnapshot
    models: dict[str, ModelSnapshot]
    prompts: dict[str, PromptSnapshot]


def canonical_configuration(payload: ConfigurationPayload) -> str:
    return json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))


def configuration_digest(payload: ConfigurationPayload) -> str:
    return hashlib.sha256(canonical_configuration(payload).encode("utf-8")).hexdigest()
