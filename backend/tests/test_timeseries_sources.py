"""Only configured time series sources are fetched; any other source is a 400."""

import httpx
import pytest
from fastapi.testclient import TestClient

import app.api.timeseries as ts
from app.main import app

ADAPTER = "http://vegetation.example.invalid:8000"
BODY = {"start_time": "2026-01-01T00:00:00Z", "end_time": "2026-01-02T00:00:00Z"}
HEADERS = {"Authorization": "Bearer x", "X-Tenant-ID": "tenant-a"}


@pytest.fixture
def outgoing(monkeypatch):
    """Record every outgoing request and answer it with a 502 (no network)."""
    sent: list[str] = []

    async def _send(self, request, *args, **kwargs):
        sent.append(str(request.url))
        return httpx.Response(502, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", _send)
    monkeypatch.setenv("TIMESERIES_ADAPTER_VEGETATION_HEALTH_URL", ADAPTER)
    monkeypatch.setattr(ts, "PLATFORM_API_URL", "http://gateway.example.invalid:5000")
    return sent


def _client():
    return TestClient(app, raise_server_exceptions=False)


def test_unconfigured_source_has_no_adapter(monkeypatch):
    monkeypatch.delenv("TIMESERIES_ADAPTER_SOME_HOST_URL", raising=False)
    assert ts._get_adapter_base_url("some_host") is None
    assert ts._get_adapter_base_url("internal-service") is None


def test_configured_source_and_timescale_keep_their_adapter(monkeypatch):
    monkeypatch.setenv("TIMESERIES_ADAPTER_VEGETATION_HEALTH_URL", ADAPTER)
    monkeypatch.setattr(ts, "PLATFORM_API_URL", "http://gateway.example.invalid:5000")
    assert ts._get_adapter_base_url("vegetation_health") == ADAPTER
    assert ts._get_adapter_base_url("timescale") == "http://gateway.example.invalid:5000"


# /align needs at least two series; /export takes any number
@pytest.mark.parametrize("series", [
    [{"entity_id": "urn:ngsi-ld:AgriParcel:p1", "attribute": "a", "source": "internal-service"},
     {"entity_id": "urn:ngsi-ld:AgriParcel:p2", "attribute": "a", "source": "internal-service"}],
    # a known source next to an unknown one: nothing is fetched at all
    [{"entity_id": "urn:ngsi-ld:AgriParcel:p1", "attribute": "a", "source": "timescale"},
     {"entity_id": "urn:ngsi-ld:AgriParcel:p1", "attribute": "b", "source": "internal-service"}],
])
@pytest.mark.parametrize("path", ["/api/datahub/timeseries/align", "/api/datahub/export"])
def test_unknown_source_is_400_without_any_outgoing_call(outgoing, path, series):
    r = _client().post(path, json={**BODY, "series": series}, headers=HEADERS)
    assert r.status_code == 400
    assert r.json() == {"error": "Unknown time series source", "sources": ["internal-service"]}
    assert outgoing == []


def test_unknown_source_on_entity_data_is_400_without_any_outgoing_call(outgoing):
    r = _client().get(
        "/api/datahub/timeseries/entities/urn:ngsi-ld:AgriParcel:p1/data",
        params={"source": "internal-service", "attrs": "a", **BODY},
        headers=HEADERS,
    )
    assert r.status_code == 400
    assert r.json()["sources"] == ["internal-service"]
    assert outgoing == []


@pytest.mark.parametrize("path", ["/api/datahub/timeseries/align", "/api/datahub/export"])
def test_configured_source_still_goes_to_its_adapter(outgoing, path):
    """Negative control: a configured adapter is still called, and only it."""
    series = [{"entity_id": f"urn:ngsi-ld:AgriParcel:p{i}", "attribute": "ndviMean",
               "source": "vegetation_health"} for i in (1, 2)]
    _client().post(path, json={**BODY, "series": series}, headers=HEADERS)
    assert outgoing and all(u.startswith(ADAPTER + "/") for u in outgoing)


def test_configured_source_on_entity_data_still_goes_to_its_adapter(outgoing):
    _client().get(
        "/api/datahub/timeseries/entities/urn:ngsi-ld:AgriParcel:p1/data",
        params={"source": "vegetation_health", "attrs": "ndviMean", **BODY},
        headers=HEADERS,
    )
    assert outgoing and all(u.startswith(ADAPTER + "/") for u in outgoing)


@pytest.mark.parametrize("source", ["a.b", "a-b", "../x", "a b", "a\x00b", "vegetation\x00_health", "ä"])
def test_source_outside_the_name_alphabet_never_reads_the_environment(monkeypatch, source):
    looked_up: list[str] = []
    real = ts.os.getenv

    def _getenv(key, default=None):
        looked_up.append(key)
        return real(key, default)

    monkeypatch.setattr(ts.os, "getenv", _getenv)
    assert ts._get_adapter_base_url(source) is None
    assert looked_up == []


def test_odd_source_is_400_without_any_outgoing_call(outgoing):
    series = [{"entity_id": f"urn:ngsi-ld:AgriParcel:p{i}", "attribute": "a",
               "source": "vegetation_health\x00x"} for i in (1, 2)]
    r = _client().post("/api/datahub/timeseries/align", json={**BODY, "series": series}, headers=HEADERS)
    assert r.status_code == 400
    assert outgoing == []
