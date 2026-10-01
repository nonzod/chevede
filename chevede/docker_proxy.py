"""Proxy Docker ristretto: solo start/stop/inspect di ID completi autorizzati."""

import http.client
import json
import os
import re
import socket
from collections.abc import Callable, Mapping
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class UnixConnection(http.client.HTTPConnection):
    def __init__(self, path: str, timeout: float) -> None:
        super().__init__("docker", timeout=timeout)
        self.path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def docker_request(method: str, path: str, timeout: float) -> tuple[int, bytes]:
    connection = UnixConnection(
        os.environ.get("CHEVEDE_DOCKER_SOCKET", "/var/run/docker.sock"), timeout
    )
    try:
        connection.request(method, path, body=None)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


class DockerPolicy:
    def __init__(
        self,
        allowed_ids: list[str],
        timeout: float,
        stop_timeout: int,
        transport: Callable[[str, str, float], tuple[int, bytes]] = docker_request,
    ) -> None:
        if any(re.fullmatch(r"[a-f0-9]{64}", item) is None for item in allowed_ids):
            raise ValueError("Servono ID Docker completi")
        if timeout <= stop_timeout or stop_timeout < 0:
            raise ValueError("Il timeout HTTP deve superare il timeout di stop")
        self.allowed = frozenset(allowed_ids)
        self.timeout, self.stop_timeout, self.transport = timeout, stop_timeout, transport

    def dispatch(
        self, method: str, path: str, headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        normalized = {key.lower(): value for key, value in headers.items()}
        if normalized.get("content-length", "0") != "0" or "transfer-encoding" in normalized:
            return 400, {"error": "request_body_forbidden"}
        if method == "GET" and path == "/health/":
            return 200, {"status": "ok"}
        match = re.fullmatch(r"/containers/([a-f0-9]{64})/(start|stop|json)", path)
        if match is None or match[1] not in self.allowed:
            return 403, {"error": "operation_forbidden"}
        action = match[2]
        if method != ("GET" if action == "json" else "POST"):
            return 405, {"error": "method_forbidden"}
        target = path + (f"?t={self.stop_timeout}" if action == "stop" else "")
        status, body = self.transport(method, target, self.timeout)
        if action != "json":
            return (
                (200, {"status": "ok"})
                if status in {204, 304}
                else (502, {"error": "docker_operation_failed"})
            )
        if status != 200:
            return 502, {"error": "docker_inspect_failed"}
        raw = json.loads(body)
        # Non esporre Env, mount host o altri dati non necessari al controllore.
        labels = raw["Config"].get("Labels") or {}
        return 200, {
            "id": raw["Id"],
            "running": raw["State"]["Running"],
            "status": raw["State"]["Status"],
            "command": raw["Config"]["Cmd"],
            "labels": {
                key: labels.get(key)
                for key in ("chevede.model_id", "chevede.model_checksum", "chevede.gpu_index")
            },
            "gpu_device_ids": [
                device
                for request in raw.get("HostConfig", {}).get("DeviceRequests", [])
                for device in (request.get("DeviceIDs") or [])
            ],
        }


def configured_policy() -> DockerPolicy:
    from chevede.core.models import SystemSetting

    values = dict(
        SystemSetting.objects.filter(key__startswith="docker_proxy_").values_list("key", "value")
    )
    return DockerPolicy(
        values["docker_proxy_allowed_container_ids"],
        values["docker_proxy_request_timeout_seconds"],
        values["docker_proxy_stop_timeout_seconds"],
    )


class Handler(BaseHTTPRequestHandler):
    def _request(self) -> None:
        from django.db import connections

        try:
            status, payload = configured_policy().dispatch(
                self.command, self.path, dict(self.headers)
            )
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            status, payload = 503, {"error": "docker_proxy_unavailable"}
        finally:
            connections.close_all()
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = _request
    do_POST = _request

    def log_message(self, format: str, *args: object) -> None:
        import logging

        logging.getLogger(__name__).info("docker_proxy_request", extra={"method": self.command})


def main() -> None:
    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chevede.settings")
    django.setup()
    configured_policy()  # Configurazione errata: fallire prima di accettare connessioni.
    ThreadingHTTPServer(("0.0.0.0", 2375), Handler).serve_forever()


if __name__ == "__main__":
    main()
