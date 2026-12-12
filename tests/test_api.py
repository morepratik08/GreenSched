import asyncio
import json

import pytest

from api import benchmark
from api.main import app


def request(path, data=None, *, host="127.0.0.1", authorization=None):
    async def invoke():
        body = json.dumps(data).encode() if data is not None else b""
        headers = [(b"content-type", b"application/json")]
        if authorization:
            headers.append((b"authorization", authorization.encode()))
        scope = {
            "type": "http", "method": "POST" if data is not None else "GET", "path": path,
            "query_string": b"", "headers": headers, "client": (host, 1), "root_path": "",
            "scheme": "http", "server": ("127.0.0.1", 8000), "http_version": "1.1",
        }
        response = []

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            response.append(message)

        await app(scope, receive, send)
        return response[0]["status"], json.loads(b"".join(item["body"] for item in response[1:]))

    return asyncio.run(invoke())


def test_simulation_result_and_request_validation():
    status, results = request("/simulate", {"scheduler": "edf", "jobs": 3, "horizon": 1})
    assert status == 200
    assert results["dispatch_mode"] == "parallel"
    assert results["requested_jobs"] == 3 and results["released_jobs"] == 1
    assert [job["status"] for job in results["job_records"]] == ["running", "unreleased", "unreleased"]
    assert request("/simulate", {"scheduler": "unknown"})[0] == 422
    assert request("/compare", {"jobs": 251})[0] == 422


def test_custom_hardware_comparison_includes_profile_and_policy_coverage():
    status, replay = request("/compare", {"jobs": 3, "hardware_runtime": True, "horizon": 4,
                                          "renewable_profile": [0, 0.2, 0.5, 1]})
    assert status == 200
    assert replay["renewable_availability"] == [0, 0.2, 0.5, 1]
    assert len(replay["policies"]) == 4 and len(replay["unavailable"]) == 3


def test_packaged_study_and_remote_access(monkeypatch):
    monkeypatch.delenv("GREENSCHED_API_TOKEN", raising=False)
    status, archived = request("/benchmark/confirmation")
    assert status == 200 and archived["dispatch_mode"] == "single" and len(archived["rows"]) == 9
    assert request("/ready")[0] == 200
    assert request("/ready", host="192.0.2.4")[0] == 403
    monkeypatch.setenv("GREENSCHED_API_TOKEN", "unit-test-token")
    assert request("/ready", host="192.0.2.4")[0] == 401
    assert request("/ready", host="192.0.2.4", authorization="Bearer unit-test-token")[0] == 200


def test_checkpoint_content_is_verified_before_loading(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark, "CHECKPOINT_ROOT", tmp_path)
    (tmp_path / "ppo_guarded_seed_42.zip").write_bytes(b"unexpected checkpoint content")
    with pytest.raises(ValueError, match="integrity"):
        benchmark.load_checkpoint("ppo_guarded_seed_42", "ppo")
