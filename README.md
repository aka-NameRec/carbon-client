# Carbon client

Async Python client and CLI for the [Carbon](https://github.com/aka-NameRec/carbon)
notification journal. Producers (`chat-inspector`, `devcats-duty-leave`, …) use this
to register messages instead of calling the Carbon HTTP API directly.

> Carbon is the source of truth for the producer contract. This package only assembles
> the request payload and reports the result; the contract itself is documented in
> Carbon's `docs/`. A contract test pins this client to a running backend.

## Install

```bash
uv add "carbon-client @ git+https://github.com/aka-NameRec/carbon-client.git"
```

## Library

```python
from carbon_client import CarbonClient

client = CarbonClient("http://127.0.0.1:8000", token=os.environ["CARBON_PRODUCER_TOKEN"])
result = await client.send(
    source="chat-inspector",
    title="review me",
    body="# hi\n...markdown...",
    deduplication_key=str(event_id),  # safe to retry on the same key
    tags=["review"],
)
print(result.public_id, result.replayed)
```

- `occurred_at` defaults to now UTC.
- `deduplication_key` makes `send` idempotent: a retry returns the original
  `public_id` with `replayed=True` instead of creating a duplicate.
- Each producer should use its own (ideally source-scoped) token.

## CLI (experimentation)

Body is read from **stdin**; everything else is an option. Connection settings may
come from `CARBON_BASE_URL` / `CARBON_PRODUCER_TOKEN`.

```bash
export CARBON_PRODUCER_TOKEN=...
echo '# Hello from the CLI' | carbon-client send --source manual --title "CLI test" -t cli
```

```text
tjk...-manual-... (replayed=False)
```

## Development

```bash
uv sync
uv run ruff check . && uv run mypy
CARBON_CONTRACT_TOKEN=<producer-token> uv run pytest
```
