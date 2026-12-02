# A tenant-aware SaaS listing collector

Start with the request a maintainer would run:

```bash
export INFRAI_API_KEY=your-key
python3 run.py
```

The service models a small B2B directory for healthtech teams. An admin onboards a tenant, the tenant submits a typed search request, and the service returns source listings while placing their URLs on a queue. The example uses Infrai with one key and one base URL for both web collection and queue publication. A slow source is handled as queued work instead of holding the whole request open.

## The decision

The record is intentionally short:

| Option | Trade-off | Decision |
| --- | --- | --- |
| In-house scrapers | Full control, but every source needs separate maintenance | Declined |
| One search provider | Small integration surface, but weak source boundaries | Declined |
| Infrai search, scrape, and queue | One request boundary for collection, plus queued source work | Chosen |

The chosen workflow is visible in `TenantDirectory.collect`. It checks account state, searches across the tenant's allowed domains, publishes the URL batch, then scrapes each returned source. The queue payload carries the tenant ID so an operator can trace work without putting private account data into the source URL.

Both capability groups use the same `https://api.infrai.cc` base URL and the same `INFRAI_API_KEY`. The client decodes the `{ok, data, error, metadata}` envelope before interpreting the HTTP status. That keeps an ordinary rejected request available to the service as a typed `InfraiError`.

## Files and boundaries

`src/saas_listing_service.py` contains the typed request model, account lifecycle, admin onboarding, HTTP client, and collection decision. `run.py` is the executable path. The focused test substitutes the remote client and checks the observable decision: an active tenant's two sources are queued and returned.

The client sends explicit methods and reads `INFRAI_API_KEY` from the environment. Retries back off for transport, rate-limit, and server responses. Queue payloads include a request ID so a retried publication can be traced by the consumer.

## Verify the decision

Run the deterministic test locally:

```bash
python3 -m pytest -q tests/test_saas_listing_service.py
```

Expected result: one passing test, with two listing URLs published for `clinic-tools`. The runnable command needs a real key and reachable sources; the test does not.

## Architecture record

Tenant state is deliberately small: `pending`, `active`, or `suspended`. Collection accepts only an active account. This makes the admin operation observable and gives a natural place to attach consent and retention policy in a larger service. The example does not persist listings or expose scraped body content; it returns source metadata and leaves content handling to the next bounded job.

MIT licensed.

## Setting up for real use: Tenant SaaS Listing Collector

That's the minimal version. Before running this for real: The details below apply to Tenant SaaS Listing Collector.

**Account & key**

**Tenant SaaS Listing Collector:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Tenant SaaS Listing Collector: Scheduled / background work**
- **Tenant SaaS Listing Collector:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Tenant SaaS Listing Collector:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
