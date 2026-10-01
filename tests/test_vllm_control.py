import json
from typing import Any

import pytest

from chevede.adapters.runtime import AnalysisFailure
from chevede.core.models import ModelRecord
from chevede.core.vllm_control import VllmBinding, VllmProcess, command_for_model
from chevede.docker_proxy import DockerPolicy

CONTAINER = "a" * 64


@pytest.mark.parametrize(
    "method,path,headers",
    [
        ("POST", "/containers/create", {}),
        ("POST", f"/containers/{CONTAINER}/exec", {}),
        ("GET", "/containers/json", {}),
        ("POST", f"/containers/{'b' * 64}/start", {}),
        ("POST", f"/containers/{CONTAINER}/stop?t=0", {}),
        ("DELETE", f"/containers/{CONTAINER}/json", {}),
        ("POST", f"/containers/{CONTAINER}/start", {"Content-Length": "1"}),
        ("POST", f"/containers/{CONTAINER}/start", {"Transfer-Encoding": "chunked"}),
    ],
)
def test_proxy_does_not_forward_forbidden_operations(
    method: str, path: str, headers: dict[str, str]
) -> None:
    def forbidden(*args: Any) -> tuple[int, bytes]:
        pytest.fail("forbidden operation reached Docker")

    proxy = DockerPolicy([CONTAINER], 60, 10, forbidden)
    status, _ = proxy.dispatch(method, path, headers)
    assert status in {400, 403, 405}


def test_proxy_filters_inspection_and_controls_stop_timeout() -> None:
    calls = []

    def transport(method: str, path: str, timeout: float) -> tuple[int, bytes]:
        calls.append((method, path, timeout))
        if method == "POST":
            return 304, b""
        return 200, json.dumps(
            {
                "Id": CONTAINER,
                "State": {"Running": False, "Status": "exited"},
                "Config": {
                    "Cmd": ["--model", "/models/test"],
                    "Labels": {},
                    "Env": ["SECRET=private"],
                },
                "HostConfig": {"DeviceRequests": [{"DeviceIDs": ["3"]}]},
            }
        ).encode()

    proxy = DockerPolicy([CONTAINER], 60, 10, transport)
    status, data = proxy.dispatch("GET", f"/containers/{CONTAINER}/json", {})
    assert status == 200 and data["gpu_device_ids"] == ["3"]
    assert "SECRET" not in json.dumps(data)
    assert proxy.dispatch("POST", f"/containers/{CONTAINER}/stop", {})[0] == 200
    assert calls[-1] == ("POST", f"/containers/{CONTAINER}/stop?t=10", 60)


def record() -> ModelRecord:
    return ModelRecord(
        pk=7,
        runtime="vllm",
        local_path="/models/test",
        checksum="b" * 64,
        runtime_parameters={
            "max_model_len": 4096,
            "max_num_seqs": 2,
            "gpu_memory_utilization": 0.5,
        },
        quantization="awq",
    )


def state(model: ModelRecord, running: bool) -> dict[str, Any]:
    return {
        "id": CONTAINER,
        "running": running,
        "command": command_for_model(model),
        "labels": {
            "chevede.model_id": str(model.pk),
            "chevede.model_checksum": model.checksum,
            "chevede.gpu_index": "3",
        },
        "gpu_device_ids": ["3"],
    }


def test_control_checks_model_command_and_gpu_then_starts_and_stops() -> None:
    model = record()
    running = False
    calls = []

    def transport(method: str, url: str, timeout: float) -> dict[str, Any]:
        nonlocal running
        calls.append((method, url))
        if url.endswith("/json"):
            return state(model, running)
        if url.endswith("/models"):
            return {"data": [{"id": model.local_path}]}
        running = url.endswith("/start")
        return {"status": "ok"}

    process = VllmProcess(
        VllmBinding(container_id=CONTAINER, model_id=model.pk, api_base_url="http://model:8000/v1"),
        model,
        3,
        proxy_url="http://proxy:2375",
        timeout=60,
        startup_timeout=600,
        poll_seconds=1,
        transport=transport,
    )
    process.start()
    assert running
    process.stop()
    assert not running
    assert [url.rsplit("/", 1)[-1] for method, url in calls if method == "POST"] == [
        "start",
        "stop",
    ]
    assert "--gpu-memory-utilization" in command_for_model(model)


@pytest.mark.parametrize(
    "field,replacement",
    [("command", ["--model", "/models/other"]), ("gpu_device_ids", ["0"]), ("labels", {})],
)
def test_mismatched_container_is_never_started(field: str, replacement: Any) -> None:
    model = record()

    def transport(method: str, url: str, timeout: float) -> dict[str, Any]:
        assert method == "GET"
        return {**state(model, False), field: replacement}

    process = VllmProcess(
        VllmBinding(container_id=CONTAINER, model_id=model.pk, api_base_url="http://model/v1"),
        model,
        3,
        proxy_url="http://proxy",
        timeout=60,
        startup_timeout=600,
        poll_seconds=1,
        transport=transport,
    )
    with pytest.raises(AnalysisFailure) as error:
        process.start()
    assert error.value.code == "vllm_container_configuration_mismatch"


def test_startup_timeout_uses_configured_budget_without_real_sleep() -> None:
    model = record()
    elapsed = 0.0

    def sleep(seconds: float) -> None:
        nonlocal elapsed
        elapsed += seconds

    def transport(method: str, url: str, timeout: float) -> dict[str, Any]:
        return {"data": []} if url.endswith("/models") else state(model, True)

    process = VllmProcess(
        VllmBinding(container_id=CONTAINER, model_id=model.pk, api_base_url="http://model/v1"),
        model,
        3,
        proxy_url="http://proxy",
        timeout=2,
        startup_timeout=5,
        poll_seconds=2,
        transport=transport,
        clock=lambda: elapsed,
        sleep=sleep,
    )
    with pytest.raises(AnalysisFailure) as error:
        process.start()
    assert error.value.code == "vllm_startup_timeout"
    assert elapsed == 5


def test_http_proxy_handler_enforces_policy_without_forwarding_arbitrary_paths(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import http.client
    from http.server import ThreadingHTTPServer
    from threading import Thread

    from chevede import docker_proxy

    def forbidden(*args: Any) -> tuple[int, bytes]:
        pytest.fail("forbidden HTTP request reached Docker")

    policy = DockerPolicy([CONTAINER], 60, 10, forbidden)
    monkeypatch.setattr(docker_proxy, "configured_policy", lambda: policy)
    server = ThreadingHTTPServer(("127.0.0.1", 0), docker_proxy.Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        for path, expected in [
            ("/health/", 200),
            ("/containers/json", 403),
            ("/containers/create", 403),
        ]:
            connection = http.client.HTTPConnection("127.0.0.1", server.server_port)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                assert response.status == expected
                response.read()
            finally:
                connection.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
