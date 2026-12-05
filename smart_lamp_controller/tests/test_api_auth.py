import json
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from src.api_server import start_api_server
from utils.config import Config


API_TOKEN = "test-token-" + ("x" * 32)


@pytest.fixture
def api_server():
    httpd, thread = start_api_server(
        SimpleNamespace(is_connected=True),
        None,
        api_token=API_TOKEN,
        host="127.0.0.1",
        port=0,
    )
    try:
        yield "http://127.0.0.1:%d" % httpd.server_port
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


def _request(url, method="GET", token=None, body=None):
    headers = {}
    data = None
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=2)
    except urllib.error.HTTPError as error:
        response = error
    return response.code, json.loads(response.read().decode("utf-8"))


def test_status_requires_valid_bearer_token(api_server):
    status, payload = _request(api_server + "/status")
    assert status == 401
    assert payload == {"ok": False, "error": "Unauthorized"}

    status, payload = _request(api_server + "/status", token=API_TOKEN)
    assert status == 200
    assert payload == {"ok": True, "data": {"connected": True}}


def test_unauthorized_control_request_is_rejected(api_server):
    status, payload = _request(
        api_server + "/power",
        method="POST",
        body={"on": False},
    )
    assert status == 401
    assert payload["error"] == "Unauthorized"


def test_server_responds_without_stderr(api_server, monkeypatch):
    # pythonw.exe (tray mode) runs with sys.stderr = None
    monkeypatch.setattr("sys.stderr", None)

    status, payload = _request(api_server + "/status", token=API_TOKEN)
    assert status == 200
    assert payload == {"ok": True, "data": {"connected": True}}

    status, payload = _request(api_server + "/status")
    assert status == 401


def test_server_rejects_short_api_token():
    with pytest.raises(ValueError, match="at least 32 characters"):
        start_api_server(
            SimpleNamespace(is_connected=True),
            None,
            api_token="short",
            host="127.0.0.1",
            port=0,
        )


def test_config_persists_generated_api_token(tmp_path):
    config_path = str(tmp_path / "lamp_config.json")

    token = Config(config_path).get_or_create_api_token()
    reloaded_token = Config(config_path).get_or_create_api_token()
    second_config_path = tmp_path / "second_config.json"
    second_config_path.write_text("{}")
    separate_token = Config(str(second_config_path)).get_or_create_api_token()

    assert len(token) >= 32
    assert reloaded_token == token
    assert separate_token != token
