"""Small, polite client for the SEC XBRL company facts API."""

from __future__ import annotations

import time
from typing import Any

import requests

BASE_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"
RETRY_STATUSES = {429, 500, 502, 503, 504}


class SecClient:
    """Rate-limited HTTP client. SEC allows at most 10 requests per second."""

    def __init__(
        self,
        user_agent: str,
        session: requests.Session | None = None,
        min_interval: float = 0.15,
        max_retries: int = 4,
        backoff: float = 1.0,
        sleep=time.sleep,
    ) -> None:
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip"})
        self.min_interval = min_interval
        self.max_retries = max_retries
        self.backoff = backoff
        self._sleep = sleep
        self._last_request = 0.0

    def _throttle(self) -> None:
        wait = self.min_interval - (time.monotonic() - self._last_request)
        if wait > 0:
            self._sleep(wait)
        self._last_request = time.monotonic()

    def get_json(self, url: str) -> dict[str, Any]:
        for attempt in range(self.max_retries + 1):
            self._throttle()
            resp = self.session.get(url, timeout=30)
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries:
                self._sleep(self.backoff * 2**attempt)
                continue
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError(f"unreachable: retries exhausted for {url}")

    def company_facts(self, cik10: str) -> dict[str, Any]:
        return self.get_json(BASE_URL.format(cik10=cik10))
