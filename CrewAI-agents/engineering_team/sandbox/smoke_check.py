"""Quick smoke verification of backend.py + prices.py (backend engineer self-check).

The full test suite is the test engineer's responsibility; this just validates
that all contract signatures work and core rules hold.
"""
import datetime as dt
import time

import backend
from backend import (
    AccountManager,
    InsufficientFundsError,
    InsufficientSharesError,
    UnknownSymbolError,
    get_default_manager,
)
import prices


class FakePriceProvider:
    def __init__(self, prices_map):
        self.prices = dict(prices_map)

    def __call__(self, symbol):
        try:
            return self.prices[symbol.upper()]
        except KeyError:
            raise ValueError(f"Unknown symbol: {symbol!r}")


# --- account creation / duplicates ---
mgr = AccountManager(price_provider=FakePriceProvider({"AAPL": 190.0, "TSLA": 250.0}))
a1 = mgr.create_account("alice")
assert a1.user_id == "alice"
try:
    mgr.create_account("alice")
    raise AssertionError("expected duplicate error")
except ValueError:
    pass
assert mgr.get_account("bob") is None

# --- deposit / withdraw rules ---
a1.deposit(10_000)
assert a1.cash_balance() == 10_000
for bad in (0, -5):
    try:
        a1.deposit(bad)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass

try:
    a1.withdraw(10_000.01)
    raise AssertionError("expected InsufficientFundsError")
except InsufficientFundsError:
    pass
assert a1.cash_balance() == 10_000, "failed withdrawal must not mutate"

# --- buy / sell rules ---
txn = a1.buy("aapl", 5)  # lowercase normalized
assert txn.symbol == "AAPL" and txn.quantity == 5 and txn.price == 190.0
assert txn.amount == -950.0
assert a1.cash_balance() == 9_050

try:
    a1.buy("TSLA", 40)  # costs 10,000 > 9,050
    raise AssertionError("expected InsufficientFundsError")
except InsufficientFundsError:
    pass
assert a1.cash_balance() == 9_050

try:
    a1.buy("MSFT", 1)
    raise AssertionError("expected UnknownSymbolError")
except UnknownSymbolError:
    pass

# --- holdings report ---
rows = a1.holdings()
assert len(rows) == 1 and rows[0].symbol == "AAPL"
assert rows[0].quantity == 5 and rows[0].market_value == 950.0
assert rows[0].avg_cost_basis == 190.0

# --- oversell / sell-all ---
try:
    a1.sell("AAPL", 6)
    raise AssertionError("expected InsufficientSharesError")
except InsufficientSharesError:
    pass
txn = a1.sell("AAPL", 5)
assert txn.amount == 950.0
rows = a1.holdings()
assert rows == [], "sold-out symbols should be excluded from holdings"

# cash is back to 10,000 after round trip at same price
assert a1.cash_balance() == 10_000.0

# --- point-in-time replay ---
t_tsla_buy = None

a1.buy("TSLA", 2)  # cost 500 -> cash 9,500; TSLA 2 held
time.sleep(0.01)
txns = a1.transactions()
assert len(txns) == 4 and [t.kind for t in txns] == ["DEPOSIT", "BUY", "SELL", "BUY"]
t_after_tsla_buy = dt.datetime.fromisoformat(txns[3].timestamp)

time.sleep(0.01)
a1.buy("AAPL", 3)   # cost 570 -> cash 8,930; holdings {TSLA:2, AAPL:3}
assert a1.cash_balance() == 8_930.0

cash_hist, hold_hist = a1.replay_balance_and_holdings(t_after_tsla_buy)
assert cash_hist == 9_500.0, cash_hist
assert hold_hist == {"TSLA": 2.0}, hold_hist

# portfolio as_of that instant uses current (call-time) provider prices:
# TSLA@250 -> 2 * 250 + 9500 = 10,000
pv_hist = a1.portfolio_value(as_of=t_after_tsla_buy)
assert pv_hist == 10_000.0, pv_hist

# current portfolio: cash 8,930 + 2*250 (TSLA) + 3*190 (AAPL) = 8,930+500+570=10,000
assert a1.portfolio_value() == 10_000.0

# transactions as_of filter on this account
hist = a1.transactions(as_of=t_after_tsla_buy)
assert len(hist) == 4 and hist[-1].kind == "BUY" and hist[-1].symbol == "TSLA"

# --- portfolio & PnL with mutable prices ---
provider = FakePriceProvider({"AAPL": 190.0})
mgr2 = AccountManager(price_provider=provider)
acct = mgr2.create_account("u")
acct.deposit(1_000)
acct.buy("AAPL", 5)               # cost 950, cash 50
assert acct.portfolio_value() == 50 + 5 * 190.0     # 1,000
assert acct.profit_loss() == 0.0                     # no price move

provider.prices["AAPL"] = 200.0
assert acct.portfolio_value() == 50 + 5 * 200.0      # 1,050
assert acct.profit_loss() == 50.0                    # gain vs initial deposit
assert acct.net_invested() == 1_000
assert acct.total_deposits() == 1_000

# PnL with withdrawals: PnL = portfolio + withdrawals - deposits
acct2b = mgr2.create_account("w")
acct2b.deposit(1_000)
acct2b.buy("AAPL", 5)      # cash 50, AAPL @ cost 190
provider.prices["AAPL"] = 200.0   # portfolio = 50 + 1000 = 1050
acct2b.withdraw(50)        # cash 0, portfolio 1000
# PnL = 1000 + 50 - 1000 = 50 (gain preserved through withdrawal)
assert acct2b.profit_loss() == 50.0

filtered_txns = acct2b.transactions()
assert len(filtered_txns) == 3 and [t.kind for t in filtered_txns] == ["DEPOSIT", "BUY", "WITHDRAWAL"]

# --- default manager singleton + fixed prices module ---
dm1 = get_default_manager()
dm2 = get_default_manager()
assert dm1 is dm2

# integration with the real fixed-price provider via a fresh manager using defaults
mgr3 = AccountManager()   # defaults to prices.get_share_price
fu = mgr3.create_account("fixed")
fu.deposit(10_000)
fu.buy("AAPL", 5)         # cost 950 at 190.0 from FIXED_PRICES
assert fu.portfolio_value() == 10_000 - 950 + 5 * prices.FIXED_PRICES["AAPL"]
for sym, px in prices.FIXED_PRICES.items():
    assert prices.get_share_price(sym.lower()) == px
try:
    prices.get_share_price("NOPE")
    raise AssertionError("expected ValueError for unknown symbol")
except ValueError:
    pass

print("ALL SMOKE CHECKS PASSED")