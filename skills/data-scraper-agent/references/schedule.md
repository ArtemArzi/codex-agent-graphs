# Scheduled collection

Only activate an approved cadence, timezone, account and destination after
checking quotas, runner cost, storage permission and a manual run. This
GitHub Actions example assumes an authorized Notion write. It needs neither
a model key nor repository write access. Adapt the interval and runtime,
avoid overlapping writers and use the project's approved action versions.

```yaml
# .github/workflows/scraper.yml
name: Data Scraper Agent

on:
  schedule:
    - cron: "0 */3 * * *"  # every 3 hours - adjust to your needs
  workflow_dispatch:        # allow manual trigger

permissions:
  contents: read

jobs:
  scrape:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - uses: actions/checkout@v4
        with:
          persist-credentials: false

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: "pip"

      - run: pip install -r requirements.txt

      # Uncomment if Playwright is enabled in requirements.txt
      # - name: Install Playwright browsers
      #   run: python -m playwright install chromium --with-deps

      - name: Run agent
        env:
          NOTION_TOKEN: ${{ secrets.NOTION_TOKEN }}
          NOTION_DATABASE_ID: ${{ secrets.NOTION_DATABASE_ID }}

        run: python -m scraper.main
```

Verify an actual scheduled run and destination readback separately from a
manual trigger. Check a failed run and how to pause the schedule.

## Optional Git publication

A schedule provides no authority to retain feedback, commit it or push.
Keep these steps out of the workflow by default. If the owner explicitly
requests versioned history, verify the permitted sanitized path, retention,
repository, branch and audience. Keep credentials and personal records out.
Review the exact diff and preserve unrelated changes. A local commit needs
no remote write capability. For an authorized push only, use the project's
approved publishing mechanism with minimal write scope in a separate step.
Check the remote revision and reconcile unknown delivery before any retry.
Test no-change and denied-write cases without publishing real data.
