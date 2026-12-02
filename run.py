from src.saas_listing_service import TenantRequest, build_directory


def main() -> None:
    directory = build_directory()
    directory.onboard("clinic-tools", "admin@example.org")
    request = TenantRequest(
        tenant_id="clinic-tools",
        query="privacy-first SaaS tools for care teams",
        source_domains=("example.org",),
    )
    listings = directory.collect(request)
    print(f"collected {len(listings)} listings for {request.tenant_id}")


if __name__ == "__main__":
    main()
