"""Append-only in-memory virtual portfolio ledger with a tamper-evident hash chain."""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from datetime import datetime, timezone


def _finite(value, name, *, positive=False):
    if isinstance(value, bool):
        raise ValueError(f"{name} must be finite numeric")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be finite numeric") from exc
    if not math.isfinite(number) or (positive and number <= 0):
        raise ValueError(f"{name} must be finite and {'positive' if positive else 'valid'}")
    return number


def _aware(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp must be timezone-aware ISO-8601")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp timezone is required")
    return parsed.astimezone(timezone.utc).isoformat()


class VirtualPortfolioLedger:
    """Process-local simulation ledger. It has no exchange or brokerage interface."""

    def __init__(self, *, starting_cash, currency, ledger_id=None):
        cash = _finite(starting_cash, "starting_cash", positive=True)
        if not isinstance(currency, str) or not currency.strip():
            raise ValueError("currency is required")
        self.ledger_id = ledger_id or str(uuid.uuid4())
        self.currency = currency.strip()
        self.cash = cash
        self.positions = {}
        self.events = []
        self._idempotency = {}
        self._last_hash = "0" * 64
        self._append({
            "event_type": "opening_balance",
            "cash_delta": cash,
            "currency": self.currency,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def _append(self, event):
        body = {
            "ledger_id": self.ledger_id,
            "sequence": len(self.events) + 1,
            "previous_hash": self._last_hash,
            **event,
        }
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
        digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        record = {**body, "event_hash": digest}
        self.events.append(record)
        self._last_hash = digest
        return dict(record)

    def record_fill(
        self, *, idempotency_key, instrument_id, side, quantity,
        price, fee, timestamp, source_reference="research_simulator",
    ):
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key is required")
        if not isinstance(instrument_id, str) or not instrument_id.strip():
            raise ValueError("instrument_id is required")
        if side not in {"buy", "sell"}:
            raise ValueError("side must be buy or sell")
        qty = _finite(quantity, "quantity", positive=True)
        execution_price = _finite(price, "price", positive=True)
        fee_amount = _finite(fee, "fee")
        if fee_amount < 0:
            raise ValueError("fee must be non-negative")
        stamp = _aware(timestamp)
        if not isinstance(source_reference, str) or not source_reference.strip():
            raise ValueError("source_reference is required")
        notional = qty * execution_price
        if not math.isfinite(notional):
            raise ValueError("fill notional overflowed")
        if fee_amount > notional + 1e-8:
            raise ValueError("simulated fee must not exceed fill notional")
        request_body = {
            "instrument_id": instrument_id,
            "side": side,
            "quantity": qty,
            "price": execution_price,
            "fee": fee_amount,
            "timestamp": stamp,
            "source_reference": source_reference,
        }
        request_hash = hashlib.sha256(json.dumps(
            request_body, sort_keys=True, separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")).hexdigest()
        if idempotency_key in self._idempotency:
            if self._idempotency[idempotency_key] != request_hash:
                raise ValueError("idempotency key reused with a different fill payload")
            return {"status": "duplicate", "ledger_hash": self._last_hash}
        if side == "buy":
            total = notional + fee_amount
            if total > self.cash + 1e-8:
                raise ValueError("insufficient virtual cash for simulated fill")
            self.cash -= total
            self.positions[instrument_id] = self.positions.get(instrument_id, 0.0) + qty
        else:
            current = self.positions.get(instrument_id, 0.0)
            if qty > current + 1e-8:
                raise ValueError("simulated sell exceeds virtual position")
            self.cash += notional - fee_amount
            remaining = current - qty
            if remaining <= 1e-8:
                self.positions.pop(instrument_id, None)
            else:
                self.positions[instrument_id] = remaining
        self._idempotency[idempotency_key] = request_hash
        event = self._append({
            "event_type": "simulated_fill",
            "idempotency_key": idempotency_key,
            "instrument_id": instrument_id,
            "side": side,
            "quantity": qty,
            "price": execution_price,
            "notional": notional,
            "fee": fee_amount,
            "timestamp": stamp,
            "source_reference": source_reference,
            "real_order_submission": False,
        })
        return {"status": "recorded", "event": event, "ledger_hash": self._last_hash}

    def snapshot(self):
        return {
            "ledger_id": self.ledger_id,
            "currency": self.currency,
            "cash": self.cash,
            "positions": dict(self.positions),
            "event_count": len(self.events),
            "ledger_hash": self._last_hash,
            "durability": "process_local_not_persisted",
            "real_order_submission": False,
        }

    def verify_chain(self):
        previous = "0" * 64
        for index, event in enumerate(self.events, 1):
            if event.get("sequence") != index or event.get("previous_hash") != previous:
                return {"status": "INVALID", "event_sequence": index, "reason": "sequence_or_previous_hash_mismatch"}
            body = {key: value for key, value in event.items() if key != "event_hash"}
            encoded = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
            calculated = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
            if calculated != event.get("event_hash"):
                return {"status": "INVALID", "event_sequence": index, "reason": "event_hash_mismatch"}
            previous = calculated
        return {"status": "VALID", "event_count": len(self.events), "ledger_hash": previous}

    def reconcile(self):
        cash = 0.0
        positions = {}
        for event in self.events:
            if event["event_type"] == "opening_balance":
                cash += event["cash_delta"]
            elif event["event_type"] == "simulated_fill":
                notional = event["notional"]
                fee = event["fee"]
                instrument = event["instrument_id"]
                if event["side"] == "buy":
                    cash -= notional + fee
                    positions[instrument] = positions.get(instrument, 0.0) + event["quantity"]
                else:
                    cash += notional - fee
                    positions[instrument] = positions.get(instrument, 0.0) - event["quantity"]
        positions = {key: value for key, value in positions.items() if value > 1e-8}
        matches = abs(cash - self.cash) <= 1e-7 and set(positions) == set(self.positions) and all(
            abs(positions[key] - self.positions[key]) <= 1e-7 for key in positions
        )
        return {
            "status": "RECONCILED" if matches and self.verify_chain()["status"] == "VALID" else "DISCREPANCY",
            "cash_reconciled": abs(cash - self.cash) <= 1e-7,
            "positions_reconciled": set(positions) == set(self.positions) and all(
                abs(positions[key] - self.positions[key]) <= 1e-7 for key in positions
            ),
            "chain": self.verify_chain(),
            "replayed_cash": cash,
            "replayed_positions": positions,
        }


__all__ = ["VirtualPortfolioLedger"]
