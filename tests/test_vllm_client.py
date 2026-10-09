import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock
from urllib.error import HTTPError, URLError

import pytest
from pydantic import BaseModel, ConfigDict

from chevede.adapters.vllm import GenerationSettings, VllmClient, VllmFailure, post_json
from chevede.core.analysis_storage import VisualDescription
from chevede.core.configuration import ModelSnapshot
from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import (
    AnalysisRun,
    HardwareProfile,
    ModelRecord,
    PromptVersion,
    SystemSetting,
)
from chevede.core.setting_catalog import seed_system_settings
from chevede.core.vllm_client import client_for_run


class Description(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visible_content: str
    people: int


class VisualList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visible_elements: list[str]


def response(content: str, *, finish: str = "stop") -> bytes:
    return json.dumps(
        {"choices": [{"message": {"content": content}, "finish_reason": finish}]}
    ).encode()


def make_client(transport: Any) -> VllmClient:
    return VllmClient(
        base_url="http://vllm:8000/v1",
        model="/models/test-fixture",
        system_prompt="Descrivi solo elementi visibili, senza nomi di persone o luoghi.",
        generation=GenerationSettings(temperature=0.0, max_tokens=100),
        timeout_seconds=lambda: 5.0,
        transport=transport,
    )


def test_text_and_visual_requests_use_schema_and_inline_frames(tmp_path: Path) -> None:
    transport = MagicMock(return_value=response('{"visible_content":"mare","people":0}'))
    client = make_client(transport)
    assert client.complete("Cosa si vede?", Description).visible_content == "mare"
    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"\xff\xd8\xffexample")
    assert client.describe("Descrivi", Description, [frame]).people == 0
    url, payload, timeout = transport.call_args.args
    assert url == "http://vllm:8000/v1/chat/completions"
    assert timeout == 5
    assert payload["model"] == "/models/test-fixture"
    assert payload["response_format"]["json_schema"]["schema"] == Description.model_json_schema()
    assert payload["messages"][1]["content"][1]["image_url"]["url"].startswith(
        "data:image/jpeg;base64,"
    )
    assert str(frame) not in json.dumps(payload)
    assert payload["stream"] is False
    assert payload["temperature"] == 0
    assert payload["max_tokens"] == 100


def test_visual_array_limit_is_sent_and_checked(tmp_path: Path) -> None:
    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"\xff\xd8\xffexample")
    transport = MagicMock(return_value=response('{"visible_elements":["cane","erba","cielo"]}'))
    client = VllmClient(
        base_url="http://vllm:8000/v1",
        model="/models/test-fixture",
        system_prompt="Descrivi solo ciò che è visibile.",
        generation=GenerationSettings(temperature=0.0, max_tokens=100),
        timeout_seconds=lambda: 5.0,
        transport=transport,
        visual_array_max_items=2,
    )
    with pytest.raises(VllmFailure, match="invalid_structured_output"):
        client.describe("Descrivi", VisualList, [frame])
    sent_schema = transport.call_args.args[1]["response_format"]["json_schema"]["schema"]
    assert sent_schema["properties"]["visible_elements"]["maxItems"] == 2
    assert "maxItems" not in VisualList.model_json_schema()["properties"]["visible_elements"]


def test_visual_certainty_uses_a_bounded_category_in_structured_output(tmp_path: Path) -> None:
    frame = tmp_path / "frame.jpg"
    frame.write_bytes(b"\xff\xd8\xffexample")
    content = json.dumps(
        {
            "description": "Un gatto sul pavimento",
            "environment": "interno",
            "visible_elements": ["gatto"],
            "people_count": None,
            "actions": [],
            "readable_text": [],
            "certainty_level": "media",
        }
    )
    transport = MagicMock(return_value=response(content))
    result = make_client(transport).describe("Descrivi", VisualDescription, [frame])
    assert result.certainty_level == "media"
    properties = transport.call_args.args[1]["response_format"]["json_schema"]["schema"][
        "properties"
    ]
    assert properties["certainty_level"]["enum"] == ["bassa", "media", "alta"]
    assert "confidence" not in properties


@pytest.mark.parametrize(
    "raw",
    [
        b"not json",
        b'{"choices":[]}',
        response("not json"),
        response('{"visible_content":"mare","people":"0"}'),
        response('{"visible_content":"mare","people":0,"file":"invented.mp4"}'),
        b'{"choices":[{"message":{"content":null},"finish_reason":"stop"}]}',
    ],
)
def test_invalid_or_truncated_output_fails_without_retry(raw: bytes) -> None:
    transport = MagicMock(return_value=raw)
    with pytest.raises(VllmFailure) as caught:
        make_client(transport).complete("Descrivi", Description)
    assert caught.value.code == "invalid_structured_output"
    assert not caught.value.retryable
    transport.assert_called_once()


@pytest.mark.parametrize(
    "finish,code",
    [("length", "truncated_structured_output"), ("tool_calls", "unexpected_completion")],
)
def test_non_stop_finish_reason_is_classified(finish: str, code: str) -> None:
    transport = MagicMock(
        return_value=response('{"visible_content":"mare","people":0}', finish=finish)
    )
    with pytest.raises(VllmFailure) as caught:
        make_client(transport).complete("Descrivi", Description)
    assert caught.value.code == code
    assert not caught.value.retryable


def test_missing_frame_does_not_send_a_request(tmp_path: Path) -> None:
    transport = MagicMock()
    with pytest.raises(VllmFailure, match="missing_frame"):
        make_client(transport).describe("Descrivi", Description, [tmp_path / "missing.jpg"])
    transport.assert_not_called()


@pytest.mark.parametrize("status,retryable", [(400, False), (401, False), (429, True), (503, True)])
def test_http_errors_are_classified(
    monkeypatch: pytest.MonkeyPatch, status: int, retryable: bool
) -> None:
    opener = MagicMock()
    opener.open.side_effect = HTTPError("http://vllm", status, "error", {}, None)  # type: ignore[arg-type]
    monkeypatch.setattr("chevede.adapters.vllm.build_opener", lambda *handlers: opener)
    with pytest.raises(VllmFailure) as caught:
        post_json("http://vllm/v1/chat/completions", {}, 5)
    assert caught.value.code == f"http_{status}"
    assert caught.value.retryable is retryable
    opener.open.assert_called_once()


def test_transport_timeout_is_retryable(monkeypatch: pytest.MonkeyPatch) -> None:
    opener = MagicMock()
    opener.open.side_effect = URLError(TimeoutError())
    monkeypatch.setattr("chevede.adapters.vllm.build_opener", lambda *handlers: opener)
    with pytest.raises(VllmFailure) as caught:
        post_json("http://vllm/v1/chat/completions", {}, 5)
    assert caught.value.retryable


@pytest.mark.django_db
def test_run_keeps_model_prompt_and_generation_but_reads_current_timeout() -> None:
    seed_system_settings()
    profile = HardwareProfile.objects.create(name="vllm-test")
    record = ModelRecord.objects.create(
        name="fixture",
        type="vlm",
        runtime="vllm",
        local_path="/models/fixture",
        revision="fixture",
        checksum="a" * 64,
        license_name="fixture",
    )
    prompt = PromptVersion.objects.create(
        name="visual",
        version=1,
        template="Descrivi solo elementi visibili, senza nomi di persone o luoghi.",
    )
    payload = build_configuration_payload(
        profile, model_records={}, prompt_versions={"visual": prompt}
    )
    # Fixture di una run preesistente: la successiva disabilitazione del modello
    # non deve deviare la richiesta verso il modello attualmente attivo.
    payload.models["visual"] = ModelSnapshot(
        record_id=record.pk,
        revision=record.revision,
        checksum=record.checksum,
        runtime=record.runtime,
        params={},
    )
    # Una run creata prima del limite sulle liste mantiene il vecchio snapshot.
    payload.settings.pop("vllm_visual_array_max_items")
    run = AnalysisRun.objects.create(name="vllm", configuration=get_configuration_snapshot(payload))
    transport = MagicMock(return_value=response('{"visible_content":"mare","people":0}'))
    client = client_for_run(run, "visual", transport=transport)
    maximum = SystemSetting.objects.get(key="vllm_generation_max_tokens")
    maximum.value = 200
    maximum.save()
    timeout = SystemSetting.objects.get(key="vllm_request_timeout_seconds")
    timeout.value = 7
    timeout.save()
    client.complete("Descrivi", Description)
    _, sent, seconds = transport.call_args.args
    assert sent["max_tokens"] == 1024
    assert seconds == 7
    assert sent["model"] == record.local_path
    assert sent["messages"][0]["content"] == prompt.template
