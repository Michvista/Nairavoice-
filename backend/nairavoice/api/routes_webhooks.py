"""Webhooks from payment providers.

Flutterwave signs nothing; it sends the secret hash you set in its dashboard
in a verif-hash header. The header is compared in constant time, events are
checked again with Flutterwave's API before any money moves, and every handler
is idempotent because webhooks can arrive more than once.
"""

import hmac
import logging
from typing import Any

from fastapi import APIRouter, Request

from nairavoice.api.deps import BankDep, SettingsDep
from nairavoice.bank.flutterwave import FlutterwaveBank
from nairavoice.errors import Forbidden, NotFound

router = APIRouter(tags=["webhooks"], include_in_schema=False)
log = logging.getLogger("nairavoice.webhooks")


@router.post("/v1/webhooks/flutterwave")
async def flutterwave(request: Request, settings: SettingsDep, bank: BankDep) -> dict[str, str]:
    if not isinstance(bank, FlutterwaveBank):
        raise NotFound()
    expected = settings.flutterwave_webhook_hash or ""
    received = request.headers.get("verif-hash", "")
    if not expected or not hmac.compare_digest(received.encode(), expected.encode()):
        raise Forbidden()
    event: dict[str, Any] = await request.json()
    data = event.get("data") or {}
    match event.get("event"):
        case "transfer.completed":
            outcome = bank.transfer_completed(data)
        case "charge.completed":
            outcome = bank.charge_completed(data)
        case other:
            outcome = f"ignored {other}"
    log.info("flutterwave webhook %s: %s", event.get("event"), outcome)
    # Flutterwave treats anything but 200 as a failure and retries.
    return {"status": "ok"}
