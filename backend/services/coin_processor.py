"""Litecoin / Dogecoin payment processing via BlockCypher.

Mirrors services/btc_processor.py for the other UTXO coins accepted
directly to operator-controlled wallets:

- Unique receive address per deposit, derived through a BlockCypher HD
  wallet (LITECOIN_HD_WALLET / DOGECOIN_HD_WALLET, created from
  LITECOIN_XPUB / DOGECOIN_XPUB when needed), otherwise the static
  receive address (LITECOIN_STATIC_ADDRESS / DOGECOIN_STATIC_ADDRESS).
- BlockCypher "tx-confirmation" webhooks per address; callbacks carry
  the same HMAC-SHA256 signature scheme as BTC, keyed by
  BLOCKCYPHER_TOKEN (see verify_webhook_signature).
- USD pricing from Kraken with a Coinbase fallback.

No custodian or payment processor is involved: buyers send coin
straight to the operator wallet and the webhook credits the deposit
once the payment confirms. USDT is intentionally not handled here.
"""
import hashlib
import hmac
import logging
import os
import time
from decimal import Decimal, ROUND_UP
from typing import Optional
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

BLOCKCYPHER_BASE = "https://api.blockcypher.com/v1"
ATOMIC_PER_COIN = 100_000_000  # litoshis / dogecoin satoshis

COINS = {
    "litecoin": {
        "symbol": "LTC",
        "chain": "ltc",
        "uri_scheme": "litecoin",
        "env_prefix": "LITECOIN",
        "default_wallet": "wah_lah_ltc_deposits",
        "kraken_pair": "LTCUSD",
        "coinbase_pair": "LTC-USD",
        "default_min_confirmations": 2,
    },
    "dogecoin": {
        "symbol": "DOGE",
        "chain": "doge",
        "uri_scheme": "dogecoin",
        "env_prefix": "DOGECOIN",
        "default_wallet": "wah_lah_doge_deposits",
        "kraken_pair": "XDGUSD",
        "coinbase_pair": "DOGE-USD",
        "default_min_confirmations": 3,
    },
}


class CoinConfigError(RuntimeError):
    """Raised when a coin is not configured (no wallet / address)."""


def coin_config(coin: str) -> dict:
    cfg = COINS.get((coin or "").lower())
    if cfg is None:
        raise CoinConfigError(f"Unsupported coin: {coin}")
    return cfg


def _env(cfg: dict, suffix: str) -> str:
    return os.getenv(f"{cfg['env_prefix']}_{suffix}", "").strip()


def _token() -> str:
    return os.getenv("BLOCKCYPHER_TOKEN", "").strip()


def min_confirmations(coin: str) -> int:
    cfg = coin_config(coin)
    try:
        return max(0, int(_env(cfg, "MIN_CONFIRMATIONS")))
    except (TypeError, ValueError):
        return cfg["default_min_confirmations"]


def verify_webhook_signature(body: bytes, event_token: Optional[str] = None, sec_token: Optional[str] = None) -> bool:
    """Verify BlockCypher's HMAC-SHA256 signature (same as BTC)."""
    token = _token()
    if not token or not (event_token or sec_token):
        return False
    expected = hmac.new(token.encode(), body, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, (t or "").strip().lower()) for t in (event_token, sec_token) if t)


async def _ensure_hd_wallet(client: httpx.AsyncClient, cfg: dict, wallet: str) -> None:
    xpub = _env(cfg, "XPUB")
    if not xpub:
        return
    resp = await client.post(
        f"{BLOCKCYPHER_BASE}/{cfg['chain']}/main/wallets/hd",
        params={"token": _token()},
        json={"name": wallet, "extended_public_key": xpub},
    )
    # 409 = wallet already exists, which is the normal case after setup.
    if resp.status_code not in (200, 201, 409):
        logger.warning(
            "BlockCypher %s HD wallet create returned %s: %s",
            cfg["chain"], resp.status_code, resp.text[:200],
        )


async def create_payment_address(coin: str, deposit_id: str) -> str:
    """Unique receive address for a deposit, or the static address."""
    cfg = coin_config(coin)
    static = _env(cfg, "STATIC_ADDRESS") or _env(cfg, "ADDRESS")
    wallet = _env(cfg, "HD_WALLET") or cfg["default_wallet"]
    if _token() and (_env(cfg, "XPUB") or _env(cfg, "HD_WALLET")):
        async with httpx.AsyncClient(timeout=20) as client:
            await _ensure_hd_wallet(client, cfg, wallet)
            resp = await client.post(
                f"{BLOCKCYPHER_BASE}/{cfg['chain']}/main/wallets/hd/{wallet}/addresses/derive",
                params={"token": _token()},
            )
            resp.raise_for_status()
            chains = resp.json().get("chains") or []
            for chain in chains:
                addresses = chain.get("chain_addresses") or []
                if addresses and addresses[0].get("address"):
                    return addresses[0]["address"]
        raise RuntimeError(f"BlockCypher did not return a {cfg['symbol']} address")
    if static:
        return static
    raise CoinConfigError(
        f"{cfg['symbol']} payments are not configured "
        f"(set {cfg['env_prefix']}_XPUB or {cfg['env_prefix']}_STATIC_ADDRESS)"
    )


def payment_uri(coin: str, address: str, amount_coin: Decimal, label: str = "WAH-LAH") -> str:
    cfg = coin_config(coin)
    amount = format(amount_coin.normalize(), "f")
    return f"{cfg['uri_scheme']}:{address}?amount={amount}&label={quote(label)}"


_price_cache: dict = {}


def _parse_price(data: dict) -> Optional[Decimal]:
    try:
        for value in (data.get("result") or {}).values():
            return Decimal(str(value["c"][0]))
    except Exception:
        pass
    try:
        return Decimal(str(data["data"]["amount"]))
    except Exception:
        return None


async def get_coin_usd_rate(coin: str) -> Decimal:
    cfg = coin_config(coin)
    cached = _price_cache.get(coin)
    if cached and time.time() - cached[0] < 60:
        return cached[1]
    urls = [
        f"https://api.kraken.com/0/public/Ticker?pair={cfg['kraken_pair']}",
        f"https://api.coinbase.com/v2/prices/{cfg['coinbase_pair']}/spot",
    ]
    async with httpx.AsyncClient(timeout=10) as client:
        for url in urls:
            try:
                resp = await client.get(url)
                resp.raise_for_status()
                rate = _parse_price(resp.json())
                if rate and rate > 0:
                    _price_cache[coin] = (time.time(), rate)
                    return rate
            except Exception as exc:
                logger.warning("Price fetch failed for %s via %s: %s", coin, url, exc)
    if cached:
        return cached[1]
    raise RuntimeError(f"Could not fetch {cfg['symbol']}/USD price")


def usd_to_coin(amount_usd: Decimal, rate: Decimal) -> Decimal:
    return (amount_usd / rate).quantize(Decimal("0.00000001"), rounding=ROUND_UP)


async def register_webhook(coin: str, address: str, callback_url: str) -> bool:
    cfg = coin_config(coin)
    if not _token():
        logger.warning("BLOCKCYPHER_TOKEN not set; %s webhook not registered", coin)
        return False
    payload = {
        "event": "tx-confirmation",
        "address": address,
        "url": callback_url,
        "confirmations": max(1, min_confirmations(coin)),
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{BLOCKCYPHER_BASE}/{cfg['chain']}/main/hooks",
                params={"token": _token()},
                json=payload,
            )
            resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Failed to register %s webhook for %s: %s", coin, address, exc)
        return False


def extract_payment(payload: dict, address: str) -> dict:
    """Pull tx hash, confirmations and atomic amount paid to address."""
    total = 0
    for output in payload.get("outputs") or []:
        if address in (output.get("addresses") or []):
            total += int(output.get("value") or 0)
    return {
        "tx_hash": payload.get("hash") or payload.get("tx_hash"),
        "confirmations": int(payload.get("confirmations") or 0),
        "amount_atomic": total,
        "amount_coin": Decimal(total) / Decimal(ATOMIC_PER_COIN),
    }
