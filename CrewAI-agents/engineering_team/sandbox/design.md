# Design: Trading Simulation Account Management System

*Note: Context7 lookups timed out during preparation; Gradio guidance below is based on documented Gradio 5.x/6.x APIs and uses only surface-stable components/methods to minimize version risk.*

---

## 1. Overview

A single-directory Python project (uv, gradio installed) implementing an account management system for a trading simulation platform:

- Users create accounts, deposit and withdraw funds.
- Users record buying/selling of shares by symbol and quantity.
- Portfolio value, profit/loss vs. initial deposits, holdings at any point in time, and transaction history are all reportable.
- Business rules prevent over-withdrawal, unaffordable purchases, and selling shares not owned.
- Share prices come from an injectable `get_share_price(symbol)` function (test implementation returns fixed prices for AAPL, TSLA, GOOGL).

**Files (all in the same directory):**

| File | Owner | Contents |
|---|---|---|
| `backend.py` | backend_engineer | Core domain logic + price provider injection point |
| `app.py` | frontend_engineer | Gradio UI |
| `prices.py` | backend_engineer | Test/fixed-price implementation of `get_share_price` |
| `test_backend.py` | test_engineer | pytest-style unit tests (runnable via `uv run python -m pytest` or direct runner) |

Only stdlib + gradio are used. Concurrency is handled with `threading.Lock` inside the backend (stdlib only).

---

## 2. Backend Design — assigned to **backend_engineer**

### File: `prices.py`

Test/fixed-price implementation of the external price function, isolated so it can be swapped out.

```python
FIXED_PRICES = {"AAPL": 190.0, "TSLA": 250.0, "GOOGL": 140.0}

def get_share_price(symbol: str) -> float: ...
# Raises ValueError for unknown symbols.
```

### File: `backend.py` — module layout and classes

#### Module-level state containers (plain dataclasses, no persistence required)

```python
@dataclass(frozen=True)
class Transaction:
    txn_id: int            # monotonically increasing per account
    timestamp: str         # ISO-8601, from datetime.datetime.now().isoformat()
    kind: Literal["DEPOSIT", "WITHDRAWAL", "BUY", "SELL"]
    symbol: Optional[str]  # None for DEPOSIT / WITHDRAWAL
    quantity: Optional[float]  # shares, for BUY/SELL
    price: Optional[float]     # execution price at time of trade
    amount: float          # cash effect: +deposit/-withdrawal; -cost on BUY, +proceeds on SELL

@dataclass(frozen=True)
class HoldingRow:
    symbol: str
    quantity: float        # net shares held (may be 0)
    avg_cost_basis: float  # weighted average purchase price
    current_price: float   # from price provider at report time
    market_value: float    # quantity * current_price
```

#### Exceptions

```python
class InsufficientFundsError(Exception): ...       # withdrawal or buy exceeds available cash
class InsufficientSharesError(Exception): ...      # sell quantity exceeds held shares
class UnknownSymbolError(ValueError): ...          # price provider doesn't know the symbol
class AccountLockedError(Exception): ...           # (reserved; not required by spec)
```

#### Class: `Account`

One account per user. All mutating methods are guarded by a single `threading.RLock`. Cash balance is derived from transaction history replay for point-in-time correctness, but cached as `_cash` updated incrementally; holdings via a dict of position dataclasses.

**Constructor / factory**

```python
class Account:
    def __init__(self, user_id: str, price_provider: Callable[[str], float] = get_share_price) -> None: ...
    # price_provider is injected so tests can pass fakes; defaults to prices.get_share_price.
```

**Mutating operations (each appends a Transaction and raises on rule violation)**

```python
def deposit(self, amount: float) -> Transaction: ...
# Raises ValueError if amount <= 0 or not finite.

def withdraw(self, amount: float) -> Transaction: ...
# Raises InsufficientFundsError if amount > current cash balance; ValueError if amount <= 0.

def buy(self, symbol: str, quantity: float) -> Transaction: ...
# price = self._price_provider(symbol) (normalized to upper-case).
# cost = price * quantity; raises InsufficientFundsError if cost > cash balance.
# Raises ValueError/UnknownSymbolError for non-positive quantity or unknown symbol.

def sell(self, symbol: str, quantity: float) -> Transaction: ...
# Raises InsufficientSharesError if quantity > held shares (track per-symbol fractional positions).
```

**Reporting operations (pure reads; accept `as_of` for "at any point in time")**

```python
def cash_balance(self) -> float: ...

def holdings(self, as_of: Optional[datetime] = None) -> list[HoldingRow]: ...
# If as_of is None: current. Otherwise replay transactions up to and including
# that timestamp; current_price for historical rows uses the FIXED price from the
# provider at call time (documented behavior — historical prices are not stored).

def portfolio_value(self, as_of: Optional[datetime] = None) -> float: ...
# cash(as_of) + sum(quantity * current_price); includes zero-quantity cost-basis symbols? No.

def total_deposits(self) -> float: ...        # sum of DEPOSIT amounts (net of withdrawals not counted here)
def net_invested(self) -> float: ...          # cumulative deposits minus cumulative withdrawals — the "initial capital" baseline

def profit_loss(self, as_of: Optional[datetime] = None) -> float: ...
# PnL = portfolio_value(as_of) + total_withdrawals(as_of) - total_deposits(as_of)
# i.e., value of everything the platform has ever received from the user, minus what's been returned.

def transactions(self, as_of: Optional[datetime] = None) -> list[Transaction]: ...
# Chronological; filtered by as_of when provided.

def replay_balance_and_holdings(as_of: datetime) -> tuple[float, dict[str, float]]: ...
# Internal helper used by all as_of reporting; single source of truth for history reconstruction.
```

**Design decision — PnL definition (documented in module docstring):**
`profit_loss = portfolio_value + cumulative_withdrawals − cumulative_deposits`. This equals gain relative to money the user put into the platform net of what they took back, satisfying "profit or loss from the initial deposit" and works for repeated deposits/withdrawals.

#### Class: `AccountManager`

```python
class AccountManager:
    def __init__(self, price_provider: Callable[[str], float] = get_share_price) -> None: ...
    def create_account(self, user_id: str) -> Account: ...   # raises ValueError if duplicate user_id
    def get_account(self, user_id: str) -> Optional[Account]: ...  # returns None if not found
```

A module-level default singleton is provided for the Gradio app:

```python
_default_manager: Optional[AccountManager] = None
def get_default_manager() -> AccountManager: ...   # lazy-init, thread-safe double-checked locking
```

#### Backend engineering notes

- Use `threading.RLock` per account; reporting methods also acquire (read safety against concurrent trades).
- Round cash to 2 decimal places using `round(x, 2)` at transaction boundaries only (avoid float drift accumulation); keep quantities as floats.
- No third-party packages; stdlib + gradio only.
- Module must be import-clean: no I/O or side effects on import except defining the lazy singleton getter.

---

## 3. Frontend Design — assigned to **frontend_engineer**

### File: `app.py`

A single Gradio `Blocks` app with a tab layout. The frontend is a thin view over `AccountManager`; it must never touch cash/holdings math itself — call backend methods and render results.

#### Structure

```python
import gradio as gr
from backend import AccountManager, get_default_manager, InsufficientFundsError, InsufficientSharesError, UnknownSymbolError

def build_ui() -> gr.Blocks: ...
if __name__ == "__main__":
    app = build_ui()
    app.launch(server_name="0.0.0.0", server_port=7860)   # or share=False explicitly
```

Top-level state: a `gr.State` holding the current user_id (str). Session-scoped, so multiple browsers can simulate different users safely within a session.

**Tabs:**

1. **Account** — username textbox (`gr.Textbox`), "Create Account" / "Get Account" buttons, balance display (`gr.Number`, precision=2), status `gr.Textbox`.
2. **Deposit / Withdraw** — amount `gr.Number(minimum=0)`, Deposit and Withdraw buttons.
3. **Trade** — symbol dropdown `gr.Dropdown(choices=["AAPL","TSLA","GOOGL"], value="AAPL")`, quantity `gr.Number(minimum=0, step=1)`… use precision to allow fractional; Buy and Sell buttons. Show current price via a "Get Price" button calling backend provider.
4. **Reports** — Holdings table (`gr.Dataframe`), Portfolio Value + PnL numbers, Transactions table (`gr.Dataframe`, headers: txn_id, timestamp, kind, symbol, quantity, price, amount). Optional datetime textbox for `as_of` (ISO-8601; empty = now) to satisfy "at any point in time".

#### Handler signatures (thin wrappers; catch backend exceptions and return user-friendly messages)

```python
def on_create_or_get(user_id: str) -> tuple[str, float, str]: ...      # (message, balance, gr.update for enabled state)
def on_deposit(user_id: str, amount: float) -> tuple[float, str]: ...
def on_withdraw(user_id: str, amount: float) -> tuple[float, str]: ...
def on_buy(user_id: str, symbol: str, qty: float) -> tuple[float, str]: ...
def on_sell(user_id: str, symbol: str, qty: float) -> tuple[float, str]: ...
def on_refresh_reports(user_id: str, as_of_iso: str) -> tuple[list, list, float, float, str]: ...
# returns (holdings_rows_as_list_of_lists, transaction_rows_as_list_of_lists, portfolio_value, pnl, message)

def on_get_price(symbol: str) -> float: ...
```

Error handling pattern: wrap backend calls in try/except for the four exception types; return `(current_value_or_empty, f"Error: {e}")` so errors appear in the status textbox without crashing.

#### ⚠️ Gradio 6 API guidance (frontend engineer has no Context7 access — follow these exactly)

- **Use `gr.Blocks` with explicit component layout**, not `gr.Interface`. Interface's older kwargs are a source of version drift; Blocks is stable across 5.x/6.x.
- **Components:** use `gr.Textbox`, `gr.Number`, `gr.Button`, `gr.Dropdown`, `gr.DataFrame`, `gr.State`, `gr.Tabs` / `gr.Tab`, `gr.Row` / `gr.Column`. These are all current and unchanged in Gradio 6.
- **Events:** wire buttons via `.click(fn=handler, inputs=[...], outputs=[...])`. This signature is stable in Gradio 6. Do **not** use the deprecated positional-only style or old `demo.change`/`launch()` parameter names from pre-4.x tutorials (e.g., avoid `show_api`, `inline`, and old `allow_flagging` kwargs — not supported).
- **Dropdown:** constructor takes `choices=` as a list of strings; value updates via returning `gr.update(choices=..., value=...)` from handlers. This is unchanged in Gradio 6.
- **Number components:** use `precision=2`, `step=1`, `minimum=0`. Do not pass removed legacy kwargs like `elem_id` typos or `type="literal"` (that belongs on `gr.Textbox`, and only where needed).
- **Dataframe outputs:** a handler may return either a `pandas.DataFrame` — **not available** — so instead return a list-of-lists plus explicit headers using the component's constructor: `gr.Dataframe(headers=["txn_id","timestamp","kind","symbol","quantity","price","amount"], dtype="str" or per-column). Returning plain lists from handlers to a Dataframe output is supported.
- **`gr.State`:** pass as an input/output in event wiring like any other component; do not attempt `gr.State(value=...)` serialization tricks.
- **Theme/layout (optional):** `gr.themes.Soft()` exists in 5.x/6.x; if constructor kwargs fail, fall back to plain `gr.Blocks()`. Do not guess theme subclass names — verify by trying import inside try/except and degrading gracefully:

```python
try:
    _theme = gr.themes.Soft()
except Exception:
    _theme = None
# then: gr.Blocks(theme=_theme) if _theme is not None else gr.Blocks()
```

- **Launch:** `launch()` accepts `server_name`, `server_port`, and in Gradio 5/6 also `share=False`. Avoid obscure launch kwargs. For sandbox verification the app only needs to construct successfully (`build_ui()` returns without exception); full launch is optional for tests.
- **`gr.update`:** still the component-update mechanism; in newer versions `gr.update(...)` returns a special dict-like — just return it from handlers as-is, don't introspect it.

---

## 4. Test Design — assigned to **test_engineer**

### File: `test_backend.py`

Uses stdlib `unittest` (pytest may not be installed; but design for pytest-style plain asserts is fine only if run via `uv run pytest` is confirmed available — **preferred approach:** write tests as plain functions with a `if __name__ == "__main__"` runner, or use `unittest`; check what's importable in the sandbox and pick accordingly, defaulting to `unittest`).

**Test doubles (no network, no fixed prices dependency for logic tests):**

```python
class FakePriceProvider:
    def __init__(self, prices: dict[str, float]): ...
    def __call__(self, symbol: str) -> float: ...   # raises UnknownSymbolError-equivalent ValueError

def make_account(prices=None, user_id="u1") -> backend.Account: ...  # injects provider into AccountManager
```

**Required test cases (grouped):**

*Account creation*
- `test_create_account_unique_ids` — two accounts independent.
- `test_duplicate_user_id_raises`.

*Deposits & withdrawals*
- `test_deposit_increases_balance_and_records_txn` (kind, amount fields).
- `test_withdraw_reduces_balance`.
- `test_withdraw_beyond_balance_raises_insufficient_funds` — deposit 100, withdraw 100.01 → raises; balance unchanged after failure.
- `test_deposit_zero_or_negative_raises`.

*Buying*
- `test_buy_reduces_cash_increases_holdings` — exact quantities and cash.
- `test_buy_more_than_affordable_raises` with no state mutation (verify balance/holdings unchanged).
- `test_unknown_symbol_raises`.

*Selling*
- `test_sell_increases_cash_decreases_holdings`; selling all shares leaves zero quantity (row excluded or qty 0 — match backend's documented behavior).
- `test_sell_more_than_held_raises_insufficient_shares`, no mutation.

*Portfolio & PnL*
- `test_portfolio_value_cash_plus_positions`.
- `test_profit_loss_after_price_move` — use a mutable fake provider (prices dict mutated between calls) to show PnL responds to current price: deposit 1000, buy AAPL @ 190 × 5 = 950; set AAPL to 200 → portfolio = 50 + 1000 = ... verify exact expected numbers with the documented PnL formula.
- `test_pnl_equals_zero_when_no_price_change_and_all_cash` (sanity baseline).

*Point-in-time reporting*
- `test_holdings_as_of_past` — perform trades, record timestamps, replay: holdings as-of between trade 1 and trade 2 reflect only trade 1. Use fixed ISO timestamps by sleeping briefly or by having the backend accept injectable clock? **Keep it simple:** rely on real timestamps + small sleeps (≥2ms) OR test `replay_balance_and_holdings` directly with constructed Transaction lists — prefer the latter to avoid flaky timing.
- `test_transactions_as_of_filter`.

*Integration with fixed prices module*
- `test_fixed_price_provider_aapl_tsla_googl` — matches `prices.FIXED_PRICES`; unknown symbol raises.

**Test runner requirement:** file must run green via whichever command works in the sandbox (`uv run python -m unittest test_backend -v`, falling back to a manual `run_all()` function). The test engineer verifies by executing it in the sandbox.

---

## 5. Work Assignment & Sequencing

| Step | Engineer | Deliverable | Depends on |
|---|---|---|---|
| 1 | **backend_engineer** | `prices.py` + `backend.py` per §2 (signatures above are contractual; behavior notes binding) | — |
| 2 | **test_engineer** | `test_backend.py` per §4 against backend's public API | Step 1 (can start from signatures in parallel) |
| 3 | **frontend_engineer** | `app.py` per §3, importing `get_default_manager()` and exception types | Step 1 |
| 4 | **test_engineer** | Run full suite; report failures to backend engineer for fix. Optionally add a smoke check that `app.build_ui()` constructs without error (no launch needed). | Steps 2–3 |

**Contract freeze:** the class/method signatures in §2 are fixed before parallel work begins; engineers may not change public API, only internals. Exception type names in §3 must match those exported by `backend.py`.

## 6. Acceptance Criteria

1. `uv run python -m unittest test_backend` (or agreed runner) passes with all tests green.
2. A user can: create account → deposit $10,000 → buy 5 AAPL → portfolio value and PnL reflect live fixed price ($950 cost; PnL = +$... vs provider price).
3. Over-withdrawal, over-buying, and overselling each produce a clear error message in the UI with no change to account state.
4. Holdings and transaction lists render correctly in the Gradio Dataframes; `as_of` reporting returns historically correct balances/holdings.
5. No third-party packages beyond gradio + stdlib are imported anywhere.