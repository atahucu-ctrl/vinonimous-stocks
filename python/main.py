"""Live race bot for predicted-stocks-week-01 (Python 3.13, stdlib only).

Leveraged-ETF momentum desk on predicted.gg US equities paper markets.
Benchmark dissection (dev board, 29 Dec 2026): rank 4-6 sit at
MPPM(gamma=10) 9.02 / 8.95 / 7.97 with +10..18% raw return banked over the
first three NYSE sessions, 23-548 fills, near-zero drawdown; the visible
pattern at the top is 2x/3x leveraged-ETF baskets (TQQQ/SOXL/SPXL class,
~190% notional ~= 5x effective) with a daily flatten stop. This bot runs
the same family with staged gross so the two remaining sessions compound
without lottery variance:

- Direction from index trend (QQQ/SPY/SMH intraday return vs open, 30m
  slope): risk-on holds TQQQ/SOXL/SPXL/TECL, risk-off flips to the inverse
  3x shelf SQQQ/SOXS/SPXS (long-only, no short borrow, no liquidation leg).
- Staged gross: 0.60x equity notional at the open, scaling to 1.90x as
  trend confirms and session P&L stays positive; gross halves after a
  +6% bank day and flattens+halts on a -3.5% day (MPPM gamma=10 punishes
  the left tail far more than it rewards extra upside).
- Per-order cap 24% of equity (venue 25% rule), per-symbol cap 70%,
  60s rebalance cycle, min trade 2% of equity, overnight gross trimmed
  to 1.20x before the close and re-expanded next session.
- Every race order is tagged client_order_id mf1.<commit8>.<n> with a
  persisted counter (state file), asset_class "stock", time_in_force
  "day", market orders sized by notional (buys) / qty (sells).

Env: CT_API_KEY (required), RACE_COMMIT8 (required, first 8 hex of the
submitted commit), PREDICTED_API_URL (default https://api.predicted.gg),
STATE_FILE (default ./vinonimous-stocks-state.json), DRY_RUN=1 to score
and print targets without sending orders, CYCLES (0 = run until killed).
Prices: Yahoo Finance chart API (1m bars), Stooq fallback; predicted.gg
itself serves no quotes.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

USER_AGENT = "vinonimous-stocks-race"
ASSET_CLASS = "stock"
TIME_IN_FORCE = "day"

# index -> (risk-on 3x, risk-off 3x inverse, weight)
SHELVES = {
    "QQQ": ("TQQQ", "SQQQ", 0.34),
    "SMH": ("SOXL", "SOXS", 0.33),
    "SPY": ("SPXL", "SPXS", 0.20),
    "XLK": ("TECL", None, 0.13),
}
GROSS_OPEN = 0.60
GROSS_MAX = 1.90
GROSS_OVERNIGHT = 1.20
PER_ORDER_FRAC = 0.24
PER_SYMBOL_FRAC = 0.70
MIN_TRADE_FRAC = 0.02
DAILY_STOP = -0.035
DAILY_BANK = 0.06
CYCLE_SECONDS = 60


def api_json(base: str, key: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(
        base + path,
        data=data,
        method="POST" if payload is not None else "GET",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "Authorization": f"Bearer {key}",
        },
    )
    with urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def fetch_series(symbol: str) -> list[float]:
    """Today's 1m closes for symbol (Yahoo, then Stooq last price)."""
    url = (
        "https://query1.finance.yahoo.com/v8/finance/chart/"
        f"{quote(symbol)}?interval=1m&range=1d&includePrePost=false"
    )
    try:
        req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
        with urlopen(req, timeout=20) as resp:
            doc = json.loads(resp.read().decode())
        result = doc["chart"]["result"][0]
        closes = result["indicators"]["quote"][0]["close"]
        series = [float(c) for c in closes if c]
        if len(series) >= 2:
            return series
    except Exception:  # noqa: BLE001 - fall through to Stooq
        pass
    url = f"https://stooq.com/q/l/?s={quote(symbol.lower())}.us&f=sd2t2ohlcv&h&e=csv"
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=20) as resp:
        lines = resp.read().decode(errors="replace").strip().splitlines()
    if len(lines) >= 2:
        parts = lines[1].split(",")
        # Symbol,Date,Time,Open,High,Low,Close,Volume
        open_px, close_px = float(parts[3]), float(parts[6])
        if open_px > 0 and close_px > 0:
            return [open_px, close_px]
    raise RuntimeError(f"no price series for {symbol}")


def trend_score(series: list[float]) -> float:
    """Intraday return vs open blended with the last-30m slope."""
    day_ret = series[-1] / series[0] - 1.0
    tail = series[-31:] if len(series) > 31 else series
    slope = tail[-1] / tail[0] - 1.0 if len(tail) >= 2 else 0.0
    return 0.65 * day_ret + 0.35 * slope * 4.0


def load_state(path: Path) -> dict:
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:  # noqa: BLE001
            pass
    return {"counter": 0, "day": "", "day_start_equity": 0.0, "halted_day": ""}


def save_state(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    tmp.replace(path)


def ny_minutes(now: datetime) -> int:
    """Minutes since midnight America/New_York (EST, UTC-5 in late Dec)."""
    return (now.hour - 5) % 24 * 60 + now.minute


def main() -> int:
    base = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
    api_key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if not api_key:
        print("missing CT_API_KEY", file=sys.stderr)
        return 1
    if len(commit8) != 8 or any(c not in "0123456789abcdef" for c in commit8):
        print("RACE_COMMIT8 must be the first 8 hex of the submitted commit", file=sys.stderr)
        return 1
    dry = os.environ.get("DRY_RUN", "") == "1"
    cycles_left = int(os.environ.get("CYCLES", "0") or 0)
    state_path = Path(os.environ.get("STATE_FILE", "./vinonimous-stocks-state.json"))
    state = load_state(state_path)

    while True:
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")
        try:
            account = api_json(base, api_key, "/v1/account")
            equity = float(account.get("equity") or 0.0)
            if not math.isfinite(equity) or equity <= 0:
                raise RuntimeError("equity unavailable")
            pos_doc = api_json(base, api_key, "/v1/positions")
            positions = {}
            if isinstance(pos_doc, dict):
                items = pos_doc.get("items") or pos_doc.get("positions") or []
            else:
                items = pos_doc
            for item in items or []:
                positions[str(item["symbol"])] = {
                    "qty": float(item.get("qty") or 0.0),
                    "mark": float(item["mark_price"]) if item.get("mark_price") else None,
                }

            if state["day"] != today:
                state.update(day=today, day_start_equity=equity)
                save_state(state_path, state)
            day_ret = equity / state["day_start_equity"] - 1.0 if state["day_start_equity"] else 0.0

            scores = {}
            prices = {}
            for index in SHELVES:
                series = fetch_series(index)
                scores[index] = trend_score(series)
                prices[index] = series[-1]
            risk_on = sum(scores[i] * SHELVES[i][2] for i in SHELVES) >= 0

            minutes = ny_minutes(now)
            in_session = 9 * 60 + 30 <= minutes < 16 * 60
            late = minutes >= 15 * 60 + 45
            if state.get("halted_day") == today or day_ret <= DAILY_STOP:
                gross = 0.0
                if day_ret <= DAILY_STOP:
                    state["halted_day"] = today
                    save_state(state_path, state)
            elif late:
                gross = GROSS_OVERNIGHT
            else:
                confirm = min(1.0, abs(sum(scores.values())) / 0.01) if scores else 0.0
                gross = GROSS_OPEN + (GROSS_MAX - GROSS_OPEN) * confirm
                if day_ret >= DAILY_BANK:
                    gross = min(gross, GROSS_MAX / 2)
                if day_ret < 0:
                    gross = min(gross, 1.0)

            targets: dict[str, float] = {}
            for index, (on_sym, off_sym, weight) in SHELVES.items():
                sym = on_sym if risk_on else off_sym
                if sym:
                    targets[sym] = targets.get(sym, 0.0) + equity * gross * weight
            cap = equity * PER_SYMBOL_FRAC
            targets = {s: min(v, cap) for s, v in targets.items()}

            print(
                f"[{now.isoformat()}] equity={equity:.2f} day_ret={day_ret:+.4f} "
                f"risk_on={risk_on} gross={gross:.2f} in_session={in_session} "
                f"scores={ {k: round(v, 5) for k, v in scores.items()} } "
                f"targets={ {k: round(v) for k, v in targets.items()} }",
                flush=True,
            )

            if in_session or gross == 0.0:
                symbols = set(targets) | set(positions)
                for sym in sorted(symbols):
                    pos = positions.get(sym, {"qty": 0.0, "mark": None})
                    price = pos["mark"]
                    if not price:
                        try:
                            price = fetch_series(sym)[-1]
                        except Exception:  # noqa: BLE001
                            continue
                    current = pos["qty"] * price
                    delta = targets.get(sym, 0.0) - current
                    if abs(delta) < equity * MIN_TRADE_FRAC:
                        continue
                    delta = max(-equity * PER_ORDER_FRAC, min(equity * PER_ORDER_FRAC, delta))
                    state["counter"] = int(state.get("counter", 0)) + 1
                    tag = f"mf1.{commit8}.{state['counter']}"
                    if delta > 0:
                        order = {
                            "client_order_id": tag,
                            "symbol": sym,
                            "asset_class": ASSET_CLASS,
                            "side": "buy",
                            "type": "market",
                            "notional": f"{delta:.2f}",
                            "time_in_force": TIME_IN_FORCE,
                        }
                        desc = f"buy ${delta:.0f}"
                    else:
                        sell_qty = min(pos["qty"], abs(delta) / price)
                        if sell_qty <= 0:
                            continue
                        order = {
                            "client_order_id": tag,
                            "symbol": sym,
                            "asset_class": ASSET_CLASS,
                            "side": "sell",
                            "type": "market",
                            "qty": f"{sell_qty:.6f}",
                            "time_in_force": TIME_IN_FORCE,
                        }
                        desc = f"sell {sell_qty:.4f}"
                    if dry:
                        print(f"  DRY {desc} {sym} tag={tag}", flush=True)
                        continue
                    save_state(state_path, state)
                    try:
                        accepted = api_json(base, api_key, "/v1/orders", order)
                        oid = (accepted.get("order") or {}).get("id", "?")
                        print(f"  {desc} {sym} tag={tag} order={oid}", flush=True)
                    except HTTPError as exc:
                        print(
                            f"  REJECT {desc} {sym} HTTP {exc.code}: "
                            f"{exc.read().decode(errors='replace')[:300]}",
                            file=sys.stderr,
                            flush=True,
                        )
        except (HTTPError, URLError, RuntimeError, KeyError, ValueError) as exc:
            print(f"cycle error: {exc}", file=sys.stderr, flush=True)

        if cycles_left:
            cycles_left -= 1
            if cycles_left <= 0:
                return 0
        time.sleep(CYCLE_SECONDS)


if __name__ == "__main__":
    raise SystemExit(main())
