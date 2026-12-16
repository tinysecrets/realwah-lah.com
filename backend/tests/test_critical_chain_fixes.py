"""Mocked-DB regressions for gift-card, settlement, and platform-transfer chains."""
from __future__ import annotations

import asyncio
import os
import sys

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
        elif isinstance(actual, list):
            if expected not in actual:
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
        if isinstance(update, list):
            return Result(modified_count=1 if any(_matches(d, query) for d in self.docs) else 0)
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


def test_giftcard_kyc_threshold_uses_usd_equivalent(giftcard_client):
    client, _, user = giftcard_client
    response = client.post("/api/giftcard/request", json={
        "brand": "amazon",
        "amount_credits": 50000,
        "recipient_email": "player@example.com",
    })
    assert response.status_code == 402
    assert user["game_credits"] == 1000


def test_giftcard_brand_max_uses_credit_conversion(giftcard_client):
    client, _, user = giftcard_client
    response = client.post("/api/giftcard/request", json={
        "brand": "spotify",
        "amount_credits": 10001,
        "recipient_email": "player@example.com",
    })
    assert response.status_code == 400
    assert "10000 GC ($100)" in response.json()["detail"]
    assert user["game_credits"] == 1000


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
            if purchase["deposit_id"] == deposit_id and purchase["status"] == "completed"
        ]
        assert len(db.sugar_token_purchases.docs) == 1
        assert len(completed_purchases) == 1
        fresh_user = await db.users.find_one({"_id": user_oid})
        assert fresh_user["sugar_tokens"] == expected_tokens
        assert fresh_user["game_credits"] == expected_tokens
        assert service.dispatches == [deposit_id]
        assert len(db.bonus_credit_grants.docs) == 1

    asyncio.run(scenario())


def _insert_user(db, game_credits=1000):
    from bson import ObjectId

    user_id = ObjectId()
    user = {
        "_id": user_id,
        "id": str(user_id),
        "email": "transfer@example.com",
        "game_username": "player-one",
        "game_credits": game_credits,
    }
    db.users.docs.append(user)
    return user


def test_manual_transfer_holds_refunds_and_reholds_once():
    from services import self_distributor

    async def scenario():
        db = DB()
        user = _insert_user(db)
        await self_distributor.set_mode(db, "manual")
        await db.btc_deposits.insert_one({
            "id": "manual-dep",
            "user_id": str(user["_id"]),
            "user_email": user["email"],
            "platform": "Fire Kirin",
            "pool_transfer_status": "pending",
        })
        service = CurrencyService(db)
        await service._dispatch_platform_transfer("manual-dep", "tx-2", 500)
        task = await db.distribution_tasks.find_one({"deposit_id": "manual-dep"})
        assert task["status"] == "awaiting_send"
        assert user["game_credits"] == 500

        assert (await self_distributor.mark_failed(db, str(task["_id"]), "admin", "send failed"))[0]
        assert user["game_credits"] == 1000
        assert not (await self_distributor.mark_failed(
            db, str(task["_id"]), "admin", "duplicate fail"
        ))[0]
        assert user["game_credits"] == 1000

        assert (await self_distributor.retry_task(db, str(task["_id"]), "admin"))[0]
        assert user["game_credits"] == 500
        assert (await self_distributor.confirm_sent(db, str(task["_id"]), "admin"))[0]
        assert user["game_credits"] == 500

        second_hold = "cancel-hold"
        assert await self_distributor.hold_local_transfer(
            db, str(user["_id"]), second_hold, 200
        )
        cancel_id = await self_distributor.create_manual_task(
            db, deposit_id="cancel-dep", user_id=str(user["_id"]),
            user_email=user["email"], platform="Fire Kirin",
            recipient_username="player-one", amount_credits=200,
            hold_id=second_hold,
        )
        assert (await self_distributor.cancel_task(db, cancel_id, "admin"))[0]
        assert user["game_credits"] == 500
        assert not (await self_distributor.cancel_task(db, cancel_id, "admin"))[0]
        assert user["game_credits"] == 500

    asyncio.run(scenario())


def test_auto_transfer_failure_is_queued_and_admin_can_retry(monkeypatch):
    import routes.distributor_pool
    from services import self_distributor
    from routes.distributor_admin import build_distributor_admin_router

    async def failed_transfer(*_args, **_kwargs):
        return False, "proxy transfer failed: seat unavailable", {"attempt": 1}

    async def scenario():
        db = DB()
        user = _insert_user(db, game_credits=1000)
        await db.btc_deposits.insert_one({
            "id": "auto-dep",
            "user_id": str(user["_id"]),
            "user_email": user["email"],
            "platform": "Fire Kirin",
            "pool_transfer_status": "pending",
        })
        service = CurrencyService(db)
        monkeypatch.setattr(routes.distributor_pool, "execute_pool_transfer", failed_transfer)
        await service._dispatch_platform_transfer("auto-dep", "tx-3", 500)
        from services.currency_service import _TRANSFER_TASKS
        if _TRANSFER_TASKS:
            await asyncio.gather(*list(_TRANSFER_TASKS))

        deposit = await db.btc_deposits.find_one({"id": "auto-dep"})
        task = await db.distribution_tasks.find_one({"deposit_id": "auto-dep"})
        assert deposit["pool_transfer_status"] == "retry_queued"
        assert task["status"] == "failed"
        assert task["attempts"] == 1
        assert "seat unavailable" in task["error"]
        assert user["game_credits"] == 1000

        async def admin(_request):
            return {"email": "admin@example.com"}

        app = FastAPI()
        app.include_router(build_distributor_admin_router(db, admin), prefix="/api")
        client = TestClient(app)
        listed = client.get("/api/admin/manual-tasks", params={"status": "failed"})
        assert listed.status_code == 200
        assert listed.json()["total"] == 1
        assert listed.json()["tasks"][0]["error"] == task["error"]
        retried = client.post(f"/api/admin/manual-tasks/{task['_id']}/retry")
        assert retried.status_code == 200, retried.text
        assert user["game_credits"] == 500
        assert (await db.distribution_tasks.find_one({"deposit_id": "auto-dep"}))["status"] == "awaiting_send"
        assert (await db.btc_deposits.find_one({"id": "auto-dep"}))["pool_transfer_status"] == "awaiting_manual_send"
        assert (await self_distributor.confirm_sent(
            db, str(task["_id"]), "admin@example.com"
        ))[0]
        assert user["game_credits"] == 500

    asyncio.run(scenario())


def test_failed_no_username_never_holds_local_credits():
    async def scenario():
        db = DB()
        from bson import ObjectId

        user_id = ObjectId()
        await db.users.insert_one({
            "_id": user_id,
            "game_credits": 500,
            "email": "no-name@example.com",
        })
        await db.btc_deposits.insert_one({
            "id": "no-name-dep",
            "user_id": str(user_id),
            "platform": "Fire Kirin",
            "pool_transfer_status": "pending",
        })
        await CurrencyService(db)._dispatch_platform_transfer("no-name-dep", "tx-4", 500)
        deposit = await db.btc_deposits.find_one({"id": "no-name-dep"})
        user = await db.users.find_one({"_id": user_id})
        assert deposit["pool_transfer_status"] == "failed_no_username"
        assert user["game_credits"] == 500
        assert db.distribution_tasks.docs == []

    asyncio.run(scenario())


def test_bonus_grant_is_idempotent_by_source_purchase():
    from bson import ObjectId
    from models.currency_models import BonusGrantType

    async def scenario():
        db = DB()
        user_id = ObjectId()
        await db.users.insert_one({"_id": user_id, "game_credits": 0})
        service = CurrencyService(db)
        for _ in range(2):
            ok, _, _ = await service.grant_bonus_credits(
                str(user_id), "bonus@example.com", 200,
                BonusGrantType.PURCHASE_BONUS,
                source_purchase_id="purchase-1",
            )
            assert ok
        user = await db.users.find_one({"_id": user_id})
        assert user["game_credits"] == 200
        assert len(db.bonus_credit_grants.docs) == 1

    asyncio.run(scenario())

