"""Tests for M365 auth routes."""

import logging

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI

from probos.routers.auth_m365 import router


@pytest.fixture
def app():
    """Create test FastAPI app."""
    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def client(app):
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_config():
    """Mock config."""
    config = MagicMock()
    config.m365.enabled = True
    config.m365.client_id = "test-client-id"
    config.m365.authority = "https://login.microsoftonline.com/common"
    config.m365.scopes = ["https://graph.microsoft.com/.default"]
    return config


def test_authorize_m365_disabled(client):
    """Test authorize endpoint when M365 is disabled."""
    mock_runtime = MagicMock()
    mock_runtime.config.m365.enabled = False
    client.app.state.runtime = mock_runtime

    response = client.post("/auth/m365/authorize")
    assert response.status_code == 400
    assert "not enabled" in response.json()["detail"]


def test_authorize_m365_no_client_id(client):
    """Test authorize endpoint when client_id is missing."""
    mock_runtime = MagicMock()
    mock_runtime.config.m365.enabled = True
    mock_runtime.config.m365.client_id = None
    client.app.state.runtime = mock_runtime

    response = client.post("/auth/m365/authorize")
    assert response.status_code == 400
    assert "client_id" in response.json()["detail"]


def test_authorize_m365_success(client, mock_config):
    """Test successful authorize endpoint."""
    mock_runtime = MagicMock()
    mock_runtime.config = mock_config
    mock_runtime._m365_device_flows = {}
    client.app.state.runtime = mock_runtime

    mock_app = MagicMock()
    mock_app.initiate_device_flow.return_value = {
        "device_code": "test-device-code",
        "user_code": "ABC123",
        "verification_uri": "https://example.com/auth",
        "expires_in": 900,
        "interval": 5,
    }

    with patch("msal.PublicClientApplication", return_value=mock_app):
        response = client.post("/auth/m365/authorize")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "device_code_initiated"
    assert data["user_code"] == "ABC123"
    assert data["verification_uri"] == "https://example.com/auth"


def test_complete_m365_no_device_code(client):
    """Test complete endpoint without device_code."""
    mock_runtime = MagicMock()
    client.app.state.runtime = mock_runtime

    response = client.post("/auth/m365/complete", json={})
    assert response.status_code == 400
    assert "device_code" in response.json()["detail"]


def test_complete_m365_unknown_flow(client):
    """Test complete endpoint with unknown device_code."""
    mock_runtime = MagicMock()
    mock_runtime._m365_device_flows = {}
    client.app.state.runtime = mock_runtime

    response = client.post("/auth/m365/complete", json={"device_code": "unknown"})
    assert response.status_code == 400
    assert "Unknown device_code" in response.json()["detail"]


_ROUTE_LOGGER = "probos.routers.auth_m365"


def _authorize_with_flow(client, mock_config, flow):
    """#1905 C1: post /authorize with MSAL's device-code response mocked as ``flow``."""
    mock_runtime = MagicMock()
    mock_runtime.config = mock_config
    mock_runtime._m365_device_flows = {}
    client.app.state.runtime = mock_runtime
    mock_app = MagicMock()
    mock_app.initiate_device_flow.return_value = flow
    with patch("msal.PublicClientApplication", return_value=mock_app):
        response = client.post("/auth/m365/authorize")
    return response, mock_runtime


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        pytest.param(
            {"verification_url": "https://old.example/auth"},
            "https://old.example/auth",
            id="url-only",
        ),
        pytest.param(
            {
                "verification_uri": "https://new.example/auth",
                "verification_url": "https://old.example/auth",
            },
            "https://new.example/auth",
            id="both-documented-wins",
        ),
    ],
)
def test_authorize_m365_verification_key_fallback(client, mock_config, keys, expected):
    """#1905 C1 (F7): the older key still works; the documented key wins when both arrive."""
    flow = {"device_code": "dc", "user_code": "ABC123", **keys}
    response, runtime = _authorize_with_flow(client, mock_config, flow)
    assert response.status_code == 200
    assert response.json()["verification_uri"] == expected
    assert list(runtime._m365_device_flows) == ["dc"]


def test_authorize_m365_without_a_verification_uri_is_502(client, mock_config, caplog):
    """#1905 C1 (F7): neither key is an upstream fault, refused before the flow is stored."""
    flow = {"device_code": "dc-poll-secret", "user_code": "WDJB-MJHT", "expires_in": 900, "interval": 5}
    with caplog.at_level(logging.WARNING, logger=_ROUTE_LOGGER):
        response, runtime = _authorize_with_flow(client, mock_config, flow)
    assert response.status_code == 502
    assert response.json()["detail"] == "M365 device-code response had no verification URI."
    assert runtime._m365_device_flows == {}
    records = [r for r in caplog.records if r.name == _ROUTE_LOGGER]
    assert [r.levelno for r in records] == [logging.WARNING]
    message = records[0].getMessage()
    assert "verification_uri" in message and "device_code" in message
    assert "dc-poll-secret" not in caplog.text and "WDJB-MJHT" not in caplog.text


def test_authorize_m365_without_user_code_keeps_its_500(client, mock_config, caplog):
    """#1905 C1: the existing refusal reaches the caller with its own detail, logged by key."""
    flow = {"error": "invalid_client", "error_description": "AADSTS700016 secret-ish text"}
    with caplog.at_level(logging.WARNING, logger=_ROUTE_LOGGER):
        response, runtime = _authorize_with_flow(client, mock_config, flow)
    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to initiate device-code flow."
    assert runtime._m365_device_flows == {}
    records = [r for r in caplog.records if r.name == _ROUTE_LOGGER]
    assert [r.levelno for r in records] == [logging.WARNING]
    assert "no user_code" in records[0].getMessage()
    assert "AADSTS700016" not in caplog.text
