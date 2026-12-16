"""Free Play: one-time $10 (1,000 credits) for verified players.

Rules: verified-only, $10 deposit gate, idempotent claim,
+20,000 credits playthrough, $25 redemption cap.
Units: users.game_credits is USD; playthrough_balance and
distributor amount_credits are internal credits (100 credits = $1).
"""
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException

from config.currency_config import (
    CREDITS_TO_USD_RATIO,
    FREE_PLAY_AMOUNT_USD,
    FREE_PLAY_CREDITS,
    FREE_PLAY_MIN_DEPOSIT_USD,
    FREE_PLAY_PLAYTHROUGH_CREDITS,
    FREE_PLAY_REDEMPTION_CAP_USD,
    FREE_PLAY_REQUIRES_VERIFIED,
)

_PAID_STATUSES = ["completed", "complete", "paid", "success", "succeeded"]


def _is_verified(user):
    if user.get("age_verified") or user.get("kyc_verified") or user.get("identity_verified"):
        return True
    for key in ("kyc_status", "verification_status"):
        if str(user.get(key) or "").lower() in {"verified", "approved", "completed", "complete"}:
            return True
    return False


async def _total_deposited_usd(db, user):
    user = {**user, "id": str(user.get("_id") or user.get("id"))}
    total = float(user.get("total_deposited_usd") or user.get("total_deposits_usd") or 0)
    if total:
        return total
    # Completed checkouts are the deposit record (amount_usd).
    cursor = db.checkouts.find({
        "user_id": user["id"],
        "$or": [{"status": {"$in": _PAID_STATUSES}}, {"paid_at": {"$exists": True}}],
    })
    async for checkout in cursor:
        total += float(checkout.get("amount_usd") or checkout.get("amount") or 0)
    if total:
        return total
    cursor = db.transactions.find({
        "user_id": user["id"],
        "type": {"$in": ["deposit", "purchase", "coin_purchase", "checkout"]},
        "status": {"$in": _PAID_STATUSES},
    })
    async for txn in cursor:
        total += float(txn.get("amount_usd") or txn.get("amount") or 0)
    return total


def _claim_payload(user, already_claimed):
    return {
        "success": True,
        "already_claimed": already_claimed,
        "amount_usd": FREE_PLAY_AMOUNT_USD,
        "credits": FREE_PLAY_CREDITS,
        "playthrough_credits": FREE_PLAY_PLAYTHROUGH_CREDITS,
        "redemption_cap_usd": FREE_PLAY_REDEMPTION_CAP_USD,
        "game_credits": float(user.get("game_credits") or 0),
        "playthrough_balance": float(user.get("playthrough_balance") or 0),
        "free_play_claimed_at": user.get("free_play_claimed_at"),
    }


async def claim_free_play(db, user):
    user = {**user, "id": str(user.get("_id") or user.get("id"))}
    if user.get("free_play_claimed_at") or user.get("free_play_claim_id"):
        return _claim_payload(user, already_claimed=True)
    if FREE_PLAY_REQUIRES_VERIFIED and not _is_verified(user):
        raise HTTPException(status_code=403, detail="Verification required to claim free play")
    deposited = await _total_deposited_usd(db, user)
    if deposited < FREE_PLAY_MIN_DEPOSIT_USD:
        raise HTTPException(
            status_code=403,
            detail=f"A ${FREE_PLAY_MIN_DEPOSIT_USD:.0f} deposit is required to claim free play",
        )
    now = datetime.now(timezone.utc).isoformat()
    claim_id = str(uuid.uuid4())
    # Atomic idempotent claim: only an unclaimed user matches, so
    # concurrent or retried requests cannot double-grant.
    result = await db.users.update_one(
        {
            "_id": user.get("_id"),
            "$or": [
                {"free_play_claimed_at": {"$exists": False}},
                {"free_play_claimed_at": None},
            ],
        },
        {
            "$inc": {
                "game_credits": FREE_PLAY_AMOUNT_USD,
                "playthrough_balance": FREE_PLAY_PLAYTHROUGH_CREDITS,
            },
            "$set": {
                "free_play_claim_id": claim_id,
                "free_play_claimed_at": now,
                "free_play_amount_usd": FREE_PLAY_AMOUNT_USD,
                "free_play_credits": FREE_PLAY_CREDITS,
                "free_play_playthrough_credits": FREE_PLAY_PLAYTHROUGH_CREDITS,
                "free_play_redemption_cap_usd": FREE_PLAY_REDEMPTION_CAP_USD,
                "free_play_redeemed_usd": 0,
                "free_play_cap_settled": False,
            },
        },
    )
    if result.modified_count == 0:
        fresh = await db.users.find_one({"_id": user.get("_id")}) or user
        return _claim_payload(fresh, already_claimed=True)
    try:
        await db.transactions.insert_one({
            "id": claim_id,
            "user_id": user["id"],
            "type": "free_play",
            "amount_usd": FREE_PLAY_AMOUNT_USD,
            "amount_credits": FREE_PLAY_CREDITS,
            "playthrough_credits": FREE_PLAY_PLAYTHROUGH_CREDITS,
            "redemption_cap_usd": FREE_PLAY_REDEMPTION_CAP_USD,
            "status": "completed",
            "created_at": now,
        })
    except Exception:
        pass  # Grant already applied atomically; ledger is best-effort.
    fresh = await db.users.find_one({"_id": user.get("_id")}) or user
    return _claim_payload(fresh, already_claimed=False)


def redemption_gate(user):
    """Redeemable USD, fixing the playthrough unit mix.

    playthrough_balance is internal credits while game_credits is
    USD, so locked USD is playthrough / CREDITS_PER_DOLLAR (capped
    at the balance), not the raw credit count. Once playthrough is
    cleared, free-play cashout is capped at $25 in total; after the
    cap is settled, normal redemption resumes.
    """
    game_credits = float(user.get("game_credits") or 0)
    playthrough = float(user.get("playthrough_balance") or 0)
    locked = min(game_credits, playthrough / CREDITS_TO_USD_RATIO) if playthrough > 0 else 0
    redeemable = max(0.0, round(game_credits - locked, 2))
    cap_remaining = None
    if user.get("free_play_claimed_at") and playthrough <= 0 and not user.get("free_play_cap_settled"):
        redeemed = float(user.get("free_play_redeemed_usd") or 0)
        cap_remaining = max(0.0, round(FREE_PLAY_REDEMPTION_CAP_USD - redeemed, 2))
        redeemable = min(redeemable, cap_remaining)
    return {
        "game_credits": game_credits,
        "playthrough_balance": playthrough,
        "locked_usd": round(locked, 2),
        "redeemable_usd": redeemable,
        "free_play_cap_remaining_usd": cap_remaining,
    }
