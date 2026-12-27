"""Saving a workspace writes workspaces only, whatever the id sent."""

import httpx
import pytest
from fastapi.testclient import TestClient

import app.api.workspaces as workspaces
from app.main import app

WORKSPACE = "urn:ngsi-ld:DataHubWorkspace:w1"
HEADERS = {"X-Tenant-ID": "test-tenant", "Authorization": "Bearer t"}


class Broker:
    """Answers the module's requests; ``stored`` is the entity that already has the id."""

    def __init__(self, stored=None, read_status=200):
        self.stored, self.read_status, self.calls = stored, read_status, []

    def __call__(self, request):
        self.calls.append((request.method, request.url.path))
        self.last_body = request.content
        if request.method == "POST":
            return httpx.Response(201 if self.stored is None else 409)
        if request.method == "GET":
            return httpx.Response(self.read_status, json=self.stored)
        return httpx.Response(204)

    @property
    def methods(self):
        return [m for m, _ in self.calls]


@pytest.fixture
def save(monkeypatch):
    monkeypatch.setattr(workspaces, "PLATFORM_API_URL", "http://platform.invalid")
    monkeypatch.setattr(workspaces, "ORION_URL", "")
    real = httpx.AsyncClient

    def _save(broker, **body):
        monkeypatch.setattr(workspaces.httpx, "AsyncClient",
                            lambda **k: real(transport=httpx.MockTransport(broker), **k))
        payload = {"id": WORKSPACE, "type": "DataHubWorkspace",
                   "name": {"type": "Property", "value": "My view"}, **body}
        return TestClient(app).post("/api/datahub/workspaces", headers=HEADERS, json=payload)

    return _save


def test_a_new_workspace_is_created(save):
    broker = Broker()
    assert save(broker).status_code == 201
    assert broker.calls == [("POST", "/ngsi-ld/v1/entities")]


@pytest.mark.parametrize("stored_type", [
    "DataHubWorkspace", "nkz:DataHubWorkspace", "https://example.org/ns#DataHubWorkspace",
    "https://example.org/ns/DataHubWorkspace", ["DataHubWorkspace"]])
def test_an_existing_workspace_is_updated(save, stored_type):
    broker = Broker({"id": WORKSPACE, "type": stored_type})
    resp = save(broker)
    assert (resp.status_code, resp.json()["status"]) == (200, "updated")
    assert broker.calls[-1] == ("PATCH", f"/ngsi-ld/v1/entities/{WORKSPACE}/attrs")


@pytest.mark.parametrize("stored_type", ["Device", "AgriParcel", ["DataHubWorkspace", "Device"], [], None])
def test_an_existing_entity_of_another_type_is_left_alone(save, stored_type):
    broker = Broker({"id": WORKSPACE, "type": stored_type})
    assert save(broker).status_code == 409
    assert broker.methods == ["POST", "GET"]


@pytest.mark.parametrize("status", [403, 404, 500])
def test_an_unreadable_entity_is_left_alone(save, status):
    broker = Broker({"id": WORKSPACE, "type": "DataHubWorkspace"}, read_status=status)
    assert save(broker).status_code == 502
    assert broker.methods == ["POST", "GET"]


@pytest.mark.parametrize("entity_id", [
    "urn:ngsi-ld:Device:test-tenant:d1", "urn:ngsi-ld:AgriParcel:p1", "w1",
    "urn:ngsi-ld:DataHubWorkspace:", f"{WORKSPACE}/../../subscriptions/s1", f"{WORKSPACE}?x=1",
    f"{WORKSPACE}\n", "urn:ngsi-ld:DataHubWorkspace:%2e%2e"])
def test_other_ids_never_reach_the_broker(save, entity_id):
    broker = Broker({"id": entity_id, "type": "Device"})
    assert save(broker, id=entity_id).status_code == 400
    assert broker.calls == []


def test_the_context_is_always_the_platform_one(save):
    broker = Broker()
    save(broker, **{"@context": {"DataHubWorkspace": "https://example.org/Device"}})
    assert b"example.org" not in broker.last_body
    assert workspaces.CONTEXT_URL.encode() in broker.last_body
