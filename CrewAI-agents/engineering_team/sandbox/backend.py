"""Trading simulation account management backend.

PnL definition (design decision):
    profit_loss = portfolio_value + cumulative_withdrawals - cumulative_deposits

This equals the gain relative to money the user put into the platform net of
what they took back, and works for repeated deposits/withdrawals. A baseline
of all-cash with no price change yields PnL == 0.

Concurrency: every Account guards its state with a single ``threading.RLock``;
reporting methods also acquire it so reads are safe against concurrent trades.

No third-party packages — stdlib only. Import is side-effect free (a lazy
singleton getter for the default :class:`AccountManager` is defined, but not
constructed).
"""

from __future__ import annotations

import datetime as _dt
import math
import threading
from dataclasses import dataclass
from typing import Callable, Literal, Optional

try:  # pragma: no cover - trivial import shim
    from prices import get_share_price
except ImportError:  # allow running without sibling module (defensive)
    def get_share_price(symbol: str) -> float:  # type: ignore
        raise ValueError(f"No price provider available for {symbol!r}")


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class InsufficientFundsError(Exception):
    """Withdrawal or buy would exceed the available cash balance."""


class InsufficientSharesError(Exception):
    """Sell quantity exceeds the shares currently held for a symbol."""


class UnknownSymbolError(ValueError):
    """The price provider does not know this symbol."""


class AccountLockedError(Exception):
    """Reserved for future use; not required by the spec."""


# ---------------------------------------------------------------------------
# Data containers
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Transaction:
    txn_id: int                            # monotonically increasing per account
    timestamp: str                         # ISO-8601 from datetime.now().isoformat()
    kind: Literal["DEPOSIT", "WITHDRAWAL", "BUY", "SELL"]
    symbol: Optional[str]                  # None for DEPOSIT / WITHDRAWAL
    quantity: Optional[float]              # shares, for BUY/SELL
    price: Optional[float]                 # execution price at time of trade
    amount: float                          # cash effect (+deposit/-withdrawal;
                                           # -cost on BUY, +proceeds on SELL)


@dataclass(frozen=True)
class HoldingRow:
    symbol: str
    quantity: float                        # net shares held (may be 0)
    avg_cost_basis: float                  # weighted average purchase price
    current_price: float                   # from price provider at report time
    market_value: float                    # quantity * current_price


@dataclass
class _Position:
    """Mutable internal position state for one symbol."""
    quantity: float = 0.0
    avg_cost_basis: float = 0.0

    def apply_buy(self, qty: float, price: float) -> None:
        total_qty = self.quantity + qty
        if total_qty > 0:
            # Weighted average cost basis across all purchases so far.
            self.avg_cost_basis = (
                (self.avg_cost_basis * self.quantity + price * qty) / total_qty
            )
        self.quantity = total_qty

    def apply_sell(self, qty: float) -> None:
        self.quantity -= qty


# ---------------------------------------------------------------------------
# Account
# ---------------------------------------------------------------------------

class Account:
    """A single user account on the trading simulation platform.

    All mutating operations are guarded by one ``threading.RLock``. Cash is
    rounded to 2 decimal places at transaction boundaries only, to avoid float
    drift accumulation; quantities remain raw floats.
    """

    def __init__(
        self,
        user_id: str,
        price_provider: Callable[[str], float] = get_share_price,
    ) -> None:
        self.user_id = user_id
        self._price_provider = price_provider
        self._lock = threading.RLock()

        self._transactions: list[Transaction] = []
        self._cash: float = 0.0
        self._positions: dict[str, _Position] = {}
        self._next_txn_id: int = 1

        # Parsed transaction timestamps in chronological order (parallel to
        # self._transactions) for as_of replays.
        self._txn_times: list[_dt.datetime] = []

    # -- helpers ---------------------------------------------------------

    def _price(self, symbol: str) -> float:
        """Resolve the price via the provider, normalizing UnknownSymbolError."""
        sym = symbol.strip().upper()
        if not sym:
            raise ValueError("Symbol must be a non-empty string.")
        try:
            return self._price_provider(sym)
        except UnknownSymbolError:
            raise
        except (ValueError, KeyError) as exc:
            raise UnknownSymbolError(str(exc)) from None

    def _now_iso(self) -> str:
        return _dt.datetime.now().isoformat()

    @staticmethod
    def _validate_positive_amount(amount: float, what: str = "Amount") -> None:
        if not isinstance(amount, (int, float)) or not math.isfinite(amount):
            raise ValueError(f"{what} must be a finite number.")
        if amount <= 0:
            raise ValueError(f"{what} must be positive; got {amount!r}.")

    def _append_txn(
        self,
        kind: str,
        symbol: Optional[str],
        quantity: Optional[float],
        price: Optional[float],
        amount: float,
    ) -> Transaction:
        txn = Transaction(
            txn_id=self._next_txn_id,
            timestamp=self._now_iso(),
            kind=kind,  # type: ignore[arg-type]
            symbol=symbol,
            quantity=quantity,
            price=price,
            amount=round(amount, 2),
        )
        self._transactions.append(txn)
        self._txn_times.append(_dt.datetime.fromisoformat(txn.timestamp))
        return txn

    # -- mutating operations ----------------------------------------------

    def deposit(self, amount: float) -> Transaction:
        """Add funds to the account. Raises ValueError if not positive/finite."""
        with self._lock:
            self._validate_positive_amount(amount, "Deposit amount")
            amount = round(float(amount), 2)
            self._cash = round(self._cash + amount, 2)
            txn = self._append_txn("DEPOSIT", None, None, None, amount)
            return txn

    def withdraw(self, amount: float) -> Transaction:
        """Remove funds; raises InsufficientFundsError if it exceeds the balance."""
        with self._lock:
            self._validate_positive_amount(amount, "Withdrawal amount")
            amount = round(float(amount), 2)
            if amount > self._cash:
                raise InsufficientFundsError(
                    f"Cannot withdraw {amount:.2f}: insufficient funds "
                    f"(balance {self._cash:.2f})."
                )
            self._cash = round(self._cash - amount, 2)
            txn = self._append_txn("WITHDRAWAL", None, None, None, -amount)
            return txn

    def buy(self, symbol: str, quantity: float) -> Transaction:
        """Buy shares at the current provider price.

        Raises InsufficientFundsError if unaffordable and ValueError /
        UnknownSymbolError for bad quantities or unknown symbols. No state is
        mutated when an error is raised.
        """
        with self._lock:
            price = self._price(symbol)  # validate symbol BEFORE any mutation
            self._validate_positive_amount(quantity, "Quantity")
            quantity = float(quantity)
            cost = round(price * quantity, 2)
            if cost > self._cash:
                raise InsufficientFundsError(
                    f"Cannot buy {quantity} of {symbol}: costs {cost:.2f}, "
                    f"available cash {self._cash:.2f}."
                )
            self._cash = round(self._cash - cost, 2)
            pos = self._positions.setdefault(symbol.strip().upper(), _Position())
            pos.apply_buy(quantity, price)
            txn = self._append_txn("BUY", symbol.strip().upper(), quantity, price, -cost)
            return txn

    def sell(self, symbol: str, quantity: float) -> Transaction:
        """Sell shares at the current provider price.

        Raises InsufficientSharesError if the user does not hold enough shares.
        No state is mutated when an error is raised.
        """
        with self._lock:
            sym = symbol.strip().upper()
            # Resolve price first so unknown-symbol errors precede share checks,
            # but keep everything inside the lock; no mutation on failure.
            price = self._price(sym)
            self._validate_positive_amount(quantity, "Quantity")
            quantity = float(quantity)

            pos = self._positions.get(sym)
            held = pos.quantity if pos is not None else 0.0
            # Tiny epsilon so that floating-point dust (e.g. selling the full
            # position after a fractional buy/sell round trip) doesn't block a
            # legitimate sell-everything order.
            eps = 1e-9
            if quantity > held + eps:
                raise InsufficientSharesError(
                    f"Cannot sell {quantity} of {sym}: only {max(held, 0.0):g} held."
                )

            proceeds = round(price * quantity, 2)
            self._cash = round(self._cash + proceeds, 2)
            if pos is not None:
                pos.apply_sell(quantity)
                # Clamp tiny negative dust from float arithmetic to exactly 0.
                if abs(pos.quantity) < eps:
                    pos.quantity = 0.0
            txn = self._append_txn("SELL", sym, quantity, price, proceeds)
            return txn

    # -- point-in-time replay ---------------------------------------------

    def replay_balance_and_holdings(
        self, as_of: _dt.datetime
    ) -> tuple[float, dict[str, float]]:
        """Replay history up to and including *as_of*.

        Single source of truth for historical reconstruction. Returns the cash
        balance and a symbol -> quantity mapping (zero-quantity entries are
        omitted). Only transaction amounts affect cash; trades do not use
        historical prices here because trade cash effects are already recorded
        on each Transaction.amount.
        """
        if as_of.tzinfo is not None:
            as_of = as_of.astimezone().replace(tzinfo=None)
        cash = 0.0
        holdings: dict[str, float] = {}
        for txn, ts in zip(self._transactions, self._txn_times):
            if ts > as_of:
                break
            if txn.kind == "DEPOSIT":
                cash += txn.amount
            elif txn.kind == "WITHDRAWAL":
                cash -= -txn.amount  # amount is negative for withdrawals
            elif txn.kind == "BUY":
                holdings[txn.symbol or ""] = holdings.get(txn.symbol or "", 0.0) + (
                    txn.quantity or 0.0
                )
                cash += txn.amount  # negative cost
            elif txn.kind == "SELL":
                holdings[txn.symbol or ""] = holdings.get(txn.symbol or "", 0.0) - (
                    txn.quantity or 0.0
                )
                cash += txn.amount  # positive proceeds
        return round(cash, 2), {s: q for s, q in holdings.items() if abs(q) > 1e-9}

    def _as_of_bounds(self, as_of: Optional[_dt.datetime]) -> int:
        """Number of transactions visible at *as_of* (or all)."""
        if as_of is None:
            return len(self._transactions)
        if as_of.tzinfo is not None:
            as_of = as_of.astimezone().replace(tzinfo=None)
        n = 0
        for ts in self._txn_times:
            if ts <= as_of:
                n += 1
            else:
                break
        return n

    # -- reporting operations ----------------------------------------------

    def cash_balance(self) -> float:
        with self._lock:
            return self._cash

    def holdings(self, as_of: Optional[_dt.datetime] = None) -> list[HoldingRow]:
        """Report holdings at *as_of* (or now).

        For historical rows, ``current_price`` / ``market_value`` use the price
        provider's value at call time — historical prices are not stored.
        Symbols whose net quantity has returned to zero are excluded from the
        report. Average cost basis is computed over purchases only.
        """
        with self._lock:
            n = self._as_of_bounds(as_of)
            cash, quantities = self.replay_balance_and_holdings(
                as_of if as_of is not None else _dt.datetime.max
            )

            # Average cost basis per symbol from BUY transactions only.
            cost_state: dict[str, list[float]] = {}  # symbol -> [total_qty, total_cost]
            for txn in self._transactions[:n]:
                if txn.kind == "BUY" and txn.symbol is not None:
                    st = cost_state.setdefault(txn.symbol, [0.0, 0.0])
                    st[0] += txn.quantity or 0.0
                    st[1] += (txn.price or 0.0) * (txn.quantity or 0.0)

            rows: list[HoldingRow] = []
            for sym in sorted(set(quantities) | {s for s, q in quantities.items() if q != 0}):
                qty = quantities.get(sym, 0.0)
                if abs(qty) <= 1e-9:
                    continue
                total_qty, total_cost = cost_state.get(sym, [qty, 0.0])
                avg_basis = (total_cost / total_qty) if total_qty > 1e-9 else 0.0
                price = self._price_provider(sym)
                rows.append(
                    HoldingRow(
                        symbol=sym,
                        quantity=round(qty, 6),
                        avg_cost_basis=round(avg_basis, 4),
                        current_price=price,
                        market_value=round(qty * price, 2),
                    )
                )
            return rows

    def portfolio_value(self, as_of: Optional[_dt.datetime] = None) -> float:
        """cash(as_of) + sum(quantity * current provider price)."""
        with self._lock:
            if as_of is None:
                total = self._cash
                for sym, pos in self._positions.items():
                    if abs(pos.quantity) > 1e-9:
                        total += pos.quantity * self._price(sym)
                return round(total, 2)
            _, quantities = self.replay_balance_and_holdings(as_of)
            # Cash as of the same instant:
            cash_hist, _ = (0.0, {})
            cash_hist = 0.0
            for txn in self._transactions[: self._as_of_bounds(as_of)]:
                cash_hist += txn.amount
            total = cash_hist
            for sym, qty in quantities.items():
                if abs(qty) > 1e-9:
                    total += qty * self._price(sym)
            return round(total, 2)

    def transactions(self, as_of: Optional[_dt.datetime] = None) -> list[Transaction]:
        """Chronological transaction list, optionally filtered by *as_of*."""
        with self._lock:
            n = len(self._transactions) if as_of is None else self._as_of_bounds(as_of)
            return list(self._transactions[:n])

    def total_deposits(self, as_of: Optional[_dt.datetime] = None) -> float:
        """Sum of DEPOSIT transaction amounts (up to *as_of* if given)."""
        with self._lock:
            n = len(self._transactions) if as_of is None else self._as_of_bounds(as_of)
            return round(
                sum(t.amount for t in self._transactions[:n] if t.kind == "DEPOSIT"), 2
            )

    def total_withdrawals(self, as_of: Optional[_dt.datetime] = None) -> float:
        """Sum of withdrawn amounts (positive) up to *as_of* if given."""
        with self._lock:
            n = len(self._transactions) if as_of is None else self._as_of_bounds(as_of)
            return round(
                sum(-t.amount for t in self._transactions[:n] if t.kind == "WITHDRAWAL"), 2
            )

    def net_invested(self, as_of: Optional[_dt.datetime] = None) -> float:
        """Cumulative deposits minus cumulative withdrawals — baseline capital."""
        return round(self.total_deposits(as_of) - self.total_withdrawals(as_of), 2)

    def profit_loss(self, as_of: Optional[_dt.datetime] = None) -> float:
        """PnL = portfolio_value + cumulative_withdrawals − cumulative_deposits.

        Value of everything the platform has ever received from the user, minus
        what's been returned — i.e., gain relative to money actually put in and
        kept on the platform net of take-backs.
        """
        with self._lock:
            return round(
                self.portfolio_value(as_of)
                + self.total_withdrawals(as_of)
                - self.total_deposits(as_of),
                2,
            )

    def __repr__(self) -> str:  # pragma: no cover - convenience only
        return f"Account(user_id={self.user_id!r}, cash={self._cash:.2f})"


# ---------------------------------------------------------------------------
# AccountManager + default singleton
# ---------------------------------------------------------------------------

class AccountManager:
    """Registry of user accounts."""

    def __init__(
        self,
        price_provider: Callable[[str], float] = get_share_price,
    ) -> None:
        self._price_provider = price_provider
        self._lock = threading.RLock()
        self._accounts: dict[str, Account] = {}

    def create_account(self, user_id: str) -> Account:
        """Create a new account; raises ValueError on duplicate *user_id*."""
        key = user_id.strip() if isinstance(user_id, str) else user_id
        if not isinstance(key, str) or not key:
            raise ValueError("user_id must be a non-empty string.")
        with self._lock:
            if key in self._accounts:
                raise ValueError(f"Account already exists for user {key!r}.")
            acct = Account(key, price_provider=self._price_provider)
            self._accounts[key] = acct
            return acct

    def get_account(self, user_id: str) -> Optional[Account]:
        """Return the account for *user_id*, or None if not found."""
        key = user_id.strip() if isinstance(user_id, str) else user_id
        with self._lock:
            return self._accounts.get(key)


_default_manager: Optional[AccountManager] = None
_default_manager_lock = threading.Lock()


def get_default_manager() -> AccountManager:
    """Lazily-initialized default :class:`AccountManager` (double-checked locking)."""
    global _default_manager
    if _default_manager is None:
        with _default_manager_lock:
            if _default_manager is None:
                _default_manager = AccountManager()
    return _default_manager