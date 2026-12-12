# Source adapters

Use the project's schema and identity. The REST example expects a results
array. Test a real empty array, a missing field, HTTP 500, duplicate identity
and a known row. For HTML and RSS verify the expected container, content type
and access status before accepting zero matches. Check resolved URLs against
the permitted source before following any link.

```python
# scraper/sources/my_source.py
"""
[Source Name] - scrapes [what] from [where].
Method: [REST API / HTML scraping / RSS feed]
"""
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from scraper.filters import is_relevant

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; research-bot/1.0)",
}


def fetch() -> list[dict]:
    """
    Returns a list of items with consistent schema.
    Each item must have at minimum: name, url, date_found.
    """
    results = []

    # ---- REST API source ----
    resp = requests.get("https://api.example.com/items", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    rows = resp.json()["results"]
    if not isinstance(rows, list):
        raise ValueError("invalid results")
    for item in rows:
        if not is_relevant(item["title"]):
            continue
        if not item.get("link"):
            raise ValueError("missing item identity")
        results.append(_normalise(item))

    return results


def _normalise(raw: dict) -> dict:
    """Convert raw API/HTML data to the standard schema."""
    return {
        "name": raw.get("title", ""),
        "url": raw.get("link", ""),
        "source": "MySource",
        "date_found": datetime.now(timezone.utc).date().isoformat(),
        # add domain-specific fields here
    }
```

**HTML scraping pattern:**
```python
soup = BeautifulSoup(resp.text, "lxml")
for card in soup.select("[class*='listing']"):
    title = card.select_one("h2, h3").get_text(strip=True)
    link = card.select_one("a")["href"]
    if not link.startswith("http"):
        link = f"https://example.com{link}"
```

**RSS feed pattern:**
```python
import xml.etree.ElementTree as ET
root = ET.fromstring(resp.text)
for item in root.findall(".//item"):
    title = item.findtext("title", "")
    link = item.findtext("link", "")
```

## Pagination
```python
page = 1
while page <= page_budget:
    resp = requests.get(url, params={"page": page, "limit": 50}, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    items = data["results"]
    if not isinstance(items, list) or (not items and data.get("has_more")):
        raise ValueError("invalid page")
    for item in items:
        results.append(_normalise(item))
    if not data.get("has_more"):
        break
    page += 1
else:
    raise RuntimeError("partial collection: page budget reached")
```

## Browser rendering
```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(url)
    page.wait_for_selector(".listing")
    html = page.content()
    browser.close()

soup = BeautifulSoup(html, "lxml")
```

Set a positive page budget, respect rate limits and check the final page
against the source contract. Browser rendering requires an approved runtime.
Close owned browser resources even on failure and preserve shared sessions.
