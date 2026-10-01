"""Avvio e arresto esclusivamente tramite proxy Docker ristretto."""

import json
import time
from collections.abc import Callable
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener

from pydantic import BaseModel, ConfigDict, Field

from chevede.adapters.runtime import AnalysisFailure
from chevede.adapters.vllm import NoRedirects
from chevede.core.model_registry import VllmParameters
from chevede.core.models import ModelRecord


class VllmBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    container_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    model_id: int = Field(gt=0)
    api_base_url: str


def command_for_model(record: ModelRecord) -> list[str]:
    if record.runtime != "vllm":
        raise ValueError("Serve un modello del runtime vLLM")
    parameters = VllmParameters.model_validate(record.runtime_parameters)
    command = [record.local_path, "--served-model-name", record.local_path]
    for option, value in (
        ("--max-model-len", parameters.max_model_len),
        ("--max-num-seqs", parameters.max_num_seqs),
        ("--gpu-memory-utilization", parameters.gpu_memory_utilization),
    ):
        if value is not None:
            command.extend([option, str(value)])
    if record.quantization:
        command.extend(["--quantization", record.quantization])
    return command


def checked_url(url: str) -> str:
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Endpoint del controllore non valido")
    return url.rstrip("/")


def request_json(method: str, url: str, timeout: float) -> dict[str, Any]:
    opener = build_opener(ProxyHandler({}), NoRedirects())
    try:
        with opener.open(
            Request(url, method=method, data=b"" if method == "POST" else None), timeout=timeout
        ) as response:
            result = json.load(response)
        if not isinstance(result, dict):
            raise AnalysisFailure("invalid_control_response")
        return result
    except HTTPError as error:
        error.close()
        raise AnalysisFailure(
            "vllm_control_http_error", retryable=error.code in {408, 429, 500, 502, 503, 504}
        ) from error
    except (URLError, TimeoutError, ConnectionError, OSError) as error:
        raise AnalysisFailure("vllm_control_unavailable", retryable=True) from error


class VllmProcess:
    def __init__(
        self,
        binding: VllmBinding,
        record: ModelRecord,
        gpu_index: int,
        *,
        proxy_url: str,
        timeout: float,
        startup_timeout: float,
        poll_seconds: float,
        transport: Callable[[str, str, float], dict[str, Any]] = request_json,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if binding.model_id != record.pk or min(timeout, startup_timeout, poll_seconds) <= 0:
            raise ValueError("Associazione vLLM o timeout non validi")
        self.binding, self.record, self.gpu_index = binding, record, gpu_index
        self.proxy_url = checked_url(proxy_url)
        self.api_url = checked_url(binding.api_base_url)
        self.timeout, self.startup_timeout, self.poll_seconds = (
            timeout,
            startup_timeout,
            poll_seconds,
        )
        self.transport, self.clock, self.sleep = transport, clock, sleep

    def _call(self, action: str, timeout: float | None = None) -> dict[str, Any]:
        method = "GET" if action == "json" else "POST"
        return self.transport(
            method,
            f"{self.proxy_url}/containers/{self.binding.container_id}/{action}",
            self.timeout if timeout is None else min(self.timeout, timeout),
        )

    def inspect(self, *, timeout: float | None = None) -> dict[str, Any]:
        state = self._call("json", timeout)
        expected = {
            "chevede.model_id": str(self.record.pk),
            "chevede.model_checksum": self.record.checksum,
            "chevede.gpu_index": str(self.gpu_index),
        }
        if (
            state.get("id") != self.binding.container_id
            or state.get("labels") != expected
            or state.get("command") != command_for_model(self.record)
            or state.get("gpu_device_ids") != [str(self.gpu_index)]
            or type(state.get("running")) is not bool
        ):
            raise AnalysisFailure("vllm_container_configuration_mismatch")
        return state

    def stop(self) -> None:
        if self.inspect()["running"]:
            self._call("stop")
        if self.inspect()["running"]:
            raise AnalysisFailure("vllm_container_still_running", retryable=True)

    def start(self) -> None:
        state = self.inspect()
        if not state["running"]:
            self._call("start")
        deadline = self.clock() + self.startup_timeout
        while self.clock() < deadline:
            state = self.inspect(timeout=deadline - self.clock())
            if not state["running"]:
                raise AnalysisFailure("vllm_container_exited")
            remaining = deadline - self.clock()
            if remaining <= 0:
                break
            try:
                models = self.transport(
                    "GET",
                    f"{self.api_url}/models",
                    min(self.timeout, remaining),
                )
                if any(item.get("id") == self.record.local_path for item in models.get("data", [])):
                    return
            except AnalysisFailure as error:
                if not error.retryable:
                    raise
            self.sleep(min(self.poll_seconds, max(0, deadline - self.clock())))
        raise AnalysisFailure("vllm_startup_timeout", retryable=True)
