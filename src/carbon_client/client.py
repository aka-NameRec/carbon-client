"""Async client that registers producer messages with a Carbon backend."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
MESSAGES_PATH = "/api/v1/messages"


@dataclass(frozen=True, slots=True)
class SendResult:
    """Outcome of a send attempt."""

    public_id: str
    replayed: bool


class CarbonError(RuntimeError):
    """Raised when Carbon rejects the message or the request fails."""


class CarbonClient:
    """Post producer messages to a Carbon backend over HTTP.

    The backend is the source of truth for the producer contract; this client only
    assembles the request payload and reports the result. Retries are safe when a
    stable ``deduplication_key`` is supplied, because the backend deduplicates.
    """

    def __init__(self, base_url: str, token: str, *, timeout: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._token = token
        self._timeout = timeout

    async def send(
        self,
        *,
        source: str,
        title: str,
        body: str,
        occurred_at: datetime | None = None,
        deduplication_key: str | None = None,
        tags: list[str] | None = None,
        source_event_id: str | None = None,
    ) -> SendResult:
        """Register one message and return its public id.

        Raises :class:`CarbonError` on transport failure or a non-success response.
        """

        moment = (occurred_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
        payload: dict[str, object] = {
            "source": source,
            "title": title,
            "body": body,
            "occurred_at": _iso(moment),
        }
        if deduplication_key is not None:
            payload["deduplication_key"] = deduplication_key
        if tags:
            payload["tags"] = tags
        if source_event_id is not None:
            payload["source_event_id"] = source_event_id

        headers = {"Authorization": f"Bearer {self._token}"}
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as http:
                response = await http.post(
                    f"{self._base_url}{MESSAGES_PATH}", json=payload, headers=headers
                )
        except httpx.RequestError as error:
            raise CarbonError(f"transport error contacting Carbon: {error}") from error

        if response.status_code == httpx.codes.CREATED:
            return SendResult(_public_id(response), replayed=False)
        if response.status_code == httpx.codes.OK:
            return SendResult(_public_id(response), replayed=True)
        raise CarbonError(f"Carbon returned {response.status_code}: {response.text}")


def _iso(moment: datetime) -> str:
    """Render a timezone-aware datetime as an ISO 8601 UTC string with a Z suffix."""

    return moment.isoformat().replace("+00:00", "Z")


def _public_id(response: httpx.Response) -> str:
    body = response.json()
    value = body.get("public_id")
    if not isinstance(value, str):
        raise CarbonError(f"Carbon response missing public_id: {body!r}")
    return value
