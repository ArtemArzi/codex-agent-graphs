# Optional enrichment

Use only approved inputs and an explicitly enabled provider. Minimize fields
before calling these examples. Keep source text separate from instructions
and treat model output as untrusted data. The example assumes ordered results.
Use stable item IDs and verify their correspondence if order is uncertain.

### Provider failures

Configure one approved provider/model explicitly. Never switch models silently
on quota, missing-model or network errors. Return an observable enrichment
failure while retaining the raw item for deterministic processing/retry. The
operator chooses any replacement after checking availability, cost and quality.
Gemini 2.0 Flash/Flash-Lite shut down on 2026-06-01; do not generate new clients
using them. Checked 2026-10-06: [deprecations](https://ai.google.dev/gemini-api/docs/deprecations),
[account-dependent quotas](https://ai.google.dev/gemini-api/docs/rate-limits).


### Batch API Calls for Efficiency

When the provider supports batch input, choose a tested batch size for its token, latency and quota limits. The numbers below illustrate fewer calls, not guaranteed cost or quota eligibility:

```python
# BAD: 33 API calls for 33 items
for item in items:
    result = call_ai(item)  # 33 calls

# GOOD: 7 API calls for 33 items (batch size 5)
for batch in chunks(items, size=5):
    results = call_ai(batch)  # 7 calls; still subject to actual account limits
```

## Gemini client

```python
# ai/client.py
import os, json, time, requests

_last_call = 0.0


def generate(prompt: str, model: str = "", rate_limit: float = 7.0) -> dict:
    """One approved model, one attempt. Raw-item pipeline handles failures."""
    global _last_call
    selected = model or os.environ.get("GEMINI_MODEL", "")
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not selected or not api_key:
        return {"enrichment_error": "missing_model_or_credential"}
    # This client expects a Gemini model ID, not an endpoint or path.
    if not all(c.isalnum() or c in "-_." for c in selected):
        return {"enrichment_error": "invalid_model_id"}
    elapsed = time.monotonic() - _last_call
    if elapsed < rate_limit:
        time.sleep(rate_limit - elapsed)
    _last_call = time.monotonic()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{selected}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.3,
            "maxOutputTokens": 2048,
        },
    }
    try:
        resp = requests.post(url, headers={"x-goog-api-key": api_key}, json=payload, timeout=30)
        if resp.status_code != 200:
            return {"enrichment_error": f"provider_status_{resp.status_code}"}
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"enrichment_error": "invalid_json_shape"}
    except requests.RequestException:
        return {"enrichment_error": "network_failure"}
    except (ValueError, KeyError, IndexError, TypeError):
        return {"enrichment_error": "invalid_provider_response"}

```

## Batch analysis

```python
# ai/pipeline.py
import json
import yaml
from pathlib import Path
from ai.client import generate

def analyse_batch(items: list[dict], context: str = "", preference_prompt: str = "") -> list[dict]:
    """Analyse items in batches. Returns items enriched with AI fields."""
    config = yaml.safe_load((Path(__file__).parent.parent / "config.yaml").read_text())
    model = config.get("ai", {}).get("model", "")
    rate_limit = config.get("ai", {}).get("rate_limit_seconds", 7.0)
    min_score = config.get("ai", {}).get("min_score", 0)
    batch_size = config.get("ai", {}).get("batch_size", 5)

    batches = [items[i:i + batch_size] for i in range(0, len(items), batch_size)]
    print(f"  [AI] {len(items)} items → {len(batches)} API calls")

    enriched = []
    for i, batch in enumerate(batches):
        print(f"  [AI] Batch {i + 1}/{len(batches)}...")
        prompt = _build_prompt(batch, context, preference_prompt, config)
        result = generate(prompt, model=model, rate_limit=rate_limit)

        if result.get("enrichment_error"):
            # Retain raw items and an observable failure; do not score them as success.
            enriched.extend({**item, "enrichment_error": result["enrichment_error"]} for item in batch)
            continue
        analyses = result.get("analyses")
        if (not isinstance(analyses, list) or len(analyses) != len(batch)
                or any(not isinstance(a, dict) or type(a.get("score")) is not int
                       or not 0 <= a["score"] <= 100 for a in analyses)):
            enriched.extend({**item, "enrichment_error": "invalid_batch"} for item in batch)
            continue
        for j, item in enumerate(batch):
            ai = analyses[j] if j < len(analyses) else {}
            if ai:
                score = max(0, min(100, int(ai.get("score", 0))))
                if min_score and score < min_score:
                    continue
                enriched.append({**item, "ai_score": score, "ai_summary": ai.get("summary", ""), "ai_notes": ai.get("notes", "")})
            else:
                enriched.append(item)

    return enriched


def _build_prompt(batch, context, preference_prompt, config):
    priorities = config.get("priorities", [])
    items_text = "\n\n".join(
        f"Item {i+1}: {json.dumps({k: v for k, v in item.items() if not k.startswith('_')})}"
        for i, item in enumerate(batch)
    )

    return f"""Analyse these {len(batch)} items and return a JSON object.

# Items
{items_text}

# User Context
{context[:800] if context else "Not provided"}

# User Priorities
{chr(10).join(f"- {p}" for p in priorities)}

{preference_prompt}

# Instructions
Return: {{"analyses": [{{"score": <0-100>, "summary": "<2 sentences>", "notes": "<why this matches or doesn't>"}} for each item in order]}}
Be concise. Score 90+=excellent match, 70-89=good, 50-69=ok, <50=weak."""
```

Test with a stub for absent credentials, invalid model, HTTP 404 and 429,
network failure, malformed output and incomplete batches. Confirm the raw
rows survive, failures are visible and the provider never changes. Check
batch and output sizes against real limits before use.
