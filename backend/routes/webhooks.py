from __future__ import annotations

import logging
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Request

from services import btc_processor, coin_processor
from services.currency_service import CurrencyService

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_webhooks_router(db=None):
    """Return webhook routes mounted under /api/webhooks."""
    router = APIRouter(prefix="/webhooks", tags=["webhooks"])
    currency_service = CurrencyService(db)

    async def _handle_coin_webhook(request: Request, coin: str):
        """Handle BlockCypher notifications for BTC/LTC/DOGE deposits.

        - Verifies the HMAC signature from BlockCypher (same scheme and
          token for every chain).
        - Matches the transaction to a pending deposit by coin address.
        - Credits Sugar Tokens + bonus Game Credits once the coin's
          minimum confirmations are met; complete_btc_purchase is
          idempotent, so duplicate deliveries never double-credit.
        """
        body = await request.body()
        # Header names differ between BlockCypher webhook delivery modes.
        event_token = request.headers.get("X-EventToken", "")
        sec_token = request.headers.get("X-EventToken-Secondary", "")
        if not btc_processor.verify_webhook_signature(body, event_token, sec_token):
            logger.warning("Invalid %s webhook signature", coin)
            raise HTTPException(status_code=401, detail="Invalid signature")
        try:
            payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON")
        if currency_service.db is None:
            raise HTTPException(status_code=503, detail="Database unavailable")
        outputs = payload.get("outputs") or []
        addresses = []
        for output in outputs:
            addresses.extend(output.get("addresses") or [])
        if not addresses:
            return {"status": "ignored", "reason": "no_addresses"}
        deposit = await currency_service.db.btc_deposits.find_one({
            "$or": [
                {"coin_address": {"$in": addresses}},
                {"btc_address": {"$in": addresses}},
            ],
            "status": {"$in": ["pending", "confirming"]},
        })
        if not deposit:
            return {"status": "ignored", "reason": "no_pending_deposit"}
        deposit_coin = (deposit.get("coin") or "bitcoin").lower()
        if deposit_coin != coin:
            return {"status": "ignored", "reason": "coin_mismatch"}
        address = deposit.get("coin_address") or deposit.get("btc_address")
        if coin == "bitcoin":
            min_conf = btc_processor.BTC_MIN_CONFIRMATIONS
            expected_atomic = int(deposit.get("btc_amount_satoshis") or 0)
        else:
            min_conf = coin_processor.min_confirmations(coin)
            expected_atomic = int(
                deposit.get("coin_amount_atomic")
                or deposit.get("btc_amount_satoshis")
                or 0
            )
        total_atomic = 0
        for output in outputs:
            if address in (output.get("addresses") or []):
                total_atomic += int(output.get("value") or 0)
        confirmations = int(payload.get("confirmations") or 0)
        tx_hash = payload.get("hash") or payload.get("tx_hash")
        await currency_service.db.btc_deposits.update_one(
            {"_id": deposit["_id"]},
            {"$set": {
                "last_webhook_at": _now_iso(),
                "last_tx_hash": tx_hash,
                "last_confirmations": confirmations,
                "last_amount_atomic": total_atomic,
            }},
        )
        if expected_atomic and total_atomic < expected_atomic:
            return {"status": "underpaid", "received_atomic": total_atomic, "expected_atomic": expected_atomic}
        if confirmations < min_conf:
            await currency_service.db.btc_deposits.update_one(
                {"_id": deposit["_id"]},
                {"$set": {"status": "confirming", "updated_at": _now_iso()}},
            )
            return {"status": "confirming", "confirmations": confirmations, "required": min_conf}
        result = await currency_service.complete_btc_purchase(
            deposit_id=str(deposit["_id"]),
            tx_hash=tx_hash or "",
            confirmations=confirmations,
        )
        return {"status": "completed", "coin": coin, "result": result}

    @router.post("/bitcoin")
    async def bitcoin_webhook(request: Request):
        return await _handle_coin_webhook(request, "bitcoin")

    @router.post("/litecoin")
    async def litecoin_webhook(request: Request):
        return await _handle_coin_webhook(request, "litecoin")

    @router.post("/dogecoin")
    async def dogecoin_webhook(request: Request):
        return await _handle_coin_webhook(request, "dogecoin")

    return router
