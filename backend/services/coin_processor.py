"""Litecoin / Dogecoin payment processing via BlockCypher.

Mirrors services/btc_processor.py for the other UTXO coins we accept
directly to operator-controlled wallets:

- Unique receive address per deposit, derived from the coin's account
  xpub (LITECOIN_XPUB / DOGECOIN_XPUB) when configured, otherwise the
  static receive address (LITECOIN_ADDRESS / DOGECOIN_ADDRESS).
- BlockCypher "tx-confirmation" webhooks registered per address;
  callbacks are authenticated with a per-coin shared secret
  (LITECOIN_WEBHOOK_SECRET / DOGECOIN_WEBHOOK_SECRET, falling back to
  BLOCKCYPHER_WEBHOOK_SECRET) compared in constant time.
- USD pricing from Kraken with a Coinbase fallback.

No third-party custodian or payment processor is involved: buyers send
coin straight to the operator wallet and credits are granted by the
webhook once the payment confirms.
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

from services.btc_processor import (
    _b58check_encode,
    _b58decode,
    _child_pubkey,
    _hash160,
)

logger = logging.getLogger(__name__)

BLOCKCYPHER_BASE = "https://api.blockcypher.com/v1"
ATOMIC_PER_COIN = 100_000_000  # litoshis / dogecoin satoshis

COINS = {
    "litecoin": {
        "symbol": "LTC",
        "chain": "ltc",
        "uri_scheme": "litecoin",
        "env_prefix": "LITECOIN",
        "p2pkh_version": 0x30,
        "xpub_versions": (0x019DA462, 0x0488B21E),
        "kraken_pair": "LTCUSD",
        "coinbase_pair": "LTC-USD",
        "default_min_confirmations": 2,
    },
    "dogecoin": {
        "symbol": "DOGE",
        "chain": "doge",
        "uri_scheme": "dogecoin",
        "env_prefix": "DOGECOIN",
        "p2pkh_version": 0x1E,
        "xpub_versions": (0x02FACAFD, 0x0488B21E),
        "kraken_pair": "XDGUSD",
        "coinbase_pair": "DOGE-USD",
        "default_min_confirmations": 3,
    },
}


class CoinConfigError(RuntimeError):
    """Raised when a coin is not configured (no xpub / address)."""


def coin_config(coin: str) -> dict:
    cfg = COINS.get((coin or "").lower())
    if cfg is None:
        raise CoinConfigError(f"Unsupported coin: {coin}")
    return cfg


def _env(cfg: dict, suffix: str) -> str:
    return os.getenv(f"{cfg['env_prefix']}_{suffix}", "").strip()


def min_confirmations(coin: str) -> int:
    cfg = coin_config(coin)
    try:
        return max(0, int(_env(cfg, "MIN_CONFIRMATIONS")))
    except (TypeError, ValueError):
        return cfg["default_min_confirmations"]


def webhook_secret(coin: str) -> str:
    cfg = coin_config(coin)
    return _env(cfg, "WEBHOOK_SECRET") or os.getenv("BLOCKCYPHER_WEBHOOK_SECRET", "").strip()


def verify_webhook_secret(coin: str, provided: Optional[str]) -> bool:
    expected = webhook_secret(coin)
    if not expected:
        return False
    return hmac.compare_digest(str(provided or ""), expected)


def _derive_address(cfg: dict, xpub: str, index: int) -> str:
    raw = _b58decode(xpub)
    if len(raw) != 82:
        raise CoinConfigError("Invalid extended public key length")
    payload, checksum = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] != checksum:
        raise CoinConfigError("Invalid extended public key checksum")
    version = int.from_bytes(payload[:4], "big")
    if version not in cfg["xpub_versions"]:
        raise CoinConfigError("Unsupported extended public key version")
    chain_code = payload[13:45]
    pubkey = payload[45:78]
    pubkey, chain_code = _child_pubkey(pubkey, chain_code, 0)
    pubkey, chain_code = _child_pubkey(pubkey, chain_code, index)
    return _b58check_encode(bytes([cfg["p2pkh_version"]]) + _hash160(pubkey))


def create_payment_address(coin: str, deposit_id: str) -> str:
    """Unique receive address for a deposit, or the static address."""
    cfg = coin_config(coin)
    xpub = _env(cfg, "XPUB")
    if xpub:
        index = int(hashlib.sha256(deposit_id.encode()).hexdigest()[:8], 16) % 2_000_000_000
        return _derive_address(cfg, xpub, index)
    address = _env(cfg, "ADDRESS")
    if address:
        return address
    raise CoinConfigError(
        f"{cfg['symbol']} payments are not configured "
        f"(set {cfg['env_prefix']}_XPUB or {cfg['env_prefix']}_ADDRESS)"
    )


def payment_uri(coin: str, address: str, amount_coin: Decimal, label: str = "WAH-LAH") -> str:
    cfg = coin_config(coin)
    amount = format(amount_coin.normalize(), "f")
    return f"{cfg['uri_scheme']}:{address}?amount={amount}&label={quote(label)}"


_price_cache: dict = {}


def _parse_price(coin: str, data: dict) -> Optional[Decimal]:
    try:
        result = data.get("result") or {}
        for value in result.values():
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
                rate = _parse_price(coin, resp.json())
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
    token = os.getenv("BLOCKCYPHER_API_TOKEN", "").strip()
    if not token:
        logger.warning("BLOCKCYPHER_API_TOKEN not set; %s webhook not registered", coin)
        return False
    secret = webhook_secret(coin)
    url = callback_url + (f"?secret={quote(secret)}" if secret else "")
    payload = {
        "event": "tx-confirmation",
        "address": address,
        "url": url,
        "confirmations": max(1, min_confirmations(coin)),
    }
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{BLOCKCYPHER_BASE}/{cfg['chain']}/main/hooks",
                params={"token": token},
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
