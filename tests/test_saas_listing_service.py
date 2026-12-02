from src.saas_listing_service import Account, TenantDirectory, TenantRequest


class FakeClient:
    def __init__(self):
        self.published = []
        self.scraped = []

    def web_search(self, request):
        return {"ok": True, "data": {"results": [
            {"title": "Care planning", "url": "https://example.org/care", "domain": "example.org"},
            {"title": "Billing", "url": "https://example.net/billing", "domain": "example.net"},
        ]}}

    def queue_publish(self, tenant_id, urls):
        self.published.append((tenant_id, urls))
        return {"ok": True, "data": {}}

    def web_scrape(self, url):
        self.scraped.append(url)
        return {"ok": True, "data": {}}


def test_active_tenant_queues_and_returns_each_source():
    client = FakeClient()
    directory = TenantDirectory(client)
    directory.accounts["clinic-tools"] = Account("clinic-tools", "active")

    listings = directory.collect(TenantRequest("clinic-tools", "care software", ("example.org",)))

    assert [listing.title for listing in listings] == ["Care planning", "Billing"]
    assert client.published == [("clinic-tools", ["https://example.org/care", "https://example.net/billing"])]
    assert client.scraped == ["https://example.org/care", "https://example.net/billing"]
