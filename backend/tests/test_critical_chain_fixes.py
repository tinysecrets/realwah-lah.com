"""Mocked-DB regressions for gift-card, settlement, and platform-transfer chains."""
from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services import feature_flags, revenue  # noqa: E402
from services.currency_service import CurrencyService  # noqa: E402
from routes.gift_cards import build_giftcard_router  # noqa: E402


class Result:
    def __init__(self, modified_count=0, inserted_id=None):
        self.modified_count = modified_count
        self.inserted_id = inserted_id


def _matches(doc: dict, query: dict) -> bool:
    for key, expected in query.items():
        if key == "$or":
            if not any(_matches(doc, item) for item in expected):
                return False
            continue
        actual = doc.get(key)
        if isinstance(expected, dict):
            for op, value in expected.items():
                if op == "$gte" and (actual is None or actual < value):
                    return False
                if op == "$ne" and (
                    actual == value or isinstance(actual, list) and value in actual
                ):
                    return False
                if op == "$exists" and ((key in doc) != value):
                    return False
                if op == "$in" and actual not in value:
                    return False
        elif actual != expected:
            return False
    return True


class Cursor:
    def __init__(self, docs):
        self.docs = list(docs)

    def sort(self, *_):
        return self

    def limit(self, _):
        return self

    async def to_list(self, length=None):
        return [dict(doc) for doc in self.docs[:length]]

    def __aiter__(self):
        self._iter = iter(self.docs)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


class Collection:
    def __init__(self):
        self.docs = []

    async def find_one(self, query=None, *_args, **_kwargs):
        return next((dict(d) for d in self.docs if _matches(d, query or {})), None)

    def find(self, query=None, *_args, **_kwargs):
        return Cursor([d for d in self.docs if _matches(d, query or {})])

    async def insert_one(self, doc):
        from bson import ObjectId

        stored = dict(doc)
        stored.setdefault("_id", ObjectId())
        self.docs.append(stored)
        return Result(inserted_id=stored["_id"])

    async def update_one(self, query, update, upsert=False):
        for doc in self.docs:
            if not _matches(doc, query):
                continue
            for key, value in (update.get("$set") or {}).items():
                doc[key] = value
            for key, value in (update.get("$inc") or {}).items():
                doc[key] = (doc.get(key) or 0) + value
            for key, value in (update.get("$push") or {}).items():
                doc.setdefault(key, []).append(value)
            for key, value in (update.get("$addToSet") or {}).items():
                if value not in doc.setdefault(key, []):
                    doc[key].append(value)
            return Result(modified_count=1)
        if upsert:
            doc = {key: value for key, value in query.items() if not key.startswith("$")}
            doc.update(update.get("$set") or {})
            await self.insert_one(doc)
            return Result(modified_count=1)
        return Result()


class DB:
    def __init__(self):
        self.users = Collection()
        self.app_settings = Collection()
        self.revenue_settings = Collection()
        self.revenue_ledger = Collection()
        self.gift_card_redemptions = Collection()
        self.aml_events = Collection()
        self.admin_alerts = Collection()
        self.btc_deposits = Collection()
        self.manual_deposits = Collection()
        self.sugar_token_purchases = Collection()
        self.bonus_credit_grants = Collection()
        self.distribution_settings = Collection()
        self.distribution_tasks = Collection()

    def __getitem__(self, name):
        return getattr(self, name)


@pytest.fixture
def giftcard_client():
    db = DB()
    user = {
        "_id": __import__("bson").ObjectId(),
        "id": "test-user",
        "email": "player@example.com",
        "game_credits": 1000,
        "playthrough_balance": 0,
    }
    db.users.docs.append(user)
    feature_flags._cache.clear()
    feature_flags._cache_at = 0
    revenue._RATE_CACHE.clear()

    async def current_user():
        return user

    async def admin_user():
        return {"email": "admin@example.test"}

    app = FastAPI()
    app.include_router(build_giftcard_router(db, current_user, admin_user), prefix="/api")
    return TestClient(app), db, user


def test_giftcard_catalog_exposes_usd_and_gc_caps(giftcard_client):
    client, _, _ = giftcard_client
    brand = next(
        item for item in client.get("/api/giftcard/catalog").json()["brands"]
        if item["id"] == "amazon"
    )
    assert (brand["min_credits"], brand["max_credits"]) == (500, 50000)
    assert (brand["min_usd"], brand["max_usd"]) == (5, 500)


def test_giftcard_rejects_five_gc_as_less_than_five_usd(giftcard_client):
    client, _, _ = giftcard_client
    response = client.post("/api/giftcard/request", json={
        "brand": "amazon",
        "amount_credits": 5,
        "recipient_email": "player@example.com",
    })
    assert response.status_code == 400
    assert "500 GC ($5)" in response.json()["detail"]


def test_giftcard_redeems_gc_in_usd_and_debits_exact_gc(giftcard_client):
    client, db, user = giftcard_client
    response = client.post("/api/giftcard/request", json={
        "brand": "amazon",
        "amount_credits": 500,
        "recipient_email": "player@example.com",
    })
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["amount_credits"] == 500
    assert result["gross_usd"] == 5
    assert result["amount_usd"] == 4.75
    assert user["game_credits"] == 500
    assert db.revenue_ledger.docs[0]["gross_usd"] == 5


def test_giftcard_playthrough_gate_converts_locked_usd_to_gc(giftcard_client):
    client, _, user = giftcard_client
    user["game_credits"] = 1000
    user["playthrough_balance"] = 500
    response = client.post("/api/giftcard/request", json={
        "brand": "amazon",
        "amount_credits": 600,
        "recipient_email": "player@example.com",
    })
    assert response.status_code == 400
    assert user["game_credits"] == 1000


class RetryBonusCurrency(CurrencyService):
    def __init__(self, db):
        super().__init__(db)
        self.grant_calls = 0
        self.dispatches = []

    async def grant_bonus_credits(self, *args, **kwargs):
        self.grant_calls += 1
        if self.grant_calls == 1:
            return False, "simulated bonus ledger failure", None
        return await super().grant_bonus_credits(*args, **kwargs)

    async def _dispatch_platform_transfer(self, *args, **kwargs):
        self.dispatches.append(args[0])


@pytest.mark.parametrize("rail", ["btc", "manual"])
def test_settlement_retry_reuses_one_purchase_and_honors_bonus_failure(rail):
    from bson import ObjectId

    async def scenario():
        revenue._RATE_CACHE.clear()
        db = DB()
        user_oid = ObjectId()
        user_id = str(user_oid)
        user = {
            "_id": user_oid,
            "email": "settlement@example.com",
            "sugar_tokens": 0,
            "game_credits": 0,
        }
        await db.users.insert_one(user)
        service = RetryBonusCurrency(db)

        if rail == "btc":
            ok, _, deposit_id = await service.create_pending_btc_purchase(
                user_id=user_id,
                user_email=user["email"],
                amount_usd=10,
                btc_address="bc1test",
                btc_satoshis=1000,
                btc_usd_rate=1000,
            )
            assert ok and deposit_id
            complete = lambda: service.complete_btc_purchase(deposit_id, "tx-1")
            deposits = db.btc_deposits
            expected_tokens = 1000
        else:
            ok, _, deposit_id = await service.create_manual_deposit(
                user_id=user_id,
                user_email=user["email"],
                amount_usd=10,
                source="cashapp",
                receipt="receipt-1",
                admin_email="admin@example.com",
                platform="Fire Kirin",
            )
            assert ok and deposit_id
            complete = lambda: service.complete_manual_deposit(deposit_id)
            deposits = db.manual_deposits
            expected_tokens = 880

        first_ok, first_msg = await complete()
        assert not first_ok and "Bonus grant failed" in first_msg
        failed = await deposits.find_one({"id": deposit_id})
        assert failed["settlement_stage"] == "RETRYABLE_FAILURE"
        assert failed.get("status") != "completed"
        assert service.dispatches == []

        second_ok, _ = await complete()
        assert second_ok
        await complete()
        completed_purchases = [
            purchase for purchase in db.sugar_token_purchases.docs
            if purchase["payment_reference"] == deposit_id and purchase["status"] == "completed"
        ]
        assert len(db.sugar_token_purchases.docs) == 1
        assert len(completed_purchases) == 1
        fresh_user = await db.users.find_one({"_id": user_oid})
        assert fresh_user["sugar_tokens"] == expected_tokens
        assert fresh_user["game_credits"] == expected_tokens
        assert service.dispatches == [deposit_id]
        assert len(db.bonus_credit_grants.docs) == 1

    asyncio.run(scenario())

