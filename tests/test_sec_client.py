import pytest
import requests

from auto_pipeline.config import Company
from auto_pipeline.extract import extract_company
from auto_pipeline.sec_client import SecClient


class FakeResponse:
    def __init__(self, status: int, payload: dict | None = None):
        self.status_code = status
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class FakeSession:
    def __init__(self, responses):
        self.headers = {}
        self.responses = list(responses)
        self.urls = []

    def get(self, url, timeout):
        self.urls.append(url)
        return self.responses.pop(0)


def make_client(responses):
    session = FakeSession(responses)
    sleeps = []
    client = SecClient("Test test@example.com", session=session, sleep=sleeps.append)
    return client, session, sleeps


def test_sends_user_agent_and_padded_cik():
    client, session, _ = make_client([FakeResponse(200, {"cik": 37996})])
    client.company_facts("0000037996")
    assert session.headers["User-Agent"] == "Test test@example.com"
    assert session.urls == ["https://data.sec.gov/api/xbrl/companyfacts/CIK0000037996.json"]


def test_retries_on_429_then_succeeds():
    client, session, sleeps = make_client([FakeResponse(429), FakeResponse(200, {"ok": 1})])
    assert client.get_json("u") == {"ok": 1}
    assert len(session.urls) == 2
    assert any(s >= 1.0 for s in sleeps)  # backoff happened


def test_gives_up_after_max_retries():
    client, _, _ = make_client([FakeResponse(503)] * 5)
    with pytest.raises(requests.HTTPError):
        client.get_json("u")


def test_does_not_retry_404():
    client, session, _ = make_client([FakeResponse(404), FakeResponse(200)])
    with pytest.raises(requests.HTTPError):
        client.get_json("u")
    assert len(session.urls) == 1


def test_extract_writes_file_and_checks_cik(tmp_path):
    ford = Company(37996, "F", "Ford Motor", "Legacy automaker")
    client, _, _ = make_client([FakeResponse(200, {"cik": 37996, "facts": {}})])
    out = extract_company(client, ford, tmp_path)
    assert out.name == "CIK0000037996.json"
    assert not list(tmp_path.rglob("*.tmp"))

    client, _, _ = make_client([FakeResponse(200, {"cik": 1, "facts": {}})])
    with pytest.raises(ValueError):
        extract_company(client, ford, tmp_path)
