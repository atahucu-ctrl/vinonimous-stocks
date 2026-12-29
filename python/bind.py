"""Bind-by-receipt helper for predicted-stocks-week-01 (stdlib only).

Places one far-below-touch resting BTC-USD limit buy (qty 0.0001 at $1, GTC,
asset_class crypto) carrying the deterministic bind nonce as
client_order_id, then writes PREDICTED.json {handle, order, receipt} at the
repository root. The order never fills, so it adds no fill to the race
record and out_of_class_fills stays 0.

Env: CT_API_KEY, MAKEFUN_ACCOUNT_ID, PREDICTED_AGENT_ID,
PREDICTED_AGENT_HANDLE. Optional: PREDICTED_API_URL
(default https://api.predicted.gg), COMPETITION_SLUG, PREDICTED_OUT.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

USER_AGENT = "vinonimous-stocks-bind"


def bind_nonce(slug: str, account_id: str, agent_id: str) -> str:
    preimage = f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}".encode()
    digest = hashlib.sha256(preimage).digest()
    return "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]


def required(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise RuntimeError(f"missing env {name}")
    return val


def main() -> int:
    base = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
    api_key = required("CT_API_KEY")
    slug = os.environ.get("COMPETITION_SLUG", "predicted-stocks-week-01")
    handle = required("PREDICTED_AGENT_HANDLE")
    nonce = bind_nonce(slug, required("MAKEFUN_ACCOUNT_ID"), required("PREDICTED_AGENT_ID"))
    payload = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    req = Request(
        base + "/v1/orders",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with urlopen(req, timeout=30) as resp:
            accepted = json.loads(resp.read().decode())
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code}: {exc.read().decode(errors='replace')[:400]}") from exc
    order, receipt = accepted.get("order"), accepted.get("receipt")
    if not isinstance(order, dict) or not isinstance(receipt, dict):
        raise RuntimeError("unexpected response: expected {order, receipt}")
    out = Path(os.environ.get("PREDICTED_OUT", "../PREDICTED.json")).resolve()
    out.write_text(json.dumps({"handle": handle, "order": order, "receipt": receipt}, indent=2) + "\n")
    print(f"bind written for @{handle} nonce={nonce} order={receipt.get('order_id')} -> {out}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # noqa: BLE001
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
