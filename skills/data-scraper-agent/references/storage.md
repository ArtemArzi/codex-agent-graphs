# Storage and orchestration

This community example assumes an authorized Notion database with compatible
SDK, schema and URL identity. Check those assumptions first. A price series
may require a product and observation time instead of a URL alone. Adapt the
adapter for other stores. Implement the project's durable retry path before
using enrichment. This illustration alone provides no crash recovery.

```python
# storage/notion_sync.py
import os
from notion_client import Client
from notion_client.errors import APIResponseError

_client = None

def get_client():
    global _client
    if _client is None:
        _client = Client(auth=os.environ["NOTION_TOKEN"])
    return _client

def get_existing_urls(db_id: str) -> set[str]:
    """Fetch all URLs already stored - used for deduplication."""
    client, seen, cursor = get_client(), set(), None
    while True:
        resp = client.databases.query(database_id=db_id, page_size=100, **{"start_cursor": cursor} if cursor else {})
        for page in resp["results"]:
            url = page["properties"].get("URL", {}).get("url", "")
            if url: seen.add(url)
        if not resp["has_more"]: break
        cursor = resp["next_cursor"]
    return seen

def push_item(db_id: str, item: dict) -> bool:
    """Push one item to Notion. Returns True on success."""
    props = {
        "Name": {"title": [{"text": {"content": item.get("name", "")[:100]}}]},
        "URL": {"url": item.get("url")},
        "Source": {"select": {"name": item.get("source", "Unknown")}},
        "Date Found": {"date": {"start": item.get("date_found")}},
        "Status": {"select": {"name": "New"}},
    }
    # AI fields
    if item.get("ai_score") is not None:
        props["AI Score"] = {"number": item["ai_score"]}
    if item.get("ai_summary"):
        props["Summary"] = {"rich_text": [{"text": {"content": item["ai_summary"][:2000]}}]}
    if item.get("ai_notes"):
        props["Notes"] = {"rich_text": [{"text": {"content": item["ai_notes"][:2000]}}]}

    try:
        get_client().pages.create(parent={"database_id": db_id}, properties=props)
        return True
    except APIResponseError:
        print("[notion] Push failed")
        return False

def sync(db_id: str, items: list[dict]) -> tuple[int, int, int]:
    existing = get_existing_urls(db_id)
    added = skipped = failed = 0
    for item in items:
        if not item.get("url"):
            failed += 1
            continue
        if item["url"] in existing:
            skipped += 1; continue
        if push_item(db_id, item):
            added += 1; existing.add(item["url"])
        else:
            failed += 1
    return added, skipped, failed
```

## Runner

```python
# scraper/main.py
import os, sys, yaml
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

from scraper.sources import my_source          # add your sources

# NOTE: This example uses Notion. If storage.provider is "sheets" or "supabase",
# replace this import with storage.sheets_sync or storage.supabase_sync and update
# the env var and sync() call accordingly.
from storage.notion_sync import sync

SOURCES = [
    ("My Source", my_source.fetch),
]

def main(retain_for_retry=None):
    config = yaml.safe_load((Path(__file__).parent.parent / "config.yaml").read_text())
    provider = config.get("storage", {}).get("provider", "notion")

    # Resolve the storage target identifier from env based on provider
    if provider == "notion":
        db_id = os.environ.get("NOTION_DATABASE_ID")
        if not db_id:
            print("ERROR: NOTION_DATABASE_ID not set"); sys.exit(1)
    else:
        # Extend here for sheets (SHEET_ID) or supabase (SUPABASE_TABLE) etc.
        print(f"ERROR: provider '{provider}' not yet wired in main.py"); sys.exit(1)

    all_items = []

    for name, fetch_fn in SOURCES:
        try:
            items = fetch_fn()
            print(f"[{name}] {len(items)} items")
            all_items.extend(items)
        except Exception:
            sys.exit(f"[{name}] fetch failed")

    # Deduplicate by URL
    seen, deduped = set(), []
    for item in all_items:
        url = item.get("url")
        if not url:
            sys.exit("Missing item URL")
        if url not in seen:
            seen.add(url); deduped.append(item)

    print(f"Unique items: {len(deduped)}")

    if config.get("ai", {}).get("enabled") is True and deduped:
        if retain_for_retry is None:
            sys.exit("Configure an approved retry store before enabling enrichment")
        from ai.pipeline import analyse_batch
        raw_rows = deduped
        deduped = analyse_batch(raw_rows)
        if any("enrichment_error" in item for item in deduped):
            retain_for_retry(raw_rows)  # Must verify persistence or raise.
            sys.exit("Enrichment failed, storage incomplete")

    added, skipped, failed = sync(db_id, deduped)
    print(f"{added} created, {skipped} existing, {failed} failed")
    if failed:
        sys.exit(1)

if __name__ == "__main__":
    main()
```

Check one write by reading the stored values back. Test a repeated input,
an API rejection and an uncertain write. Reconcile uncertain writes before
retrying. Verify that failed writes never count as existing records and a
fetch failure cannot report success. With AI disabled, test that even a
configured credential produces zero model calls.

## Configuration example (config.yaml)

```yaml
# Include only options supported by the chosen adapters

# What to collect (pre-filter before AI)
filters:
  required_keywords: []      # item must contain at least one
  blocked_keywords: []       # item must not contain any

# Your priorities - AI uses these for scoring
priorities:
  - "example priority 1"
  - "example priority 2"

# Storage
storage:
  provider: "notion"         # notion | sheets | supabase | sqlite

# Feedback learning
feedback:
  positive_statuses: ["Saved", "Applied", "Interested"]
  negative_statuses: ["Skip", "Rejected", "Not relevant"]

# AI settings
ai:
  enabled: false
  model: ""                 # Set an approved current model, or GEMINI_MODEL in env
  min_score: 0               # filter out items below this score
  rate_limit_seconds: 7      # seconds between API calls
  batch_size: 5              # items per API call
```

## Requirements Template

```
requests  # Resolve a supported version in the project lockfile
beautifulsoup4
lxml
python-dotenv
pyyaml
notion-client   # if using Notion
# playwright   # uncomment for JS-rendered sites
```
