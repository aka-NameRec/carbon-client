"""Command-line sender for experimenting with Carbon.

The Markdown body is read from standard input; all other message fields are passed
as options. Connection settings can be supplied via options or environment variables
(`CARBON_BASE_URL`, `CARBON_PRODUCER_TOKEN`).
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime

import typer

from carbon_client.client import DEFAULT_BASE_URL, CarbonClient, CarbonError

app = typer.Typer(add_completion=False, help="Send Carbon notifications from the command line.")


@app.callback()
def _main() -> None:
    """Carbon-client command group."""


@app.command()
def send(
    source: str = typer.Option(..., help="Message source, lowercase [a-z0-9-]{1,32}."),
    title: str = typer.Option(..., help="Message title."),
    occurred_at: str = typer.Option(
        None, "--occurred-at", help="ISO 8601 timestamp; defaults to now UTC."
    ),
    dedup_key: str = typer.Option(
        None, "--dedup-key", help="Idempotency key; safe to retry the same key."
    ),
    tag: list[str] = typer.Option([], "--tag", "-t", help="Tag; repeatable."),
    source_event_id: str = typer.Option(None, help="Producer-side event id."),
    base_url: str = typer.Option(None, envvar="CARBON_BASE_URL", help="Backend base URL."),
    token: str = typer.Option(None, envvar="CARBON_PRODUCER_TOKEN", help="Producer bearer token."),
) -> None:
    """Read a Markdown body from stdin and send it to Carbon."""

    resolved_base = base_url or DEFAULT_BASE_URL
    if not token:
        raise typer.BadParameter(
            "a producer token is required (option --token or env CARBON_PRODUCER_TOKEN)"
        )
    body = sys.stdin.read()
    if not body.strip():
        raise typer.BadParameter("message body is read from stdin and must not be empty")

    occurred = _parse_occurred(occurred_at)
    client = CarbonClient(resolved_base, token)
    try:
        result = asyncio.run(
            client.send(
                source=source,
                title=title,
                body=body,
                occurred_at=occurred,
                deduplication_key=dedup_key,
                tags=list(tag) or None,
                source_event_id=source_event_id,
            )
        )
    except CarbonError as error:
        raise typer.BadParameter(str(error)) from error

    typer.echo(f"{result.public_id} (replayed={result.replayed})")


def _parse_occurred(raw: str | None) -> datetime | None:
    if raw is None:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise typer.BadParameter(f"invalid --occurred-at: {raw}") from error


def main() -> None:
    """Console-script entry point."""

    app()


if __name__ == "__main__":
    main()
