"""Vinonimous Momentum: live crypto perp bot for predicted-crypto-week-02.

Strategy (see STRATEGY.md): volatility-adjusted momentum over the ten
Hyperliquid perpetuals listed on predicted.gg. Every cycle the bot scores
each perp on 6h and 24h return divided by realised hourly volatility,
holds the two strongest trends (long if positive, short if the whole board
is negative) at a combined gross target of about 4.2x equity, and guards
each UTC day: flatten and stop for the day below -2.8% day equity, halve
gross after banking +7% in a day, and wind down to flat into the deadline.
MPPM(gamma=10) rewards steady daily splits, so the guards matter as much
as the gross: one liquidation scores the floor.

Orders: market, asset_class="crypto", time_in_force="gtc", every race order
tagged client_order_id="mf1.<commit8>.<n>". Opening tranches are capped at
24% of equity (venue cap is 25%) and at most one tranche per symbol per
cycle, which also respects the venue volume cap aggregation window.

Env: CT_API_KEY, RACE_COMMIT8. Optional: PREDICTED_API_URL,
POLL_INTERVAL_SEC (default 65), GROSS_TARGET (default 4.2), ONCE=1,
STATE_FILE (default bot-state.json beside this file), DRY_RUN=1.
Stdlib only; prices from Hyperliquid's public candle API (no key).
"""
from __future__ import annotations

import json
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

USER_AGENT = "vinonimous-momentum-bot"
COINS = ["ZEC", "BTC", "ETH", "SOL", "HYPE", "XRP", "DOGE", "AAVE", "NEAR", "UNI"]
DEADLINE = datetime(2027, 1, 4, 21, 54, tzinfo=timezone.utc)
WIND_DOWN_START = datetime(2027, 1, 4, 19, 54, tzinfo=timezone.utc)
TRANCHE_FRAC = 0.24
MIN_DELTA_FRAC = 0.03
MAX_SINGLE_FRAC = 3.2
DAY_STOP = -0.028
DAY_BANK = 0.07


def required(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if not val:
        raise RuntimeError(f"missing env {name}")
    return val


def http_json(url: str, payload=None, api_key: str = ""):
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = Request(url, data=data, method="POST" if data else "GET", headers=headers)
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} {url}: {exc.read().decode(errors='replace')[:300]}") from exc


class Bot:
    def __init__(self) -> None:
        self.base = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
        self.api_key = required("CT_API_KEY")
        self.commit8 = required("RACE_COMMIT8").lower()
        if len(self.commit8) != 8 or any(c not in "0123456789abcdef" for c in self.commit8):
            raise RuntimeError("RACE_COMMIT8 must be 8 hex chars of the submitted commit")
        self.gross = float(os.environ.get("GROSS_TARGET", "4.2"))
        self.poll = max(20, int(os.environ.get("POLL_INTERVAL_SEC", "65")))
        self.dry = os.environ.get("DRY_RUN", "") == "1"
        self.state_path = Path(os.environ.get("STATE_FILE", Path(__file__).with_name("bot-state.json")))
        self.state = self._load_state()

    def _load_state(self) -> dict:
        try:
            return json.loads(self.state_path.read_text())
        except Exception:
            return {"seq": int(time.time()), "day": "", "day_start_equity": 0.0, "halted_day": ""}

    def _save_state(self) -> None:
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state))
        tmp.replace(self.state_path)

    def api(self, path: str, payload=None):
        return http_json(self.base + path, payload, self.api_key)

    def candles(self, coin: str) -> list[float]:
        now = int(time.time() * 1000)
        doc = http_json(
            "https://api.hyperliquid.xyz/info",
            {"type": "candleSnapshot",
             "req": {"coin": coin, "interval": "1h",
                     "startTime": now - 72 * 3600 * 1000, "endTime": now}},
        )
        return [float(c["c"]) for c in doc]

    def score(self, closes: list[float]) -> float:
        if len(closes) < 26:
            return 0.0
        rets = [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes))]
        vol = max(statistics.pstdev(rets[-24:]), 0.0005)
        r6 = closes[-1] / closes[-7] - 1.0
        r24 = closes[-1] / closes[-25] - 1.0
        return 0.5 * (r6 / (vol * math.sqrt(6))) + 0.5 * (r24 / (vol * math.sqrt(24)))

    def targets(self, equity: float) -> dict[str, float]:
        """Signed target notional per symbol for this cycle."""
        now = datetime.now(timezone.utc)
        gross = self.gross
        day = now.strftime("%Y-%m-%d")
        if self.state.get("halted_day") == day:
            return {}
        start = float(self.state.get("day_start_equity") or 0.0)
        if start > 0:
            day_ret = equity / start - 1.0
            if day_ret <= DAY_STOP:
                self.state["halted_day"] = day
                self._save_state()
                print(f"day stop {day_ret:.2%}: flatten, halt {day}", flush=True)
                return {}
            if day_ret >= DAY_BANK:
                gross *= 0.5
        if now >= WIND_DOWN_START:
            span = (DEADLINE - WIND_DOWN_START).total_seconds()
            left = max(0.0, (DEADLINE - now).total_seconds())
            gross *= min(1.0, left / span)
        scored = []
        for coin in COINS:
            try:
                closes = self.candles(coin)
            except Exception as exc:  # noqa: BLE001 - one bad feed must not stop the book
                print(f"{coin} candle error: {exc}", file=sys.stderr, flush=True)
                continue
            if closes:
                scored.append((self.score(closes), coin, closes[-1]))
        scored.sort(reverse=True)
        print("scores " + " ".join(f"{c}:{s:+.2f}" for s, c, _ in scored), flush=True)
        picks: list[tuple[float, str]] = []
        if scored and scored[0][0] > 0.25:
            picks = [(s, c) for s, c, _ in scored[:2] if s > 0.25]
            sign = 1.0
        elif scored and scored[-1][0] < -0.25:
            picks = [(abs(s), c) for s, c, _ in scored[-2:] if s < -0.25]
            sign = -1.0
        else:
            return {}
        weights = {c: s * s for s, c in picks}
        total_w = sum(weights.values()) or 1.0
        out: dict[str, float] = {}
        for coin, w in weights.items():
            frac = min(MAX_SINGLE_FRAC, gross * w / total_w)
            out[f"{coin}-PERP.HYPERLIQUID"] = sign * frac * equity
        return out

    def place(self, symbol: str, side: str, notional: float, price: float,
              held_qty: float) -> None:
        self.state["seq"] = int(self.state.get("seq", 0)) + 1
        cid = f"mf1.{self.commit8}.{self.state['seq']}"
        order: dict = {
            "client_order_id": cid,
            "symbol": symbol,
            "asset_class": "crypto",
            "side": side,
            "type": "market",
            "time_in_force": "gtc",
        }
        if side == "buy":
            order["notional"] = f"{notional:.2f}"
        else:
            qty = notional / price if price > 0 else 0.0
            if held_qty > 0:
                qty = min(qty, held_qty)
            order["qty"] = f"{qty:.6f}"
        self._save_state()
        if self.dry:
            print(f"DRY {side} {symbol} ${notional:,.0f} id={cid}", flush=True)
            return
        accepted = self.api("/v1/orders", order)
        got = accepted.get("order", {}) if isinstance(accepted, dict) else {}
        print(f"{side} {symbol} ${notional:,.0f} id={cid} status={got.get('status')} "
              f"filled={got.get('filled_qty')}", flush=True)

    def cycle(self) -> None:
        account = self.api("/v1/account")
        equity = float(account.get("equity") or 0.0)
        if equity <= 0:
            raise RuntimeError("equity unavailable")
        now = datetime.now(timezone.utc)
        day = now.strftime("%Y-%m-%d")
        if self.state.get("day") != day:
            self.state["day"] = day
            self.state["day_start_equity"] = equity
            self._save_state()
        positions = {}
        for item in self.api("/v1/positions").get("items", []):
            positions[str(item["symbol"])] = (
                float(item.get("qty") or 0.0),
                float(item.get("mark_price") or item.get("avg_price") or 0.0),
            )
        targets = self.targets(equity)
        print(f"equity ${equity:,.0f} targets " +
              (" ".join(f"{s} ${v:,.0f}" for s, v in targets.items()) or "flat"), flush=True)
        symbols = sorted(set(targets) | set(positions))
        for symbol in symbols:
            qty, mark = positions.get(symbol, (0.0, 0.0))
            coin = symbol.split("-")[0]
            price = mark
            if price <= 0:
                try:
                    price = self.candles(coin)[-1]
                except Exception:
                    continue
            current = qty * price
            delta = targets.get(symbol, 0.0) - current
            if abs(delta) < MIN_DELTA_FRAC * equity:
                continue
            step = min(abs(delta), TRANCHE_FRAC * equity)
            # Closing/reducing is not size-capped the same way, but keep
            # tranches uniform so one cycle never dumps the whole book.
            if delta > 0:
                self.place(symbol, "buy", step, price, qty)
            else:
                self.place(symbol, "sell", step, price, qty)

    def run(self) -> int:
        once = os.environ.get("ONCE", "") == "1"
        print(f"vinonimous-momentum start commit8={self.commit8} gross={self.gross} "
              f"poll={self.poll}s dry={self.dry}", flush=True)
        while True:
            try:
                self.cycle()
            except Exception as exc:  # noqa: BLE001 - keep racing through transient errors
                print(f"cycle error: {exc}", file=sys.stderr, flush=True)
            if once or datetime.now(timezone.utc) > DEADLINE:
                return 0
            time.sleep(self.poll)


if __name__ == "__main__":
    raise SystemExit(Bot().run())
