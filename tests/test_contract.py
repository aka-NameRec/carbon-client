"""Contract test pinning the client to the running Carbon backend.

Guards against drift between the client's payload shape and the backend's
ProducerMessage contract. Skipped unless a backend is reachable and
``CARBON_CONTRACT_TOKEN`` (a producer token) is set.

Note: this sends one real message with source ``contract-test``; prune it later
with ``carbon-backend index rebuild`` or accept it as harmless test data.
"""

from __future__ import annotations

import asyncio
import os
from uuid import uuid4

import httpx
import pytest

from carbon_client import CarbonClient

BASE_URL = os.environ.get("CARBON_BASE_URL", "http://127.0.0.1:8000")
TOKEN = os.environ.get("CARBON_CONTRACT_TOKEN")


def _backend_ready() -> bool:
    try:
        response = httpx.get(f"{BASE_URL}/api/v1/health/ready", timeout=3.0)
    except httpx.RequestError:
        return False
    return response.status_code == 200


pytestmark = pytest.mark.skipif(
    not TOKEN or not _backend_ready(),
    reason="set CARBON_CONTRACT_TOKEN and run a Carbon backend to exercise this test",
)


def test_send_creates_a_message() -> None:
    stamp = uuid4().hex
    client = CarbonClient(BASE_URL, TOKEN or "")
    result = asyncio.run(
        client.send(
            source="contract-test",
            title=f"Contract test {stamp}",
            body="round-trip check from carbon-client",
            deduplication_key=f"contract-{stamp}",
            tags=["contract"],
        )
    )

    assert result.public_id.startswith("tj")
    assert result.replayed is False

    replay = asyncio.run(
        client.send(
            source="contract-test",
            title=f"Contract test {stamp}",
            body="round-trip check from carbon-client",
            deduplication_key=f"contract-{stamp}",
            tags=["contract"],
        )
    )
    assert replay.public_id == result.public_id
    assert replay.replayed is True
