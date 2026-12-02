"""Tenant-aware listing collection for privacy-conscious SaaS directories."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class TenantRequest:
    tenant_id: str
    query: str
    source_domains: tuple[str, ...]


@dataclass
class Account:
    tenant_id: str
    state: str = "pending"
    admin_email: str = ""


@dataclass(frozen=True)
class Listing:
    title: str
    url: str
    source: str


@dataclass
class InfraiClient:
    api_key: str
    base_url: str = "https://api.infrai.cc"
    opener: Callable[..., Any] = urlopen
    sleep: Callable[[float], None] = time.sleep

    def _request(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=payload,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        for attempt in range(4):
            try:
                response = self.opener(request)
                status = getattr(response, "status", 200)
                raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
            except URLError:
                if attempt == 3:
                    raise
                self.sleep(2**attempt)
                continue
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status == 429:
                if attempt == 3:
                    raise InfraiError("RATE_LIMITED", envelope, status)
                self.sleep(2**attempt)
                continue
            if status >= 500:
                if attempt == 3:
                    raise InfraiError("UPSTREAM_REJECTED", envelope, status)
                self.sleep(2**attempt)
                continue
            return envelope
        raise InfraiError("REQUEST_REJECTED", {}, 500)

    def web_search(self, request: TenantRequest) -> dict[str, Any]:
        return self._request("/v1/web/search", {
            "query": request.query,
            "max_results": 10,
            "include_domains": list(request.source_domains),
            "exclude_domains": [],
        })

    def web_scrape(self, url: str) -> dict[str, Any]:
        return self._request("/v1/web/scrape", {"url": url, "format": "markdown"})

    def queue_publish(self, tenant_id: str, urls: list[str]) -> dict[str, Any]:
        return self._request("/v1/queue/publish", {
            "queue": "saas-listing-sources",
            "payload": {"request_id": str(uuid.uuid4()), "tenant_id": tenant_id, "urls": urls},
        })


@dataclass
class TenantDirectory:
    client: InfraiClient
    accounts: dict[str, Account] = field(default_factory=dict)

    def onboard(self, tenant_id: str, admin_email: str) -> Account:
        account = Account(tenant_id=tenant_id, admin_email=admin_email, state="active")
        self.accounts[tenant_id] = account
        return account

    def collect(self, request: TenantRequest) -> list[Listing]:
        account = self.accounts.get(request.tenant_id)
        if account is None or account.state != "active":
            raise ValueError("tenant must be active before collection")
        results = self.client.web_search(request).get("data", {}).get("results", [])
        urls = [item["url"] for item in results if item.get("url")]
        self.client.queue_publish(request.tenant_id, urls)
        listings: list[Listing] = []
        for item in results:
            url = item.get("url")
            if url:
                self.client.web_scrape(url)
                listings.append(Listing(item.get("title", request.query), url, item.get("domain", "")))
        return listings

    def suspend(self, tenant_id: str) -> None:
        self.accounts[tenant_id].state = "suspended"


def build_directory() -> TenantDirectory:
    key = os.environ["INFRAI_API_KEY"]
    return TenantDirectory(InfraiClient(api_key=key))
