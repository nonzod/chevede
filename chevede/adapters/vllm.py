"""Client HTTP vLLM con output strutturati e trasporto sostituibile nei test."""

import base64
import json
from collections.abc import Callable, Sequence
from http.client import HTTPException
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from chevede.adapters.contracts import SchemaT


class VllmFailure(Exception):
    def __init__(self, code: str, *, retryable: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retryable = retryable


class JsonTransport(Protocol):
    def __call__(self, url: str, payload: dict[str, object], timeout: float) -> bytes: ...


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def post_json(url: str, payload: dict[str, object], timeout: float) -> bytes:
    request = Request(
        url,
        data=json.dumps(payload, allow_nan=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    # Il traffico locale non passa da proxy d'ambiente né segue redirect esterni.
    opener = build_opener(ProxyHandler({}), NoRedirects())
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as error:
        error.close()
        raise VllmFailure(
            f"http_{error.code}", retryable=error.code in {408, 429, 500, 502, 503, 504}
        ) from error
    except (URLError, TimeoutError, OSError, HTTPException) as error:
        raise VllmFailure("transport_unavailable", retryable=True) from error


class GenerationSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    temperature: float = Field(ge=0, le=2)
    max_tokens: int = Field(gt=0)


class Message(BaseModel):
    model_config = ConfigDict(strict=True)
    content: str
    refusal: str | None = None
    tool_calls: list[object] | None = None


class Choice(BaseModel):
    message: Message
    finish_reason: str


class Completion(BaseModel):
    choices: list[Choice] = Field(min_length=1, max_length=1)


class VllmClient:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        system_prompt: str,
        generation: GenerationSettings,
        timeout_seconds: Callable[[], float],
        transport: JsonTransport = post_json,
        visual_array_max_items: int | None = None,
    ) -> None:
        parsed = urlsplit(base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Endpoint vLLM non valido")
        if not model or not system_prompt:
            raise ValueError("Modello e prompt devono provenire dalla configurazione")
        if visual_array_max_items is not None and visual_array_max_items < 1:
            raise ValueError("Limite degli elementi visivi non valido")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.system_prompt = system_prompt
        self.generation = generation
        self.timeout_seconds = timeout_seconds
        self.transport = transport
        self.visual_array_max_items = visual_array_max_items

    def complete(self, prompt: str, schema: type[SchemaT]) -> SchemaT:
        return self._complete(prompt, schema, ())

    def describe(self, prompt: str, schema: type[SchemaT], frames: Sequence[Path]) -> SchemaT:
        if not frames:
            raise ValueError("La descrizione visiva richiede almeno un fotogramma")
        return self._complete(prompt, schema, frames)

    def _complete(self, prompt: str, schema: type[SchemaT], frames: Sequence[Path]) -> SchemaT:
        output_schema = schema.model_json_schema()
        if frames and self.visual_array_max_items is not None:
            for field in output_schema.get("properties", {}).values():
                if field.get("type") == "array":
                    field["maxItems"] = self.visual_array_max_items
        content: list[dict[str, object]] = [{"type": "text", "text": prompt}]
        for frame in frames:
            try:
                data = frame.read_bytes()
            except OSError as error:
                raise VllmFailure("missing_frame") from error
            if not data.startswith(b"\xff\xd8\xff"):
                raise VllmFailure("invalid_jpeg")
            encoded = base64.b64encode(data).decode("ascii")
            content.append(
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}
            )
        payload: dict[str, object] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": content},
            ],
            "stream": False,
            **self.generation.model_dump(),
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": output_schema},
            },
        }
        timeout = self.timeout_seconds()
        if not 0 < timeout < float("inf"):
            raise ValueError("Timeout vLLM non valido")
        raw = self.transport(self.url, payload, timeout)
        try:
            completion = Completion.model_validate_json(raw)
            message = completion.choices[0].message
            if completion.choices[0].finish_reason == "length":
                raise VllmFailure("truncated_structured_output")
            if completion.choices[0].finish_reason != "stop":
                raise VllmFailure("unexpected_completion")
            if message.refusal is not None or message.tool_calls:
                raise VllmFailure("unexpected_completion")
            result = schema.model_validate_json(message.content, strict=True)
            if (
                frames
                and self.visual_array_max_items is not None
                and any(
                    isinstance(value, list) and len(value) > self.visual_array_max_items
                    for value in result.model_dump().values()
                )
            ):
                raise VllmFailure("invalid_structured_output")
            return result
        except ValidationError as error:
            raise VllmFailure("invalid_structured_output") from error
